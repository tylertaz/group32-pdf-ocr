import math
import unittest

from src.retrieval import metrics as m


class MetricsTests(unittest.TestCase):
    def test_strip_ref(self):
        self.assertEqual(m.strip_ref("REF-DOC-A:p1:c1"), "DOC-A:p1:c1")
        self.assertEqual(m.strip_ref("DOC-A:p1:c1"), "DOC-A:p1:c1")

    def test_twin_key(self):
        self.assertEqual(m.twin_key("DOC-X-FNOL-SCAN:p1:c1"), "DOC-X-FNOL:p1:c1")
        self.assertEqual(m.twin_key("DOC-X-FNOL:p1:c1"), "DOC-X-FNOL:p1:c1")

    def test_recall_at_k(self):
        ranked = ["a", "b", "c"]
        self.assertAlmostEqual(m.recall_at_k(ranked, ["a", "c"], 1), 0.5)
        self.assertAlmostEqual(m.recall_at_k(ranked, ["a", "c"], 3), 1.0)
        self.assertAlmostEqual(m.recall_at_k(ranked, ["z"], 3), 0.0)

    def test_reciprocal_rank(self):
        self.assertAlmostEqual(m.reciprocal_rank(["a", "b", "c"], ["b"]), 0.5)
        self.assertAlmostEqual(m.reciprocal_rank(["a", "b", "c"], ["z"]), 0.0)

    def test_ndcg_perfect_and_rank2(self):
        self.assertAlmostEqual(m.ndcg_at_k(["a", "b"], ["a"]), 1.0)
        self.assertAlmostEqual(m.ndcg_at_k(["x", "a"], ["a"]), 1 / math.log2(3))

    def test_ndcg_two_gold(self):
        expected = (1 + 0.5) / (1 + 1 / math.log2(3))
        self.assertAlmostEqual(m.ndcg_at_k(["a", "x", "b"], ["a", "b"]), expected)

    def test_ref_prefix_is_stripped_from_gold(self):
        self.assertAlmostEqual(m.recall_at_k(["DOC-A:p1:c1"], ["REF-DOC-A:p1:c1"], 1), 1.0)

    def test_twin_aware_vs_strict(self):
        ranked = ["DOC-A-SCAN:p1:c1"]
        gold = ["REF-DOC-A:p1:c1"]
        self.assertAlmostEqual(m.recall_at_k(ranked, gold, 1, twin_aware=False), 0.0)
        self.assertAlmostEqual(m.recall_at_k(ranked, gold, 1, twin_aware=True), 1.0)

    def test_twins_not_double_counted(self):
        ranked = ["DOC-A:p1:c1", "DOC-A-SCAN:p1:c1"]
        gold = ["REF-DOC-A:p1:c1"]
        self.assertAlmostEqual(m.ndcg_at_k(ranked, gold, twin_aware=True), 1.0)
        self.assertAlmostEqual(m.recall_at_k(ranked, gold, 2, twin_aware=True), 1.0)

    def test_empty_gold_raises(self):
        for fn in (lambda: m.recall_at_k(["a"], [], 1),
                   lambda: m.reciprocal_rank(["a"], []),
                   lambda: m.ndcg_at_k(["a"], [])):
            with self.assertRaises(ValueError):
                fn()

    def test_latency_summary(self):
        s = m.summarize_latency([10, 20, 30, 40])
        self.assertAlmostEqual(s["mean_ms"], 25.0)
        self.assertAlmostEqual(s["p50_ms"], 25.0)
        self.assertAlmostEqual(s["max_ms"], 40.0)
        with self.assertRaises(ValueError):
            m.summarize_latency([])


if __name__ == "__main__":
    unittest.main()
