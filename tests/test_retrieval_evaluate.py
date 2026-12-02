import json
import tempfile
import unittest
from pathlib import Path

from src.retrieval import evaluate as E

KEY = {
    "q1": {"kind": "single_page", "gold": ["REF-A:p1:c1"]},
    "q2": {"kind": "unanswerable", "gold": []},
    "q3": {"kind": "multi_document", "gold": ["REF-B:p1:c1", "REF-C:p1:c1"]},
}
QUESTIONS = [
    {"question_id": "q1", "question": "x", "split": "development"},
    {"question_id": "q2", "question": "y", "split": "development"},
    {"question_id": "q3", "question": "z", "split": "development"},
]


def fake_search(query, k, split):
    table = {"x": ["A:p1:c1"], "y": ["A:p1:c1"], "z": ["B:p1:c1", "Q:p1:c1"]}
    return [{"chunk_id": c} for c in table[query]][:k]


class EvaluateTests(unittest.TestCase):
    def test_unanswerable_row_has_no_scores(self):
        rows = E.run_system(fake_search, QUESTIONS, KEY)
        by_id = {r["question_id"]: r for r in rows}
        self.assertNotIn("strict", by_id["q2"])
        self.assertIn("strict", by_id["q1"])

    def test_summary_groups(self):
        s = E.summarize(E.run_system(fake_search, QUESTIONS, KEY))
        g = s["groups"]
        self.assertEqual(g["all_answerable"]["n"], 2)
        self.assertAlmostEqual(g["single_page"]["strict"]["recall@1"], 1.0)
        self.assertAlmostEqual(g["multi_document"]["strict"]["recall@10"], 0.5)
        self.assertAlmostEqual(g["all_answerable"]["strict"]["recall@10"], 0.75)
        self.assertIn("p95_ms", s["latency"])

    def test_missing_question_raises(self):
        with self.assertRaises(KeyError):
            E.run_system(fake_search, [{"question_id": "q9", "question": "x", "split": "development"}], KEY)

    def test_load_answer_key(self):
        with tempfile.TemporaryDirectory() as d:
            folder = Path(d) / "phase1" / "evaluation"
            folder.mkdir(parents=True)
            line = {"question_id": "q1", "kind": "single_page",
                    "answer_parts": [{"chunk_id": "REF-A:p1:c1"}, {"chunk_id": "REF-A:p1:c1"}]}
            (folder / "qa_development.jsonl").write_text(json.dumps(line) + "\n")
            key = E.load_answer_key("development", data_dir=d)
        self.assertEqual(key["q1"]["gold"], ["REF-A:p1:c1"])


if __name__ == "__main__":
    unittest.main()
