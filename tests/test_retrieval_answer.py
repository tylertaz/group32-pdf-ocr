import json
import unittest

from src.retrieval import answer as A

HITS = [
    {"chunk_id": "A:p1:c1", "score": 0.9, "text": "Claim C-1047\nPaid to date EUR 44,700.00 as of May"},
    {"chunk_id": "B:p1:c1", "score": 0.5, "text": "Other document about a vehicle"},
]


def fake(payload):
    return lambda messages: payload if isinstance(payload, str) else json.dumps(payload)


def good(quote="Paid to date EUR 44,700.00", chunk_id="A:p1:c1"):
    return {"can_answer": True, "answer": "EUR 44,700.00",
            "citations": [{"chunk_id": chunk_id, "quote": quote}]}


class AnswerTests(unittest.TestCase):
    def test_valid_answer_with_offsets(self):
        r = A.answer_question("q", HITS, llm=fake(good()))
        self.assertFalse(r["declined"])
        c = r["citations"][0]
        self.assertEqual(HITS[0]["text"][c["start"]:c["end"]], c["quote"])
        self.assertEqual(c["chunk_id"], "A:p1:c1")

    def test_quote_with_different_whitespace_is_valid(self):
        r = A.answer_question("q", HITS, llm=fake(good(quote="Claim   C-1047 Paid to date EUR 44,700.00")))
        self.assertFalse(r["declined"])
        self.assertIn("\n", r["citations"][0]["quote"])

    def test_hallucinated_quote_declines(self):
        r = A.answer_question("q", HITS, llm=fake(good(quote="Paid to date EUR 99,999.00")))
        self.assertTrue(r["declined"])
        self.assertEqual(r["reason"], "no_valid_citation")

    def test_citation_of_chunk_not_retrieved_declines(self):
        r = A.answer_question("q", HITS, llm=fake(good(chunk_id="Z:p1:c1")))
        self.assertEqual(r["reason"], "no_valid_citation")

    def test_quote_from_wrong_chunk_declines(self):
        r = A.answer_question("q", HITS, llm=fake(good(chunk_id="B:p1:c1")))
        self.assertEqual(r["reason"], "no_valid_citation")

    def test_one_bad_citation_dropped_one_kept(self):
        payload = good()
        payload["citations"].append({"chunk_id": "A:p1:c1", "quote": "made up words"})
        r = A.answer_question("q", HITS, llm=fake(payload))
        self.assertFalse(r["declined"])
        self.assertEqual(len(r["citations"]), 1)

    def test_model_declines(self):
        r = A.answer_question("q", HITS, llm=fake({"can_answer": False, "answer": "", "citations": []}))
        self.assertEqual(r["reason"], "model_declined")

    def test_bad_json_declines(self):
        r = A.answer_question("q", HITS, llm=fake("not json at all"))
        self.assertEqual(r["reason"], "bad_model_output")

    def test_empty_answer_declines(self):
        payload = good()
        payload["answer"] = "  "
        self.assertEqual(A.answer_question("q", HITS, llm=fake(payload))["reason"], "empty_answer")

    def test_no_hits_never_calls_llm(self):
        def boom(messages):
            raise AssertionError("LLM must not be called")
        r = A.answer_question("q", [], llm=boom)
        self.assertEqual(r["reason"], "no_evidence")

    def test_weak_retrieval_never_calls_llm(self):
        def boom(messages):
            raise AssertionError("LLM must not be called")
        r = A.answer_question("q", HITS, llm=boom, min_score=0.95)
        self.assertEqual(r["reason"], "weak_retrieval")

    def test_llm_error_declines(self):
        def broken(messages):
            raise RuntimeError("connection refused")
        r = A.answer_question("q", HITS, llm=broken)
        self.assertEqual(r["reason"], "llm_error")

    def test_max_chunks_limits_prompt(self):
        seen = {}
        def spy(messages):
            seen["prompt"] = messages[-1]["content"]
            return json.dumps(good())
        A.answer_question("my question", HITS, llm=spy, max_chunks=1)
        self.assertIn("A:p1:c1", seen["prompt"])
        self.assertNotIn("B:p1:c1", seen["prompt"])
        self.assertIn("my question", seen["prompt"])


if __name__ == "__main__":
    unittest.main()


class ResolveAndGuardTests(unittest.TestCase):
    def test_truncated_chunk_id_resolves_when_unique(self):
        r = A.answer_question("q", HITS, llm=fake(good(chunk_id="A")))
        self.assertFalse(r["declined"])
        self.assertEqual(r["citations"][0]["chunk_id"], "A:p1:c1")

    def test_ambiguous_prefix_is_not_resolved(self):
        hits = [dict(HITS[0]), dict(HITS[0], chunk_id="A:p2:c1")]
        r = A.answer_question("q", hits, llm=fake(good(chunk_id="A")))
        self.assertEqual(r["reason"], "no_valid_citation")

    def test_answer_number_missing_from_quote_declines(self):
        payload = good()
        payload["answer"] = "EUR 47,200.00"
        r = A.answer_question("q", HITS, llm=fake(payload))
        self.assertEqual(r["reason"], "answer_not_supported")

    def test_numbers_supported_helper(self):
        cites = [{"quote": "Paid to date EUR 44,700.00"}]
        self.assertTrue(A.numbers_supported("EUR 44,700.00", cites))
        self.assertTrue(A.numbers_supported("slip-and-fall", cites))
        self.assertFalse(A.numbers_supported("EUR 44,800.00", cites))
