import unittest

from src.retrieval import corpus
from src.retrieval.bm25 import BM25Retriever


def chunk(chunk_id, text, split="development", dataset="strata"):
    return {
        "chunk_id": chunk_id,
        "document_id": chunk_id.split(":")[0],
        "group_id": "group-x",
        "dataset": dataset,
        "page": 1,
        "method": "pdfplumber",
        "text": text,
        "split": split,
        "synthetic": True,
    }


FIXTURE = [
    chunk("A:p1:c1", "Claim C-1047 paid to date 44,700.00"),
    chunk("B:p1:c1", "Policy MOT-0000024 limit 100,000.00"),
    chunk("C:p1:c1", "Claim C-2000 water damage", split="test", dataset="funsd"),
]


class BM25Tests(unittest.TestCase):
    def setUp(self):
        self.r = BM25Retriever(FIXTURE)

    def test_exact_identifier_ranks_first(self):
        hits = self.r.search("C-1047")
        self.assertEqual(hits[0]["chunk_id"], "A:p1:c1")
        self.assertEqual(hits[0]["rank"], 1)
        self.assertEqual(hits[0]["method"], "bm25")

    def test_split_filter(self):
        ids = [h["chunk_id"] for h in self.r.search_all("claim", split="test")]
        self.assertEqual(ids, ["C:p1:c1"])

    def test_dataset_filter(self):
        ids = [h["chunk_id"] for h in self.r.search_all("claim", dataset="funsd")]
        self.assertEqual(ids, ["C:p1:c1"])

    def test_ties_broken_by_chunk_id(self):
        twins = [
            chunk("B:p1:c1", "same words here"),
            chunk("A:p1:c1", "same words here"),
            chunk("Z:p1:c1", "completely different content"),
        ]
        hits = BM25Retriever(twins).search("same words")
        self.assertEqual([h["chunk_id"] for h in hits][:2], ["A:p1:c1", "B:p1:c1"])

    def test_k_larger_than_corpus_returns_all(self):
        self.assertEqual(len(self.r.search("claim", k=100)), 3)

    def test_empty_query_returns_empty(self):
        self.assertEqual(self.r.search(""), [])
        self.assertEqual(self.r.search("   "), [])

    def test_same_query_twice_identical(self):
        self.assertEqual(self.r.search("claim paid"), self.r.search("claim paid"))

    @unittest.skipUnless(corpus.CHUNKS_PATH.exists(), "real chunks file not present")
    def test_real_data_c1047_in_top3(self):
        r = BM25Retriever(corpus.load_chunks())
        top3 = [h["chunk_id"] for h in r.search("C-1047 paid to date", k=3)]
        self.assertIn("DOC-C-1047-ADJ:p1:c1", top3)


if __name__ == "__main__":
    unittest.main()
