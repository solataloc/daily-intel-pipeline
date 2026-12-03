"""Near-duplicate detection for an intelligence feed."""

from .dedup import (  # noqa: F401
    TRUST_WEIGHTS,
    entities_conflict,
    extract_entities,
    find_groups,
    is_duplicate,
    is_generic_nav,
    merge_group,
    title_sim,
    weight,
)

__all__ = [
    "TRUST_WEIGHTS",
    "entities_conflict",
    "extract_entities",
    "find_groups",
    "is_duplicate",
    "is_generic_nav",
    "merge_group",
    "title_sim",
    "weight",
]
