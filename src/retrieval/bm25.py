"""BM25 keyword retriever over Phase 1 chunks.

Scores are computed with rank_bm25.BM25Okapi over our own tokenizer, so IDs
like C-1047 and amounts like 44,700.00 stay searchable. IDF statistics come
from the whole corpus; split/dataset filters are applied to the results
BEFORE ranking. Non-positive scores are kept (in a 70-chunk corpus a common
term can get a floored idf), so search() returns exactly
min(k, number of eligible chunks) hits.
"""
from rank_bm25 import BM25Okapi

from src.retrieval.hits import make_hit, sort_hits
from src.retrieval.tokenize import tokenize


class BM25Retriever:
    def __init__(self, chunks, tokenizer=tokenize, k1=1.5, b=0.75):
        self.chunks = list(chunks)
        self.chunk_ids = [c["chunk_id"] for c in self.chunks]
        self.tokenizer = tokenizer
        tokenized_corpus = [tokenizer(c["text"]) for c in self.chunks]
        self.bm25 = BM25Okapi(tokenized_corpus, k1=k1, b=b)

    def search_all(self, query, split=None, dataset=None):
        """Every eligible chunk, ranked. Empty/token-less query gives []."""
        tokens = self.tokenizer(query)
        if not tokens:
            return []
        scores = self.bm25.get_scores(tokens)
        hits = []
        for chunk, score in zip(self.chunks, scores):
            if split is not None and chunk["split"] != split:
                continue
            if dataset is not None and chunk["dataset"] != dataset:
                continue
            hits.append(make_hit(chunk, float(score), 0, "bm25"))
        return sort_hits(hits)

    def search(self, query, k=10, split=None, dataset=None):
        """Top k hits. Ties are broken by chunk_id (done in sort_hits)."""
        return self.search_all(query, split, dataset)[:k]
