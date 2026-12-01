"""Score retrievers against the Phase 1 answer key.

The answer key is read ONLY here, for scoring. It is never indexed and never
passed to a retriever. Unanswerable questions (no gold chunks) are excluded
from Recall/MRR/nDCG but still timed.
"""
import json
import time
from pathlib import Path

from src.retrieval import corpus
from src.retrieval import metrics as M

KS = (1, 5, 10)
GROUPS = {
    "all_answerable": None,
    "single_page": "single_page",        # single-hop
    "multi_document": "multi_document",  # multi-hop
}


def load_answer_key(split, data_dir=None):
    data_dir = Path(data_dir) if data_dir else corpus.DATA_DIR
    path = data_dir / "phase1" / "evaluation" / f"qa_{split}.jsonl"
    key = {}
    with open(path) as f:
        for line in f:
            q = json.loads(line)
            gold = sorted({p["chunk_id"] for p in q.get("answer_parts", [])})
            key[q["question_id"]] = {"kind": q["kind"], "gold": gold}
    return key


def run_system(search_fn, questions, answer_key, k=10):
    """search_fn(query, k, split) -> list of Hit dicts. Returns per-question rows."""
    rows = []
    for q in questions:
        qid = q["question_id"]
        if qid not in answer_key:
            raise KeyError(f"question {qid} missing from the answer key")
        info = answer_key[qid]
        start = time.perf_counter()
        hits = search_fn(q["question"], k, q["split"])
        latency_ms = (time.perf_counter() - start) * 1000.0
        ranked = [h["chunk_id"] for h in hits]
        row = {"question_id": qid, "kind": info["kind"], "gold": info["gold"],
               "ranked": ranked, "latency_ms": latency_ms}
        if info["gold"]:
            for mode, twin in (("strict", False), ("twin", True)):
                scores = {f"recall@{kk}": M.recall_at_k(ranked, info["gold"], kk, twin) for kk in KS}
                scores["mrr"] = M.reciprocal_rank(ranked, info["gold"], twin)
                scores["ndcg@10"] = M.ndcg_at_k(ranked, info["gold"], 10, twin)
                row[mode] = scores
        rows.append(row)
    return rows


def summarize(rows):
    groups = {}
    for name, kind in GROUPS.items():
        sel = [r for r in rows if "strict" in r and (kind is None or r["kind"] == kind)]
        entry = {"n": len(sel)}
        for mode in ("strict", "twin"):
            if sel:
                entry[mode] = {m: sum(r[mode][m] for r in sel) / len(sel) for m in sel[0][mode]}
            else:
                entry[mode] = {}
        groups[name] = entry
    latency = M.summarize_latency([r["latency_ms"] for r in rows]) if rows else {}
    return {"groups": groups, "latency": latency}
