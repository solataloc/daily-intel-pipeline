import unittest

from intel_pipeline.dedup import (
    entities_conflict,
    extract_entities,
    find_groups,
    is_duplicate,
    is_generic_nav,
    merge_group,
    weight,
)

VOCAB = ["Northlight Medical", "Vela Aesthetics", "Corvus Devices", "NMPA", "FDA"]


def row(**kw):
    base = {
        "title": "",
        "source_url": "https://example.test/a",
        "source_name": "",
        "publish_date": "2026-03-01",
        "company": "",
        "summary": "",
        "keywords": "",
        "canonical_url": "",
        "content_hash": "",
        "source_trust_level": "T1",
    }
    base.update(kw)
    return base


class TestDuplicateRules(unittest.TestCase):
    def test_canonical_url_merges_regardless_of_title(self):
        a = row(title="A files for approval", canonical_url="https://x.test/p/1")
        b = row(title="Completely different headline", canonical_url="https://x.test/p/1")
        self.assertTrue(is_duplicate(a, b))

    def test_content_hash_merges_after_headline_rewrite(self):
        a = row(title="A files for approval", content_hash="h1")
        b = row(title="Approval filed by A", content_hash="h1")
        self.assertTrue(is_duplicate(a, b))

    def test_high_similarity_same_event_merges(self):
        a = row(title="Northlight Medical receives NMPA approval for cardiac catheter")
        b = row(title="Northlight Medical receives NMPA approval for cardiac catheters")
        self.assertTrue(is_duplicate(a, b))

    def test_same_day_lower_similarity_merges(self):
        a = row(title="Northlight Medical Q3 revenue rises on device demand")
        b = row(title="Northlight Medical Q3 revenue rises on device sales")
        self.assertTrue(is_duplicate(a, b))

    def test_unrelated_titles_do_not_merge(self):
        a = row(title="Northlight Medical receives NMPA approval")
        b = row(title="Vela Aesthetics opens new factory in Suzhou")
        self.assertFalse(is_duplicate(a, b))

    def test_date_token_conflict_blocks_recurring_event(self):
        # Same sequence, consecutive days. Similarity is high, event is not the same.
        a = row(title="Vela Aesthetics repurchases shares on 3月12日", publish_date="2026-03-12")
        b = row(title="Vela Aesthetics repurchases shares on 3月13日", publish_date="2026-03-13")
        self.assertFalse(is_duplicate(a, b))

    def test_entity_conflict_blocks_merge(self):
        # Same wording, different companies: a template-generated headline pair.
        a = row(title="Corvus Devices wins imaging tender", company="Corvus Devices")
        b = row(title="Northlight Medical wins imaging tender", company="Northlight Medical")
        self.assertFalse(is_duplicate(a, b))


class TestEntities(unittest.TestCase):
    def test_vocabulary_hits_are_extracted(self):
        ents = extract_entities("Northlight Medical and Vela Aesthetics both filed", vocabulary=VOCAB)
        self.assertIn("Northlight Medical", ents)
        self.assertIn("Vela Aesthetics", ents)

    def test_shared_vocabulary_entry_is_not_a_conflict(self):
        self.assertFalse(
            entities_conflict({"Northlight Medical", "NMPA"}, {"Northlight Medical"}, vocabulary=VOCAB)
        )

    def test_disjoint_vocabulary_entries_conflict(self):
        self.assertTrue(
            entities_conflict({"Northlight Medical"}, {"Vela Aesthetics"}, vocabulary=VOCAB)
        )


class TestScoringAndMerge(unittest.TestCase):
    def test_primary_source_outranks_secondary(self):
        primary = row(source_trust_level="T0", summary="short")
        secondary = row(source_trust_level="T1", summary="a much longer summary here")
        self.assertGreater(weight(primary), weight(secondary))

    def test_merge_keeps_every_source(self):
        group = [
            row(title="Northlight approval", source_url="https://nmpa.test/1", source_name="NMPA",
                source_trust_level="T0", canonical_url="https://nmpa.test/1"),
            row(title="Northlight approval reported", source_url="https://trade.test/2",
                source_name="Trade Daily", source_trust_level="T1", canonical_url="https://nmpa.test/1"),
            row(title="Northlight approval (reprint)", source_url="https://social.test/3",
                source_name="Social", source_trust_level="T3", canonical_url="https://nmpa.test/1"),
        ]
        merged = merge_group(group)
        self.assertIn("NMPA", merged["source_list"])
        self.assertIn("Trade Daily", merged["source_list"])
        self.assertIn("Social", merged["source_list"])
        self.assertEqual(merged["merged_count"], 2)

    def test_groups_found_end_to_end(self):
        rows = [
            row(title="Northlight Medical receives NMPA approval", source_url="https://a.test/1",
                source_trust_level="T0"),
            row(title="Northlight Medical receives NMPA approvals", source_url="https://b.test/2",
                source_trust_level="T1"),
            row(title="Vela Aesthetics opens new factory", source_url="https://c.test/3"),
        ]
        groups = find_groups(rows)
        self.assertEqual(len(groups), 1)
        self.assertEqual(len(groups[0]), 2)


class TestNavFilter(unittest.TestCase):
    def test_navigation_titles_detected(self):
        self.assertTrue(is_generic_nav("点击查看产品列表更多"))
        self.assertTrue(is_generic_nav("某某公司公告"))

    def test_real_titles_pass(self):
        self.assertFalse(is_generic_nav("Northlight Medical receives NMPA approval"))


if __name__ == "__main__":
    unittest.main()
