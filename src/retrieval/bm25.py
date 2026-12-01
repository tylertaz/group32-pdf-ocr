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
        return self.search_all(query, split, dataset)[:k]
