"""Hybrid retrieval: BM25 + dense vectors fused with reciprocal rank fusion.

RRF ignores raw scores (BM25 scores and cosine similarities are on different
scales) and uses only ranks: score(chunk) = sum over methods of
1 / (rrf_k + rank in that method). A chunk missing from a method's list simply
gets no contribution from it.
"""
from src.retrieval.hits import make_hit, sort_hits


def rrf(rankings, rrf_k=60, top_k=10):
    """Fuse {method_name: ranked Hit list} into 'hybrid' hits.

    Each fused hit has an extra key 'components' = {method_name: rank}.
    Ties are broken by chunk_id. top_k=None returns every fused chunk.
    """
    scores = {}
    first_seen = {}
    components = {}
    for method in sorted(rankings):  # fixed order keeps float sums deterministic
        for hit in rankings[method]:
            cid = hit["chunk_id"]
            scores[cid] = scores.get(cid, 0.0) + 1.0 / (rrf_k + hit["rank"])
            first_seen.setdefault(cid, hit)
            components.setdefault(cid, {})[method] = hit["rank"]
    fused = [
        make_hit(first_seen[cid], score, 0, "hybrid", components=components[cid])
        for cid, score in scores.items()
    ]
    fused = sort_hits(fused)
    return fused if top_k is None else fused[:top_k]


class HybridRetriever:
    def __init__(self, bm25, dense, rrf_k=60, pool=50):
        self.bm25 = bm25
        self.dense = dense
        self.rrf_k = rrf_k
        self.pool = pool

    def search_all(self, query, split=None, dataset=None):
        rankings = {
            "bm25": self.bm25.search_all(query, split=split, dataset=dataset)[: self.pool],
            "vector": self.dense.search_all(query, split=split, dataset=dataset)[: self.pool],
        }
        return rrf(rankings, rrf_k=self.rrf_k, top_k=None)

    def search(self, query, k=10, split=None, dataset=None):
        return self.search_all(query, split, dataset)[:k]
