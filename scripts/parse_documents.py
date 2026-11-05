"""Parse a frozen pilot with native, OCR-only, or heuristic routing baselines."""
import argparse
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.parsing import chunks, parse_document
from src.preprocessing import VARIANTS


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--selection', type=Path, default=ROOT/'data/selection/pilot.json')
    parser.add_argument('--mode', choices=['auto', 'native', 'ocr'], default='auto')
    parser.add_argument('--dpi', type=int, default=300)
    parser.add_argument('--language', default='eng')
    parser.add_argument('--output-root', type=Path, default=ROOT/'data/processed')
    parser.add_argument('--preprocessing', choices=VARIANTS, default='baseline')
    args = parser.parse_args()
    if args.dpi < 72:
        parser.error('DPI must be at least 72')
    selected = json.loads(args.selection.read_text())['documents']
    output = args.output_root/args.mode
    output.mkdir(parents=True, exist_ok=True)
    failures, methods, count, chunk_count = [], Counter(), 0, 0
    with (output/'pages.jsonl').open('w') as page_file, (output/'chunks.jsonl').open('w') as chunk_file:
        for entry in selected:
            print(f"Parsing {entry['document_id']}", flush=True)
            try:
                for page in parse_document(entry, ROOT, args.mode, args.dpi, args.language, args.preprocessing):
                    page_file.write(json.dumps(page, ensure_ascii=False)+'\n')
                    count += 1
                    methods[page['method']] += 1
                    for chunk in chunks(page):
                        chunk_file.write(json.dumps(chunk, ensure_ascii=False)+'\n')
                        chunk_count += 1
            except Exception as error:
                failures.append({'document_id': entry['document_id'], 'error': str(error)})
    report = dict(mode=args.mode, dpi=args.dpi, language=args.language, preprocessing=args.preprocessing, pages=count,
                  methods=dict(methods), chunks=chunk_count, failures=failures,
                  limitations=['Auto uses a heuristic, not a trained router.',
                               'Chunks are at most 800 tokens; short pages/tails are retained.',
                               'OCR baseline does not reconstruct table cells.',
                               'Reading order and table accuracy require reference-page evaluation.'])
    (output/'summary.json').write_text(json.dumps(report, indent=2)+'\n')
    print(json.dumps(report, indent=2))
    return bool(failures)


if __name__ == '__main__':
    raise SystemExit(main())
