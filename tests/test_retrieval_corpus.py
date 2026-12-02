import json
import tempfile
import unittest
import unittest.mock
from pathlib import Path

from src.retrieval import corpus


def make_chunk(chunk_id, split="development", dataset="strata"):
    return {
        "chunk_id": chunk_id,
        "document_id": chunk_id.split(":")[0],
        "group_id": "group-" + chunk_id[:6],
        "dataset": dataset,
        "page": 1,
        "method": "pdfplumber",
        "text": "text of " + chunk_id,
        "split": split,
        "synthetic": True,
    }


def write_chunks(directory, chunks):
    path = Path(directory) / "chunks.jsonl"
    path.write_text("\n".join(json.dumps(c) for c in chunks) + "\n")
    return path

class LoadChunksTests(unittest.TestCase):
    def test_loads_and_sorts_by_chunk_id(self):
        with tempfile.TemporaryDirectory() as d:
            path = write_chunks(d, [make_chunk("B:p1:c1"), make_chunk("A:p1:c1"), make_chunk("C:p1:c1")])
            ids = [c["chunk_id"] for c in corpus.load_chunks(path)]
        self.assertEqual(ids, ["A:p1:c1", "B:p1:c1", "C:p1:c1"])

    def test_split_filter(self):
        with tempfile.TemporaryDirectory() as d:
            path = write_chunks(d, [make_chunk("A:p1:c1", split="development"), make_chunk("B:p1:c1", split="test")])
            result = corpus.load_chunks(path, split="test")
        self.assertEqual([c["chunk_id"] for c in result], ["B:p1:c1"])

    def test_dataset_filter(self):
        with tempfile.TemporaryDirectory() as d:
            path = write_chunks(d, [make_chunk("A:p1:c1", dataset="strata"), make_chunk("B:p1:c1", dataset="funsd")])
            result = corpus.load_chunks(path, dataset="funsd")
        self.assertEqual([c["chunk_id"] for c in result], ["B:p1:c1"])

    def test_duplicate_chunk_id_raises(self):
        with tempfile.TemporaryDirectory() as d:
            path = write_chunks(d, [make_chunk("A:p1:c1"), make_chunk("A:p1:c1")])
            with self.assertRaises(ValueError):
                corpus.load_chunks(path)

    def test_missing_key_raises(self):
        bad = make_chunk("A:p1:c1")
        del bad["group_id"]
        with tempfile.TemporaryDirectory() as d:
            path = write_chunks(d, [bad])
            with self.assertRaises(ValueError):
                corpus.load_chunks(path)

    def test_order_is_deterministic(self):
        with tempfile.TemporaryDirectory() as d:
            path = write_chunks(d, [make_chunk("B:p1:c1"), make_chunk("A:p1:c1")])
            self.assertEqual(corpus.load_chunks(path), corpus.load_chunks(path))

    def test_sha256_is_stable(self):
        with tempfile.TemporaryDirectory() as d:
            path = write_chunks(d, [make_chunk("A:p1:c1")])
            self.assertEqual(corpus.chunks_sha256(path), corpus.chunks_sha256(path))
            self.assertEqual(len(corpus.chunks_sha256(path)), 64)


class LoadQuestionsTests(unittest.TestCase):
    def test_returns_only_allowed_keys(self):
        line = {"question_id": "qa-001", "question": "What?", "split": "development"}
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "development.jsonl").write_text(json.dumps(line) + "\n")
            with unittest.mock.patch.object(corpus, "QUESTIONS_DIR", Path(d)):
                result = corpus.load_questions("development")
        self.assertEqual(set(result[0].keys()), {"question_id", "question", "split"})

    def test_bad_split_raises(self):
        with self.assertRaises(ValueError):
            corpus.load_questions("validation")

    def test_missing_file_raises(self):
        with tempfile.TemporaryDirectory() as d:
            with unittest.mock.patch.object(corpus, "QUESTIONS_DIR", Path(d)):
                with self.assertRaises(FileNotFoundError):
                    corpus.load_questions("test")


class SafetyTests(unittest.TestCase):
    def test_source_never_mentions_answer_keys(self):
        source = Path(corpus.__file__).read_text()
        self.assertNotIn("qa_", source)

    @unittest.skipUnless(corpus.CHUNKS_PATH.exists(), "real chunks file not present")
    def test_real_chunks_count(self):
        self.assertEqual(len(corpus.load_chunks()), 70)


if __name__ == "__main__":
    unittest.main()
