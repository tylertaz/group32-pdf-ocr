import unittest
from unittest import mock

from src.retrieval import graph


def chunk(chunk_id, split="development", dataset="strata"):
    return {
        "chunk_id": chunk_id,
        "document_id": chunk_id.split(":")[0],
        "group_id": "group-x",
        "dataset": dataset,
        "page": 1,
        "method": "pdfplumber",
        "text": "text of " + chunk_id,
        "split": split,
        "synthetic": True,
    }


INDEX = {
    "A:p1:c1": chunk("A:p1:c1"),
    "B:p1:c1": chunk("B:p1:c1"),
    "T:p1:c1": chunk("T:p1:c1", split="test", dataset="funsd"),
}


def fact(*chunk_ids):
    return {"citations": [{"chunk_id": c} for c in chunk_ids]}


class IdentifierTests(unittest.TestCase):
    def test_claim_and_policy(self):
        q = "Is claim c-1047 under policy MOT-0000024?"
        self.assertEqual(graph.extract_identifiers(q), ["C-1047", "MOT-0000024"])

    def test_none_found(self):
        self.assertEqual(graph.extract_identifiers("what is the reserve?"), [])

    def test_no_duplicates(self):
        self.assertEqual(graph.extract_identifiers("C-1047 and C-1047"), ["C-1047"])

    def test_five_digit_number_is_not_a_claim(self):
        self.assertEqual(graph.extract_identifiers("C-10477"), [])


class GraphRetrieverTests(unittest.TestCase):
    def setUp(self):
        self.r = graph.GraphRetriever(driver=object(), chunk_index=INDEX)

    def test_counts_and_ranking(self):
        facts = [fact("A:p1:c1"), fact("A:p1:c1", "B:p1:c1"), fact("A:p1:c1")]
        with mock.patch.object(graph.queries, "facts_about", return_value=facts):
            hits = self.r.search("reserve for C-1047")
        self.assertEqual([h["chunk_id"] for h in hits], ["A:p1:c1", "B:p1:c1"])
        self.assertEqual(hits[0]["score"], 3.0)
        self.assertEqual(hits[0]["method"], "graph")

    def test_no_identifier_means_no_hits_and_no_db_call(self):
        with mock.patch.object(graph.queries, "facts_about") as fa:
            self.assertEqual(self.r.search("what is the reserve?"), [])
            fa.assert_not_called()

    def test_unknown_chunk_is_skipped(self):
        with mock.patch.object(graph.queries, "facts_about", return_value=[fact("NOPE:p1:c1", "A:p1:c1")]):
            ids = [h["chunk_id"] for h in self.r.search_all("C-1047")]
        self.assertEqual(ids, ["A:p1:c1"])

    def test_split_and_dataset_filters(self):
        facts = [fact("A:p1:c1", "T:p1:c1")]
        with mock.patch.object(graph.queries, "facts_about", return_value=facts):
            self.assertEqual([h["chunk_id"] for h in self.r.search_all("C-1047", split="test")], ["T:p1:c1"])
            self.assertEqual([h["chunk_id"] for h in self.r.search_all("C-1047", dataset="strata")], ["A:p1:c1"])

    def test_two_identifiers_both_queried(self):
        with mock.patch.object(graph.queries, "facts_about", return_value=[fact("A:p1:c1")]) as fa:
            self.r.search_all("C-1047 MOT-0000024")
        self.assertEqual(fa.call_count, 2)


if __name__ == "__main__":
    unittest.main()
