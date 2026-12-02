"""Create review templates without treating parser output as ground truth."""
import csv
import argparse
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--pages', type=Path, default=ROOT/'data/processed/auto/pages.jsonl')
    parser.add_argument('--selection', type=Path, default=ROOT/'data/selection/pilot.json')
    args = parser.parse_args()
    pages = [json.loads(line) for line in args.pages.read_text().splitlines()]
    selection = {d['document_id']: d for d in json.loads(args.selection.read_text())['documents']}
    directory = ROOT/'data/reference/parsing'
    directory.mkdir(parents=True, exist_ok=True)
    csv_path = directory/'references.csv'
    existing = {}
    if csv_path.exists():
        existing = {(r['document_id'], r['page']): r for r in csv.DictReader(csv_path.open())}
    rows = []
    for index, page in enumerate(pages, 1):
        key = page['document_id'], str(page['page'])
        if key in existing:
            rows.append(existing.pop(key))
            continue
        path = directory/f'page-{index:03d}.txt'
        draft = directory/f'page-{index:03d}.prediction.txt'
        # Keep the prediction separate: an empty reference cannot be mistaken for a checked transcript.
        if not draft.exists():
            draft.write_text(page['text']+'\n')
        source_kind = 'manual_transcript_needed'
        reference_text = ''
        if page['dataset'] == 'funsd':
            image = ROOT/selection[page['document_id']]['path']
            annotation = image.parent.parent/'annotations'/(image.stem+'.json')
            form = json.loads(annotation.read_text())['form']
            reference_text = '\n'.join(item['text'] for item in form)
            source_kind = 'FUNSD_annotation_order_needs_review'
        if not path.exists():
            path.write_text(reference_text)
        rows.append(dict(document_id=page['document_id'], page=page['page'], dataset=page['dataset'],
                         split=page['split'], reference_path=path.relative_to(ROOT).as_posix(),
                         prediction_draft=draft.relative_to(ROOT).as_posix(),
                         status='needs_review', reference_kind=source_kind, reviewer='',
                         reading_order_checked='', tables_checked='', notes=''))
    rows.extend(existing.values())
    if rows:
        with csv_path.open('w', newline='') as file:
            writer = csv.DictWriter(file, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)
    print(f'{len(rows)} review entries: {csv_path}. No references automatically marked verified.')


if __name__ == '__main__':
    main()
