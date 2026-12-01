import unittest

from src.retrieval.hits import make_hit
from src.retrieval.hybrid import HybridRetriever, rrf


def chunk(chunk_id, text="some text"):
    return {
        "chunk_id": chunk_id,
        "document_id": chunk_id.split(":")[0],
        "group_id": "group-x",
        "dataset": "strata",
        "page": 1,
        "method": "pdfplumber",
        "text": text,
        "split": "development",
        "synthetic": True,
    }


def hit(chunk_id, rank, method):
    return make_hit(chunk(chunk_id, text="text of " + chunk_id), 1.0 / rank, rank, method)


class Stub:
    def __init__(self, hits):
        self.hits = hits

    def search_all(self, query, split=None, dataset=None):
        return list(self.hits)


class RRFTests(unittest.TestCase):
    def test_chunk_in_both_lists_beats_single_list_leader(self):
        rankings = {
            "bm25": [hit("X:p1:c1", 1, "bm25"), hit("Y:p1:c1", 2, "bm25")],
            "vector": [hit("Z:p1:c1", 1, "vector"), hit("Y:p1:c1", 2, "vector")],
        }
        fused = rrf(rankings)
        self.assertEqual(fused[0]["chunk_id"], "Y:p1:c1")
        self.assertEqual(fused[0]["method"], "hybrid")

    def test_score_formula_and_components(self):
        rankings = {
            "bm25": [hit("Y:p1:c1", 2, "bm25")],
            "vector": [hit("Y:p1:c1", 3, "vector")],
        }
        top = rrf(rankings, rrf_k=60)[0]
        self.assertAlmostEqual(top["score"], 1 / 62 + 1 / 63)
        self.assertEqual(top["components"], {"bm25": 2, "vector": 3})

    def test_single_method_chunk_still_appears(self):
        rankings = {"bm25": [hit("X:p1:c1", 1, "bm25")], "vector": []}
        self.assertEqual([h["chunk_id"] for h in rrf(rankings)], ["X:p1:c1"])

    def test_ties_broken_by_chunk_id(self):
        rankings = {
            "bm25": [hit("B:p1:c1", 1, "bm25")],
            "vector": [hit("A:p1:c1", 1, "vector")],
        }
        self.assertEqual([h["chunk_id"] for h in rrf(rankings)], ["A:p1:c1", "B:p1:c1"])

    def test_top_k_limits_and_ranks_are_one_based(self):
        rankings = {"bm25": [hit("A:p1:c1", 1, "bm25"), hit("B:p1:c1", 2, "bm25"), hit("C:p1:c1", 3, "bm25")]}
        fused = rrf(rankings, top_k=2)
        self.assertEqual([h["rank"] for h in fused], [1, 2])

    def test_metadata_kept(self):
        rankings = {"bm25": [hit("A:p1:c1", 1, "bm25")]}
        top = rrf(rankings)[0]
        self.assertEqual(top["text"], "text of A:p1:c1")
        self.assertEqual(top["split"], "development")
        self.assertEqual(top["group_id"], "group-x")

    def test_empty_rankings(self):
        self.assertEqual(rrf({"bm25": [], "vector": []}), [])


class HybridRetrieverTests(unittest.TestCase):
    def test_pool_limits_each_list(self):
        bm25 = Stub([hit(c + ":p1:c1", i + 1, "bm25") for i, c in enumerate("ABCDE")])
        dense = Stub([hit(c + ":p1:c1", i + 1, "vector") for i, c in enumerate("EDCBA")])
        fused = HybridRetriever(bm25, dense, pool=2).search_all("q")
        self.assertEqual({h["chunk_id"] for h in fused}, {"A:p1:c1", "B:p1:c1", "E:p1:c1", "D:p1:c1"})

    def test_search_returns_k(self):
        bm25 = Stub([hit("A:p1:c1", 1, "bm25"), hit("B:p1:c1", 2, "bm25")])
        dense = Stub([hit("B:p1:c1", 1, "vector"), hit("A:p1:c1", 2, "vector")])
        r = HybridRetriever(bm25, dense)
        self.assertEqual(len(r.search("q", k=1)), 1)
        self.assertEqual(len(r.search("q", k=10)), 2)

    def test_empty_when_both_empty(self):
        self.assertEqual(HybridRetriever(Stub([]), Stub([])).search("q"), [])


if __name__ == "__main__":
    unittest.main()


class WeightTests(unittest.TestCase):
    def test_bm25_weight_breaks_symmetry(self):
        rankings = {
            "bm25": [hit("X:p1:c1", 1, "bm25")],
            "vector": [hit("Z:p1:c1", 1, "vector")],
        }
        fused = rrf(rankings, weights={"bm25": 3.0, "vector": 1.0})
        self.assertEqual(fused[0]["chunk_id"], "X:p1:c1")
        self.assertAlmostEqual(fused[0]["score"], 3.0 / 61)

    def test_default_weights_unchanged(self):
        rankings = {"bm25": [hit("Y:p1:c1", 2, "bm25")], "vector": [hit("Y:p1:c1", 3, "vector")]}
        self.assertAlmostEqual(rrf(rankings)[0]["score"], 1 / 62 + 1 / 63)


class GraphFusionTests(unittest.TestCase):
    def test_graph_list_boosts_its_chunks(self):
        bm25 = Stub([hit("X:p1:c1", 1, "bm25"), hit("Y:p1:c1", 2, "bm25")])
        dense = Stub([hit("X:p1:c1", 1, "vector"), hit("Y:p1:c1", 2, "vector")])
        graph = Stub([hit("Y:p1:c1", 1, "graph")])
        r = HybridRetriever(bm25, dense, weights={"bm25": 1.0, "vector": 1.0, "graph": 5.0}, graph=graph)
        top = r.search("q")[0]
        self.assertEqual(top["chunk_id"], "Y:p1:c1")
        self.assertEqual(top["components"]["graph"], 1)

    def test_empty_graph_list_changes_nothing(self):
        bm25 = Stub([hit("X:p1:c1", 1, "bm25"), hit("Y:p1:c1", 2, "bm25")])
        dense = Stub([hit("Y:p1:c1", 1, "vector"), hit("X:p1:c1", 2, "vector")])
        plain = HybridRetriever(bm25, dense).search("q")
        with_graph = HybridRetriever(bm25, dense, graph=Stub([])).search("q")
        self.assertEqual([h["chunk_id"] for h in plain], [h["chunk_id"] for h in with_graph])
