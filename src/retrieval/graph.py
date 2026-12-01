import re

from src.kg import queries
from src.retrieval.hits import make_hit, sort_hits

CLAIM_RE = re.compile(r"\bC-\d{4}\b", re.IGNORECASE)
POLICY_RE = re.compile(r"\b[A-Z]{2,3}-\d{7}\b", re.IGNORECASE)


def extract_identifiers(query):
    found = []
    for rx in (CLAIM_RE, POLICY_RE):
        for match in rx.findall(query):
            ident = match.upper()
            if ident not in found:
                found.append(ident)
    return found


class GraphRetriever:
    def __init__(self, driver, chunk_index):
        self.driver = driver
        self.chunk_index = chunk_index

    def candidates(self, query, split=None):
        counts = {}
        for ident in extract_identifiers(query):
            for fact in queries.facts_about(self.driver, ident, split=split):
                for citation in fact["citations"]:
                    cid = citation["chunk_id"]
                    counts[cid] = counts.get(cid, 0) + 1
        return counts

    def search_all(self, query, split=None, dataset=None):
        hits = []
        for cid, n in self.candidates(query, split=split).items():
            chunk = self.chunk_index.get(cid)
            if chunk is None:
                continue
            if split is not None and chunk["split"] != split:
                continue
            if dataset is not None and chunk["dataset"] != dataset:
                continue
            hits.append(make_hit(chunk, float(n), 0, "graph"))
        return sort_hits(hits)

    def search(self, query, k=10, split=None, dataset=None):
        return self.search_all(query, split, dataset)[:k]
