"""Combine saved pilot/extension results without repeating OCR."""
import json
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main():
    for mode in ['native', 'auto', 'ocr']:
        output = ROOT/f'data/processed/reference_pool/{mode}'
        output.mkdir(parents=True, exist_ok=True)
        inputs = [ROOT/f'data/processed/{mode}', ROOT/f'data/processed/reference_extension/{mode}']
        pages, chunks = [], []
        for directory in inputs:
            report = json.loads((directory/'summary.json').read_text())
            if report['failures']:
                raise SystemExit(f'Failed source run: {directory}')
            pages += [json.loads(s) for s in (directory/'pages.jsonl').read_text().splitlines()]
            chunks += [json.loads(s) for s in (directory/'chunks.jsonl').read_text().splitlines()]
        if len(pages) != 40 or len({(p['document_id'], p['page']) for p in pages}) != 40:
            raise SystemExit('Expected exactly 40 distinct reference-pool pages')
        for name, records in [('pages.jsonl', pages), ('chunks.jsonl', chunks)]:
            (output/name).write_text(''.join(json.dumps(r, ensure_ascii=False)+'\n' for r in records))
        (output/'summary.json').write_text(json.dumps(dict(mode=mode, pages=len(pages), chunks=len(chunks),
            methods=dict(Counter(p['method'] for p in pages)), failures=[],
            limitations=['Development reference pool; paired scan/clean pages are not independent samples.',
                         'Auto routing is a heuristic, not a learned router.']), indent=2)+'\n')
        print(f'{mode}: combined {len(pages)} pages, {len(chunks)} chunks')


if __name__ == '__main__':
    main()
