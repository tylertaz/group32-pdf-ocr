import argparse
import json
import re
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.retrieval import corpus
from src.retrieval.pipeline import build_pipeline


def norm(text):
    return re.sub(r"[\s€$]", "", str(text)).lower()


def gold_values(gold_answer):
    values = []
    for part in str(gold_answer).split(";"):
        part = part.strip()
        values.append(part.rsplit(": ", 1)[-1] if ": " in part else part)
    return values


def matches(gold_answer, system_answer):
    return bool(system_answer) and all(norm(v) in norm(system_answer) for v in gold_values(gold_answer))


def load_key(split):
    path = corpus.DATA_DIR / "phase1" / "evaluation" / f"qa_{split}.jsonl"
    with open(path) as f:
        return {q["question_id"]: q for q in map(json.loads, f)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--split", default="development", choices=["development", "test"])
    ap.add_argument("--final", action="store_true")
    ap.add_argument("--only", default=None, help="comma-separated question ids")
    ap.add_argument("--out", default=None)
    args = ap.parse_args()
    if args.split == "test" and not args.final:
        sys.exit("The test split is locked. Freeze the config first, then pass --final (run once).")

    questions = corpus.load_questions(args.split)
    if args.only:
        wanted = set(args.only.split(","))
        questions = [q for q in questions if q["question_id"] in wanted]
    key = load_key(args.split)

    pipe = build_pipeline()
    rows = []
    try:
        for q in questions:
            g = key[q["question_id"]]
            start = time.perf_counter()
            r = pipe.ask(q["question"], split=args.split)
            secs = time.perf_counter() - start
            if g["kind"] == "unanswerable":
                verdict = "OK (declined)" if r["declined"] else "SHOULD HAVE DECLINED"
            elif r["declined"]:
                verdict = "DECLINED"
            else:
                verdict = "OK" if matches(g.get("answer"), r["answer"]) else "CHECK"
            rows.append({"question_id": q["question_id"], "kind": g["kind"], "question": q["question"],
                         "verdict": verdict, "declined": r["declined"], "reason": r["reason"],
                         "answer": r["answer"], "citations": r["citations"], "raw_model_output": r["raw_model_output"],
                         "gold_answer": g.get("answer"), "context_chunk_ids": r["context_chunk_ids"],
                         "seconds": secs})
            print(f"{q['question_id']} {g['kind'][:10]:10s} {verdict:21s} sys={str(r['answer'])[:45]} | "
                  f"gold={str(g.get('answer'))[:45]} {r['reason'] or ''}", flush=True)
    finally:
        pipe.close()

    ans = [x for x in rows if x["kind"] != "unanswerable"]
    una = [x for x in rows if x["kind"] == "unanswerable"]
    print()
    print(f"answerable ({len(ans)}): OK={sum(x['verdict'] == 'OK' for x in ans)} "
          f"CHECK={sum(x['verdict'] == 'CHECK' for x in ans)} "
          f"DECLINED={sum(x['verdict'] == 'DECLINED' for x in ans)}")
    print(f"unanswerable ({len(una)}): declined={sum(x['declined'] for x in una)} "
          f"answered={sum(not x['declined'] for x in una)}")
    out = Path(args.out or f"reports/phase4_answers_{args.split}.json")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(rows, indent=2))
    print("wrote", out)


if __name__ == "__main__":
    main()
