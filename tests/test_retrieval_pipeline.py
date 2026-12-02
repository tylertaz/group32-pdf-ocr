import json
import unittest

from src.retrieval.pipeline import Pipeline

HITS = [{"chunk_id": "A:p1:c1", "score": 0.9, "rank": 1, "text": "Paid to date EUR 44,700.00"}]


class FakeRetriever:
    def __init__(self):
        self.calls = []

    def search(self, query, k=10, split=None, dataset=None):
        self.calls.append((query, k, split))
        return HITS


class PipelineTests(unittest.TestCase):
    def test_ask_returns_answer_and_retrieved(self):
        retriever = FakeRetriever()
        llm = lambda m: json.dumps({"can_answer": True, "answer": "EUR 44,700.00",
                                    "citations": [{"chunk_id": "A:p1:c1", "quote": "EUR 44,700.00"}]})
        result = Pipeline(retriever).ask("how much?", split="development", k=3, llm=llm)
        self.assertFalse(result["declined"])
        self.assertEqual(result["retrieved"], HITS)
        self.assertEqual(retriever.calls, [("how much?", 3, "development")])

    def test_decline_still_returns_retrieved(self):
        llm = lambda m: json.dumps({"can_answer": False, "answer": "", "citations": []})
        result = Pipeline(FakeRetriever()).ask("q", llm=llm)
        self.assertTrue(result["declined"])
        self.assertEqual(result["retrieved"], HITS)


if __name__ == "__main__":
    unittest.main()


class PageConstraintTests(unittest.TestCase):
    def test_requested_page_parsing(self):
        from src.retrieval.pipeline import requested_page
        self.assertEqual(requested_page("What is stated on MassMutual proposal page 5?"), 5)
        self.assertEqual(requested_page("What is the reserve for C-1001?"), None)

    def test_only_requested_page_reaches_the_model(self):
        class PagedRetriever:
            def search(self, query, k=10, split=None, dataset=None):
                self.k = k
                return [{"chunk_id": "x:p1:c1", "page": 1, "score": 1.0, "rank": 1, "text": "page one"},
                        {"chunk_id": "x:p5:c1", "page": 5, "score": 0.9, "rank": 2, "text": "page five"}]
        seen = {}
        def spy(messages):
            seen["prompt"] = messages[-1]["content"]
            return json.dumps({"can_answer": False, "answer": "", "citations": []})
        retriever = PagedRetriever()
        Pipeline(retriever).ask("what is on page 5?", llm=spy)
        self.assertIn("x:p5:c1", seen["prompt"])
        self.assertNotIn("x:p1:c1", seen["prompt"])
        self.assertEqual(retriever.k, 15)
