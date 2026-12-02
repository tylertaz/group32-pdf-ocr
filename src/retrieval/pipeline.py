import re

from src.retrieval import answer, corpus

DEFAULTS = {"bm25_weight": 3.0, "graph_weight": 2.0, "k": 5}
PAGE_RE = re.compile(r"\bpage\s+(\d+)\b", re.IGNORECASE)


def requested_page(question):
    match = PAGE_RE.search(question)
    return int(match.group(1)) if match else None


class Pipeline:
    def __init__(self, retriever, driver=None):
        self.retriever = retriever
        self.driver = driver

    def ask(self, question, split=None, k=DEFAULTS["k"], llm=answer.call_ollama, min_score=None):
        page = requested_page(question)
        hits = self.retriever.search(question, k=max(k, 15) if page else k, split=split)
        if page is not None:
            hits = [h for h in hits if h.get("page") == page][:k]
        result = answer.answer_question(question, hits, llm=llm, min_score=min_score, max_chunks=k)
        result["retrieved"] = hits
        return result

    def facts_for_chunk(self, chunk_id, limit=12):
        if self.driver is None:
            return []
        try:
            from src.kg import queries
            rows = queries.facts_for_chunk(self.driver, chunk_id, None)
        except Exception:
            return []
        out = []
        for f in rows[:limit]:
            obj = f.get("object") or {}
            value = obj.get("value") or obj.get("name") or obj.get("text") or str(obj)
            out.append({
                "subject": (f.get("subject") or {}).get("name", ""),
                "field": f.get("field", ""),
                "object": str(value),
            })
        return out

    def close(self):
        if self.driver is not None:
            self.driver.close()


def build_pipeline(with_graph=True, bm25_weight=DEFAULTS["bm25_weight"],
                   graph_weight=DEFAULTS["graph_weight"], cache_dir="data/processed/phase4"):
    from src.kg import loader
    from src.retrieval.bm25 import BM25Retriever
    from src.retrieval.dense import DenseRetriever
    from src.retrieval.graph import GraphRetriever
    from src.retrieval.hybrid import HybridRetriever

    chunks = corpus.load_chunks()
    bm25 = BM25Retriever(chunks)
    dense = DenseRetriever(chunks, cache_dir=cache_dir, chunks_sha=corpus.chunks_sha256())
    driver = graph = None
    if with_graph:
        driver = loader.connect()
        graph = GraphRetriever(driver, corpus.chunk_index(chunks))
    weights = {"bm25": bm25_weight, "vector": 1.0, "graph": graph_weight}
    return Pipeline(HybridRetriever(bm25, dense, weights=weights, graph=graph), driver)
