"""Create the human-audit sheets (labels are left EMPTY for people to fill in).

    python scripts/make_audit_sheets.py --method qwen-ontology

reports/audit/accepted_sample_100.csv
    100 accepted triplets, fixed seed, stratified by dataset (proportional, at least
    5 per dataset that has accepted triplets). Label column: supported / inferable / unsupported.
reports/audit/double_annotation_20pct_annotator{1,2}.csv
    All accepted triplets on 20% of development chunks (fixed seed, stratified by dataset),
    in two identical copies so two people label independently without seeing each other's labels.
"""
import argparse
import csv
import math
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.extraction import common as C  # noqa: E402

SEED = 32
LABELS = 'supported / inferable / unsupported'
COLUMNS = ['item_id', 'dataset', 'split', 'synthetic', 'document_id', 'page', 'chunk_id', 'chunk_excerpt',
           'subject', 'subject_type', 'predicate', 'field', 'object', 'object_type', 'evidence', 'confidence',
           'label', 'notes']


def excerpt(text, start, end, pad=160):
    a, b = max(0, start - pad), min(len(text), end + pad)
    return ('…' if a else '') + text[a:start] + '[[' + text[start:end] + ']]' + text[end:b] + ('…' if b < len(text) else '')


def row(i, r, chunks):
    p = r['provenance']
    return {'item_id': i, 'dataset': r['dataset'], 'split': r['split'], 'synthetic': r['synthetic'],
            'document_id': p['document_id'], 'page': p['page'], 'chunk_id': p['chunk_id'],
            'chunk_excerpt': excerpt(chunks[p['chunk_id']]['text'], p['start'], p['end']),
            'subject': r['subject']['text'], 'subject_type': r['subject']['type'], 'predicate': r['predicate'],
            'field': r['field'] or '', 'object': r['object']['text'], 'object_type': r['object']['type'],
            'evidence': p['supporting_text'], 'confidence': r['extraction']['confidence'], 'label': '', 'notes': ''}


def write(path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, 'w', newline='', encoding='utf-8') as fh:
        w = csv.DictWriter(fh, fieldnames=COLUMNS)
        w.writeheader()
        w.writerows(rows)


def stratified_counts(sizes, total, minimum=5):
    n = sum(sizes.values())
    counts = {k: min(v, max(minimum, math.floor(total * v / n))) for k, v in sizes.items() if v}
    order = sorted(sizes, key=lambda k: -sizes[k])
    while sum(counts.values()) < min(total, n):
        for k in order:
            if counts[k] < sizes[k] and sum(counts.values()) < total:
                counts[k] += 1
    while sum(counts.values()) > total:
        k = max(counts, key=counts.get)
        counts[k] -= 1
    return counts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--method', required=True)
    args = ap.parse_args()
    records = C.read_jsonl(C.OUT / args.method / 'triplets_validated.jsonl')
    chunks = {c['chunk_id']: c for c in C.load_chunks()}
    rng = random.Random(SEED)
    by_ds = {ds: [r for r in records if r['dataset'] == ds] for ds in C.DATASETS}
    counts = stratified_counts({k: len(v) for k, v in by_ds.items()}, 100)
    sample = []
    for ds, k in counts.items():
        sample += rng.sample(by_ds[ds], k)
    rng.shuffle(sample)
    audit_dir = C.REPORTS / 'audit'
    write(audit_dir / 'accepted_sample_100.csv', [row(i, r, chunks) for i, r in enumerate(sample, 1)])

    dev_chunks = sorted(c['chunk_id'] for c in chunks.values() if c['split'] == 'development')
    chosen = []
    for ds in C.DATASETS:
        ids = sorted(c for c in dev_chunks if chunks[c]['dataset'] == ds)
        chosen += rng.sample(ids, max(1, round(0.2 * len(ids)))) if ids else []
    items = [r for r in records if r['provenance']['chunk_id'] in set(chosen)]
    items.sort(key=lambda r: (r['provenance']['chunk_id'], r['provenance']['start']))
    rows = [row(i, r, chunks) for i, r in enumerate(items, 1)]
    for a in (1, 2):
        write(audit_dir / f'double_annotation_20pct_annotator{a}.csv', rows)
    meta = {'method': args.method, 'seed': SEED, 'labels': LABELS, 'accepted_sample_by_dataset': counts,
            'double_annotation_chunks': chosen, 'double_annotation_items': len(rows),
            'instructions': 'Label each row independently from the chunk excerpt only. supported = stated in the '
                            'evidence; inferable = follows from the page but not stated in the span; unsupported = not '
                            'supported by the page. Do not look at the other annotator\'s file.',
            'status': 'labels pending (to be filled by team members)'}
    C.write_json(audit_dir / 'audit_manifest.json', meta)
    print(meta)


if __name__ == '__main__':
    main()
