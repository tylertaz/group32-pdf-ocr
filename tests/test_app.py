import unittest

from fastapi.testclient import TestClient

from src.app.main import app


class FakePipeline:
    driver = None

    def __init__(self, result):
        self.result = result
        self.calls = []

    def ask(self, question, split=None, k=5, **kwargs):
        self.calls.append((question, k))
        return self.result

    def facts_for_chunk(self, chunk_id, limit=12):
        return [{"subject": "C-1047", "field": "paid_to_date", "object": "44,700.00"}]


HIT = {
    "chunk_id": "DOC-C-1047-ESTIMATE:p1:c1",
    "rank": 1,
    "score": 0.5,
    "document_id": "DOC-C-1047-ESTIMATE",
    "page": 1,
    "dataset": "strata",
    "text": "Gross repair estimate: 47,200.00",
    "components": {"bm25": 1, "vector": 2},
}

ANSWERED = {
    "can_answer": True,
    "answer": "47,200.00",
    "citations": [{"chunk_id": HIT["chunk_id"], "quote": "47,200.00", "start": 23, "end": 32}],
    "retrieved": [HIT],
}

DECLINED = {
    "can_answer": False,
    "answer": "",
    "reason": "model_declined",
    "citations": [],
    "retrieved": [HIT],
}


def client_with(result):
    app.state.pipeline = FakePipeline(result)
    return TestClient(app), app.state.pipeline


class AppTests(unittest.TestCase):
    def test_health(self):
        client, _ = client_with(ANSWERED)
        body = client.get("/api/health").json()
        self.assertEqual(body["status"], "ok")
        self.assertFalse(body["graph"])

    def test_ask_answered(self):
        client, fake = client_with(ANSWERED)
        res = client.post("/api/ask", json={"question": "What is the estimate?", "k": 3})
        self.assertEqual(res.status_code, 200)
        body = res.json()
        self.assertFalse(body["declined"])
        self.assertEqual(body["answer"], "47,200.00")
        self.assertEqual(body["citations"][0]["start"], 23)
        self.assertEqual(body["retrieved"][0]["components"], {"bm25": 1, "vector": 2})
        self.assertEqual(body["facts"][HIT["chunk_id"]][0]["field"], "paid_to_date")
        self.assertEqual(fake.calls, [("What is the estimate?", 3)])

    def test_ask_declined(self):
        client, _ = client_with(DECLINED)
        body = client.post("/api/ask", json={"question": "Which bank account?"}).json()
        self.assertTrue(body["declined"])
        self.assertIsNone(body["answer"])
        self.assertEqual(body["reason"], "model_declined")
        self.assertEqual(body["citations"], [])
        self.assertEqual(body["facts"], {})

    def test_short_question_rejected(self):
        client, _ = client_with(ANSWERED)
        self.assertEqual(client.post("/api/ask", json={"question": "hi"}).status_code, 422)

    def test_k_out_of_range_rejected(self):
        client, _ = client_with(ANSWERED)
        res = client.post("/api/ask", json={"question": "What is the estimate?", "k": 50})
        self.assertEqual(res.status_code, 422)

    def test_missing_question_rejected(self):
        client, _ = client_with(ANSWERED)
        self.assertEqual(client.post("/api/ask", json={}).status_code, 422)


if __name__ == "__main__":
    unittest.main()
