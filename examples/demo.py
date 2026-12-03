"""End-to-end demo: three outlets report the same filing, one row survives."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from intel_pipeline.dedup import find_groups, is_generic_nav, merge_group  # noqa: E402

ITEMS = [
    {
        "title": "Northlight Medical receives NMPA approval for cardiac catheter",
        "source_url": "https://nmpa.example/gz/2026/0312-1",
        "canonical_url": "https://nmpa.example/gz/2026/0312-1",
        "content_hash": "6f1c9a",
        "source_name": "NMPA 公告",
        "source_trust_level": "T0",
        "publish_date": "2026-03-12",
        "company": "Northlight Medical",
        "summary": "注册证编号 demo-2026-0312，适用范围：外周血管。",
        "keywords": "注册证,外周",
    },
    {
        "title": "Northlight Medical receives NMPA approval for cardiac catheters",
        "source_url": "https://tradedaily.example/2026/03/12/northlight",
        "canonical_url": "https://tradedaily.example/2026/03/12/northlight",
        "content_hash": "6f1c9a",
        "source_name": "Trade Daily",
        "source_trust_level": "T1",
        "publish_date": "2026-03-12",
        "company": "Northlight Medical",
        "summary": "转载并补充了行业背景。",
        "keywords": "注册证",
    },
    {
        "title": "Northlight Medical receives NMPA approval for cardiac catheter（转）",
        "source_url": "https://social.example/p/991",
        "canonical_url": "https://social.example/p/991",
        "content_hash": "",
        "source_name": "Social",
        "source_trust_level": "T3",
        "publish_date": "2026-03-12",
        "company": "",
        "summary": "",
        "keywords": "",
    },
    {
        "title": "Vela Aesthetics opens new factory in Suzhou",
        "source_url": "https://vela.example/news/7",
        "canonical_url": "https://vela.example/news/7",
        "content_hash": "aa01",
        "source_name": "Vela Newsroom",
        "source_trust_level": "T1",
        "publish_date": "2026-03-12",
        "company": "Vela Aesthetics",
        "summary": "新厂区投产。",
        "keywords": "产能",
    },
    {
        "title": "点击查看产品列表更多",
        "source_url": "https://vela.example/nav",
        "canonical_url": "",
        "content_hash": "",
        "source_name": "Vela Newsroom",
        "source_trust_level": "T1",
        "publish_date": "",
        "company": "",
        "summary": "",
        "keywords": "",
    },
]


def main() -> None:
    kept = [item for item in ITEMS if not is_generic_nav(item["title"])]
    dropped = len(ITEMS) - len(kept)
    print(f"入站 {len(ITEMS)} 条，导航条目丢弃 {dropped} 条")

    groups = find_groups(kept)
    print(f"近重复组 {len(groups)} 组")

    for index, group in enumerate(groups, 1):
        merged = merge_group(group)
        print(f"\n组 {index}: {len(group)} 条 → 1 条")
        print(f"  主条: [{merged['source_trust_level']}] {merged['title']}")
        print(f"  合并来源: {merged['source_list']}")

    survivors = len(kept) - sum(len(group) - 1 for group in groups)
    print(f"\n最终入库条数: {survivors}（原 {len(ITEMS)} 条）")


if __name__ == "__main__":
    main()
