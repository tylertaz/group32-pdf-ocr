import tempfile
import unittest
import zlib

import numpy as np

from src.retrieval.dense import DenseRetriever, split_windows

DIM = 256


def fake_encoder(texts):
    """Deterministic hashed bag-of-words vectors (no model needed)."""
    out = []
    for t in texts:
        v = np.zeros(DIM, dtype=np.float32)
        for w in t.lower().split():
            v[zlib.crc32(w.encode()) % DIM] += 1.0
        out.append(v)
    return np.array(out)


class CountingEncoder:
    def __init__(self):
        self.calls = 0

    def __call__(self, texts):
        self.calls += 1
        return fake_encoder(texts)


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


CHUNKS = [
    chunk("A:p1:c1", "settlement amount paid to the claimant"),
    chunk("B:p1:c1", "vehicle accident photo scene location"),
    chunk("C:p1:c1", "premium renewal notice letter", split="test", dataset="funsd"),
]


class DenseTests(unittest.TestCase):
    def test_word_overlap_ranks_first(self):
        r = DenseRetriever(CHUNKS, encoder=fake_encoder)
        hits = r.search("settlement amount paid claimant")
        self.assertEqual(hits[0]["chunk_id"], "A:p1:c1")
        self.assertEqual(hits[0]["method"], "vector")
        self.assertEqual(hits[0]["rank"], 1)

    def test_windowing_400_words(self):
        text = " ".join(["w"] * 400)
        self.assertEqual(len(split_windows(text, 150, 120)), 4)
        self.assertEqual(len(split_windows("short text", 150, 120)), 1)
        r = DenseRetriever([chunk("L:p1:c1", text)], encoder=fake_encoder)
        self.assertEqual(len(r.windows), 4)

    def test_best_window_wins_for_long_chunk(self):
        long_text = " ".join(["filler"] * 200) + " zebra rareword unique"
        chunks = [chunk("L:p1:c1", long_text), chunk("S:p1:c1", "other stuff here")]
        r = DenseRetriever(chunks, encoder=fake_encoder)
        self.assertEqual(r.search("zebra rareword unique")[0]["chunk_id"], "L:p1:c1")

    def test_cache_written_and_reused(self):
        with tempfile.TemporaryDirectory() as d:
            enc1 = CountingEncoder()
            DenseRetriever(CHUNKS, encoder=enc1, cache_dir=d, chunks_sha="abc")
            self.assertEqual(enc1.calls, 1)
            enc2 = CountingEncoder()
            DenseRetriever(CHUNKS, encoder=enc2, cache_dir=d, chunks_sha="abc")
            self.assertEqual(enc2.calls, 0)

    def test_changed_sha_invalidates_cache(self):
        with tempfile.TemporaryDirectory() as d:
            DenseRetriever(CHUNKS, encoder=fake_encoder, cache_dir=d, chunks_sha="abc")
            enc = CountingEncoder()
            DenseRetriever(CHUNKS, encoder=enc, cache_dir=d, chunks_sha="changed")
            self.assertEqual(enc.calls, 1)

    def test_changed_window_size_invalidates_cache(self):
        with tempfile.TemporaryDirectory() as d:
            DenseRetriever(CHUNKS, encoder=fake_encoder, cache_dir=d, chunks_sha="abc")
            enc = CountingEncoder()
            DenseRetriever(CHUNKS, encoder=enc, cache_dir=d, chunks_sha="abc",
                           window_words=100, stride_words=80)
            self.assertEqual(enc.calls, 1)

    def test_split_and_dataset_filters(self):
        r = DenseRetriever(CHUNKS, encoder=fake_encoder)
        self.assertEqual([h["chunk_id"] for h in r.search_all("settlement", split="test")], ["C:p1:c1"])
        self.assertEqual([h["chunk_id"] for h in r.search_all("settlement", dataset="funsd")], ["C:p1:c1"])

    def test_ties_broken_by_chunk_id(self):
        twins = [chunk("B:p1:c1", "same words here"), chunk("A:p1:c1", "same words here")]
        hits = DenseRetriever(twins, encoder=fake_encoder).search("same words here")
        self.assertEqual([h["chunk_id"] for h in hits], ["A:p1:c1", "B:p1:c1"])

    def test_empty_query_returns_empty(self):
        r = DenseRetriever(CHUNKS, encoder=fake_encoder)
        self.assertEqual(r.search(""), [])
        self.assertEqual(r.search("   "), [])


if __name__ == "__main__":
    unittest.main()
