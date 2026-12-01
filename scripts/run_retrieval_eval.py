"""Run BM25, vector and hybrid retrieval on a question split and report metrics.

The test split is locked: it needs --final, and should be run once after the
configuration is frozen.
"""
import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.kg import loader
from src.retrieval import corpus, evaluate
from src.retrieval.bm25 import BM25Retriever
from src.retrieval.dense import DenseRetriever
from src.retrieval.graph import GraphRetriever
from src.retrieval.hybrid import HybridRetriever


def fmt(entry):
    s = entry["strict"]
    t = entry["twin"]
    if not s:
        return f"n={entry['n']} (no data)"
    return (f"n={entry['n']:2d} R@1={s['recall@1']:.3f} R@5={s['recall@5']:.3f} "
            f"R@10={s['recall@10']:.3f} MRR={s['mrr']:.3f} nDCG@10={s['ndcg@10']:.3f}"
            f" | twin-aware R@10={t['recall@10']:.3f} MRR={t['mrr']:.3f}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--split", default="development", choices=["development", "test"])
    ap.add_argument("--final", action="store_true", help="required to run the locked test split")
    ap.add_argument("--k", type=int, default=10)
    ap.add_argument("--bm25-weight", type=float, default=3.0)
    ap.add_argument("--graph", action="store_true", help="add graph retrieval (needs Neo4j)")
    ap.add_argument("--graph-weight", type=float, default=1.0)
    ap.add_argument("--out", default=None)
    args = ap.parse_args()
    if args.split == "test" and not args.final:
        sys.exit("The test split is locked. Freeze the config first, then pass --final (run once).")

    chunks = corpus.load_chunks()
    sha = corpus.chunks_sha256()
    bm25 = BM25Retriever(chunks)
    dense = DenseRetriever(chunks, cache_dir="data/processed/phase4", chunks_sha=sha)
    hybrid = HybridRetriever(bm25, dense, weights={"bm25": args.bm25_weight, "vector": 1.0})
    systems = {"bm25": bm25, "vector": dense, "hybrid": hybrid}
    if args.graph:
        driver = loader.connect()
        graph = GraphRetriever(driver, corpus.chunk_index(chunks))
        systems["graph"] = graph
        systems["hybrid_graph"] = HybridRetriever(
            bm25, dense, graph=graph,
            weights={"bm25": args.bm25_weight, "vector": 1.0, "graph": args.graph_weight})

    for r in systems.values():  # warm-up so the model load is not timed
        r.search("warm up", k=1)

    questions = corpus.load_questions(args.split)
    answer_key = evaluate.load_answer_key(args.split)
    report = {
        "split": args.split,
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "chunks_sha256": sha,
        "config": {"bm25": {"k1": 1.5, "b": 0.75}, "dense_model": dense.model_name,
                   "window_words": dense.window_words, "stride_words": dense.stride_words,
                   "rrf_k": hybrid.rrf_k, "pool": hybrid.pool, "weights": hybrid.weights, "k": args.k,
                   "graph_weight": args.graph_weight if args.graph else None},
        "systems": {},
    }
    for name, r in systems.items():
        rows = evaluate.run_system(
            lambda q, k, split, r=r: r.search(q, k=k, split=split),
            questions, answer_key, k=args.k)
        summary = evaluate.summarize(rows)
        report["systems"][name] = {"summary": summary, "rows": rows}
        print(f"\n== {name} ({args.split}) ==")
        for group, entry in summary["groups"].items():
            print(f"  {group:15s} {fmt(entry)}")
        lat = summary["latency"]
        print(f"  latency ms: mean={lat['mean_ms']:.1f} p50={lat['p50_ms']:.1f} p95={lat['p95_ms']:.1f}")

    out = Path(args.out or f"reports/phase4_retrieval_{args.split}.json")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, indent=2))
    print(f"\nwrote {out}")


if __name__ == "__main__":
    main()
