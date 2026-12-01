import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.retrieval.pipeline import build_pipeline


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("question")
    ap.add_argument("--split", default=None, choices=["development", "test"])
    ap.add_argument("--k", type=int, default=5)
    ap.add_argument("--no-graph", action="store_true", help="skip Neo4j")
    ap.add_argument("--show-raw", action="store_true", help="print the model's raw JSON")
    args = ap.parse_args()

    pipe = build_pipeline(with_graph=not args.no_graph)
    try:
        result = pipe.ask(args.question, split=args.split, k=args.k)
    finally:
        pipe.close()

    print("\nRetrieved:")
    for h in result["retrieved"]:
        print(f"  {h['rank']}. {h['chunk_id']}  score={h['score']:.4f}  {h.get('components', '')}")
    print()
    if result["declined"]:
        print(f"DECLINED ({result['reason']})")
    else:
        print(f"ANSWER: {result['answer']}")
        for c in result["citations"]:
            print(f"  cite {c['chunk_id']} [{c['start']}:{c['end']}]: \"{c['quote']}\"")
    if args.show_raw:
        print("\nraw model output:", result["raw_model_output"])


if __name__ == "__main__":
    main()
