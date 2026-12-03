"""Near-duplicate detection and multi-source merging for a news/regulatory feed.

Extracted from a production pipeline that ingests a few hundred items a day from
official filings, trade media and social posts, then collapses the same event
reported by several outlets into one row that keeps every source for traceability.

Design constraints that shaped this module:

1. **Merging must not lose provenance.** An earlier version deleted duplicate rows,
   which made "where did this claim come from" unanswerable. Now the survivor
   carries a ``source_list`` of every outlet that reported it.
2. **Trust tiers decide the survivor**, not recency: a primary filing always wins
   over a secondary rewrite of the same filing.
3. **Similarity alone over-merges.** Two headlines can be 86% similar and describe
   different days of a recurring event, so an explicit date-token conflict guard
   runs before the similarity rule.
"""

from __future__ import annotations

import json
import os
import re
from difflib import SequenceMatcher
from typing import Any, Iterable, Mapping, Sequence

TRUST_WEIGHTS = {"T0": 100, "T1": 50, "T2": 35, "T3": 10}

_SIMILAR = 0.85
_SIMILAR_SAME_DAY = 0.75

_NAV_PATTERNS = (
    r"点击查看.*更多",
    r"^\S{1,6}[:：]\s*点击",
    r"^.+公司公告\s*$",
)

_OFFICIAL_MARKERS = ("公告", "PR Newswire", "NMPA", "FDA", "SEC", "港交所", "ClinicalTrials")

_DATE_TOKEN = re.compile(r"\d{1,2}月\d{1,2}[日号]")


def _load_entities(path: str | None = None) -> list[str]:
    """Entity vocabulary comes from config so the code stays domain-agnostic."""
    if path is None:
        path = os.environ.get(
            "INTEL_ENTITIES",
            os.path.join(os.path.dirname(__file__), "..", "..", "config", "entities.demo.json"),
        )
    try:
        with open(path, encoding="utf-8") as fh:
            data = json.load(fh)
    except (OSError, ValueError):
        return []
    if isinstance(data, dict):
        data = data.get("entities", [])
    return [str(x) for x in data if str(x).strip()]


def title_sim(a: str, b: str) -> float:
    return SequenceMatcher(None, (a or "").lower(), (b or "").lower()).ratio()


def extract_entities(title: str, company: str = "", summary: str = "", vocabulary: Sequence[str] | None = None) -> set[str]:
    """Company and place tokens, from the declared column plus a known vocabulary."""
    known = list(vocabulary) if vocabulary is not None else _load_entities()
    found: set[str] = set()
    if company:
        for part in re.split(r"[,;；]", company):
            part = part.strip()
            if len(part) >= 2:
                found.add(part)
    haystack = f"{title or ''} {summary or ''}"
    for token in known:
        if token and token in haystack:
            found.add(token)
    return found


def entities_conflict(
    left: set[str],
    right: set[str],
    vocabulary: Sequence[str] | None = None,
) -> bool:
    """True when the two items name different companies from the vocabulary.

    Only vocabulary hits count. A place name that happens to appear in one title
    is not evidence of a different event.
    """
    if not left or not right:
        return False
    known = set(vocabulary) if vocabulary is not None else set(_load_entities())
    l_companies = left & known
    r_companies = right & known
    if not l_companies or not r_companies:
        return False
    return not (l_companies & r_companies)


def is_generic_nav(title: str) -> bool:
    return any(re.search(p, title or "") for p in _NAV_PATTERNS)


def _date_tokens(title: str) -> set[str]:
    return set(_DATE_TOKEN.findall(title or ""))


def is_duplicate(a: Mapping[str, Any], b: Mapping[str, Any]) -> bool:
    """Rules 1-4, with the entity and date-token guards applied last."""
    a_canon, b_canon = (a.get("canonical_url") or "").strip(), (b.get("canonical_url") or "").strip()
    if a_canon and a_canon == b_canon:
        return True

    a_hash, b_hash = (a.get("content_hash") or "").strip(), (b.get("content_hash") or "").strip()
    if a_hash and a_hash == b_hash:
        return True

    sim = title_sim(a.get("title", ""), b.get("title", ""))
    same_day = bool(a.get("publish_date")) and (a.get("publish_date") == b.get("publish_date"))

    if not (sim > _SIMILAR or (same_day and sim > _SIMILAR_SAME_DAY)):
        return False

    # Two different dates in the two headlines: a recurring event, not a duplicate.
    ta, tb = _date_tokens(a.get("title", "")), _date_tokens(b.get("title", ""))
    if ta and tb and not (ta & tb):
        return False

    ea = extract_entities(a.get("title", ""), a.get("company", ""), a.get("summary", ""))
    eb = extract_entities(b.get("title", ""), b.get("company", ""), b.get("summary", ""))
    if entities_conflict(ea, eb):
        return False

    return True


def weight(row: Mapping[str, Any]) -> float:
    """Survivor score: trust tier first, then detail and official-source markers."""
    score = TRUST_WEIGHTS.get((row.get("source_trust_level") or "").upper(), 0)
    url = row.get("source_url") or ""
    if url.startswith("http"):
        score += 30
    if any(marker in (row.get("source_name") or "") for marker in _OFFICIAL_MARKERS):
        score += 20
    score += len(row.get("summary") or "")
    score += len(row.get("keywords") or "") * 0.5
    return score


def merge_group(group: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    """Collapse one duplicate group into a survivor plus a full source list."""
    ordered = sorted(group, key=weight, reverse=True)
    keep = dict(ordered[0])

    keywords: set[str] = set()
    for row in group:
        for kw in (row.get("keywords") or "").split(","):
            kw = kw.strip()
            if kw:
                keywords.add(kw)

    longest = max(group, key=lambda r: len(r.get("summary") or ""))
    keep["keywords"] = ",".join(sorted(keywords))
    keep["summary"] = longest.get("summary") or ""

    sources: list[dict[str, str]] = []
    seen: set[str] = set()
    for row in ordered:
        url = (row.get("source_url") or "").strip()
        if not url or url in seen:
            continue
        seen.add(url)
        sources.append(
            {
                "site": row.get("source_name") or "",
                "url": url,
                "trust": row.get("source_trust_level") or "",
            }
        )
    keep["source_list"] = json.dumps(sources, ensure_ascii=False)
    keep["merged_count"] = len(group) - 1
    return keep


def find_groups(rows: Iterable[Mapping[str, Any]]) -> list[list[Mapping[str, Any]]]:
    """Greedy grouping. Order is by descending weight so the best row anchors its group."""
    ordered = sorted(rows, key=weight, reverse=True)
    used: set[int] = set()
    groups: list[list[Mapping[str, Any]]] = []
    for i, anchor in enumerate(ordered):
        if i in used:
            continue
        group = [anchor]
        for j in range(i + 1, len(ordered)):
            if j in used:
                continue
            if is_duplicate(anchor, ordered[j]):
                group.append(ordered[j])
                used.add(j)
        if len(group) > 1:
            groups.append(group)
            used.add(i)
    return groups
