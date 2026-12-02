"""Run LLM extraction configs sequentially over a split (resumable from the cache).

    python scripts/run_phase2_llm.py --split development --configs qwen:ontology,mistral:ontology
    python scripts/run_phase2_llm.py --split test --configs qwen:ontology --frozen   # needs config/phase2_freeze.json

Models run one after another (never concurrently). Wrap in ``caffeinate -i``.
Writes data/processed/extraction/llm_runs/<model>_<mode>_<split>.jsonl (one line per chunk)
and appends progress to data/processed/extraction/llm_runs/progress.log.
"""
import argparse
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.extraction import common as C, llm_extract as L, ontology as O  # noqa: E402
from src.extraction.freeze import check_frozen  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--split', required=True, choices=['development', 'test', 'all'])
    ap.add_argument('--configs', required=True)
    ap.add_argument('--frozen', action='store_true')
    args = ap.parse_args()
    configs = [tuple(c.split(':')) for c in args.configs.split(',')]
    if args.split in ('test', 'all'):
        if not args.frozen:
            sys.exit('Test chunks require --frozen (settings must be frozen first)')
        for model, mode in configs:
            check_frozen(f'{model}-{mode}')
    info = L.server_info()
    onto = O.load()
    chunks = C.load_chunks(args.split)
    out_dir = C.OUT / 'llm_runs'
    out_dir.mkdir(parents=True, exist_ok=True)
    log = open(out_dir / 'progress.log', 'a', encoding='utf-8')
    for model, mode in configs:
        digest = info['models'][model]['digest']
        rows = []
        started = time.time()
        for i, chunk in enumerate(chunks, 1):
            r = L.extract(chunk, model, mode, onto, digest)
            rows.append({k: r[k] for k in ('chunk_id', 'model', 'model_digest', 'mode', 'request_sha256', 'json_failed',
                                           'repaired', 'latency_s', 'prompt_tokens', 'output_tokens')}
                        | {'n_triplets': len(r['triplets']), 'cached': r['cached'],
                           **{k: chunk[k] for k in C.CARRY}})
            msg = f"{time.strftime('%H:%M:%S')} {model}:{mode} {args.split} {i}/{len(chunks)} {chunk['chunk_id']} " \
                  f"{'cached' if r['cached'] else str(r['latency_s']) + 's'} n={len(r['triplets'])} json_failed={r['json_failed']}"
            print(msg, flush=True)
            log.write(msg + '\n')
            log.flush()
        C.write_jsonl(out_dir / f'{model}_{mode}_{args.split}.jsonl', rows)
        meta = {'model': info['models'][model], 'ollama_version': info['ollama_version'], 'mode': mode, 'split': args.split,
                'options': L.OPTIONS, 'prompt_sha256': {k: C.sha256_file(p) for k, p in L.prompt_files(mode).items()},
                'chunks': len(rows), 'wall_s': round(time.time() - started, 1), 'finished': time.strftime('%Y-%m-%dT%H:%M:%S%z')}
        C.write_json(out_dir / f'{model}_{mode}_{args.split}.meta.json', meta)
    log.close()


if __name__ == '__main__':
    main()
