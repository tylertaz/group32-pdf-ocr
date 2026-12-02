"""Compute page CER/WER against source-checked references with explicit review provenance."""
import argparse
import csv
import json
import hashlib
import re
import unicodedata
from pathlib import Path

from jiwer import cer, wer

ROOT = Path(__file__).resolve().parents[1]


def normalize(text):
    text = unicodedata.normalize('NFKC', text)
    text = re.sub(r'(?<=\w)-\s*\n\s*(?=\w)', '', text)
    return ' '.join(text.split())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--mode', choices=['auto', 'native', 'ocr'], default='auto')
    parser.add_argument('--references', type=Path, default=ROOT/'data/reference/parsing/references.csv')
    parser.add_argument('--split', choices=['development','test'], help='Score one partition; never pool development and test')
    policy=parser.add_mutually_exclusive_group()
    policy.add_argument('--include-provisional', action='store_true',
                        help='Include provisional reference candidates in a preliminary report')
    policy.add_argument('--require-human-review',action='store_true',
                        help='Optional strict evaluation of human-verified references only')
    parser.add_argument('--output-root', type=Path, default=ROOT/'data/processed')
    args = parser.parse_args()
    project_policy=json.loads((ROOT/'config/reference_policy.json').read_text())
    require_human=args.require_human_review or (project_policy['manual_verification_required'] and not args.include_provisional)
    predictions = {(p['document_id'], str(p['page'])): p for p in
                   map(json.loads, (args.output_root/args.mode/'pages.jsonl').read_text().splitlines())}
    rows, skipped, out_of_split, group_texts, source_texts = [], 0, 0, {}, {}
    for ref in csv.DictReader(args.references.open()):
        if args.split and ref['split']!=args.split:
            out_of_split+=1
            continue
        if ref['status'] != 'verified' and not (not require_human and ref['status'] == 'provisional_review'):
            skipped += 1
            continue
        if not ref['reviewer'].strip() or ref['reading_order_checked'].lower() != 'yes':
            raise SystemExit(f"Verified reference lacks reviewer/reading-order check: {ref['document_id']} p{ref['page']}")
        key = ref['document_id'], ref['page']
        if key not in predictions:
            raise SystemExit(f'Missing prediction for verified page: {key}')
        predicted = predictions[key]
        if predicted.get('split') and predicted['split']!=ref['split']:
            raise SystemExit(f'Prediction/reference partition mismatch: {key}')
        reference_path=ROOT/ref['reference_path']
        if ref['status']=='provisional_review' and ref.get('reference_sha256'):
            if hashlib.sha256(reference_path.read_bytes()).hexdigest()!=ref['reference_sha256']:
                raise SystemExit(f'Source-checked transcript hash mismatch: {key}')
        if ref['status']=='verified':
            if ref.get('review_type')!='human' or not ref.get('reviewed_at_utc'):
                raise SystemExit(f'Human-verified reference lacks human review provenance: {key}')
            if not ref.get('source_path') or not ref.get('source_sha256') or not ref.get('reference_sha256'):
                raise SystemExit(f'Human-verified reference lacks source/transcript hashes: {key}')
            if (hashlib.sha256((ROOT/ref['source_path']).read_bytes()).hexdigest()!=ref['source_sha256']
                    or predicted.get('sha256')!=ref['source_sha256']
                    or hashlib.sha256(reference_path.read_bytes()).hexdigest()!=ref['reference_sha256']):
                raise SystemExit(f'Human-verified source/transcript hash mismatch: {key}')
        expected = normalize(reference_path.read_text())
        actual = normalize(predicted['text'])
        rows.append(dict(document_id=key[0], page=int(key[1]), dataset=ref['dataset'], split=ref['split'],
                         cer=cer(expected, actual), wer=wer(expected, actual),
                         method=predicted['method'], elapsed_seconds=predicted['elapsed_seconds'],
                         reference_status=ref['status']))
        group_texts.setdefault(ref['dataset'], []).append((expected, actual))
        source_kind = 'image' if Path(predicted['path']).suffix.lower() != '.pdf' else 'pdf'
        source_texts.setdefault(source_kind, []).append((expected, actual))
    partitions={r['split'] for r in rows}
    if len(partitions)>1:
        raise SystemExit('Development and test references must be scored separately; use --split.')
    groups = {dataset: {'pages': len(texts),
                        'corpus_cer': cer([t[0] for t in texts], [t[1] for t in texts]),
                        'corpus_wer': wer([t[0] for t in texts], [t[1] for t in texts])}
              for dataset, texts in group_texts.items()}
    source_groups = {kind: {'pages': len(texts),
                            'corpus_cer': cer([t[0] for t in texts], [t[1] for t in texts]),
                            'corpus_wer': wer([t[0] for t in texts], [t[1] for t in texts])}
                     for kind, texts in source_texts.items()}
    human_verified = sum(r['reference_status'] == 'verified' for r in rows)
    provisional_review = sum(r['reference_status'] == 'provisional_review' for r in rows)
    report = dict(mode=args.mode, verified_pages=human_verified, provisional_review_pages=provisional_review,
                  reference_policy='human_only' if require_human else 'source_checked',
                  scored_pages=len(rows), unverified_pages_skipped=skipped, by_dataset=groups,
                  out_of_split_references_skipped=out_of_split,
                  evaluation_scope=next(iter(partitions)) if partitions else 'no_scored_references',
                  by_source_type=source_groups,
                  mean_page_cer=sum(r['cer'] for r in rows)/len(rows) if rows else None,
                  mean_page_wer=sum(r['wer'] for r in rows)/len(rows) if rows else None,
                  status=('preliminary_provisional_review' if provisional_review else 'evaluated') if rows else 'awaiting_verified_transcripts', pages=rows,
                  limitations=[('Development pages are not held-out performance.' if partitions=={'development'} else
                                 'Test split labels do not establish independent annotation, frozen models or unseen templates; consult the split audit.'),
                               'Source-checked references are accepted for this project; independent human annotation is an optional additional check.',
                               'Clean/scanned twins are correlated; these scores do not establish statistical significance.',
                               'CER/WER include reading-order and formatting differences; table correctness needs separate evaluation.'],
                  normalization='NFKC, line-break dehyphenation, collapsed whitespace; case preserved')
    filename = 'evaluation_provisional.json' if args.include_provisional else 'evaluation.json'
    output = args.output_root/args.mode/filename
    output.write_text(json.dumps(report, indent=2)+'\n')
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    main()
