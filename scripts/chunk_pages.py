"""Rebuild token chunks from saved pages without rerunning extraction or OCR."""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.parsing import chunks


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--mode', choices=['native', 'auto', 'ocr'], default='auto')
    args = parser.parse_args()
    directory = ROOT/f'data/processed/{args.mode}'
    count = 0
    with (directory/'chunks.jsonl').open('w') as output:
        for line in (directory/'pages.jsonl').read_text().splitlines():
            for chunk in chunks(json.loads(line)):
                output.write(json.dumps(chunk, ensure_ascii=False)+'\n')
                count += 1
    report = json.loads((directory/'summary.json').read_text())
    report['chunks'] = count
    report['limitations'] = [s for s in report['limitations'] if 'Chunks use word counts' not in s]
    limit = 'Chunks are at most 800 tokens; short pages/tails are retained.'
    if limit not in report['limitations']:
        report['limitations'].append(limit)
    (directory/'summary.json').write_text(json.dumps(report, indent=2)+'\n')
    print(f'{args.mode}: {count} token chunks')


if __name__ == '__main__':
    main()
