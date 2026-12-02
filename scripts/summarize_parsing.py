"""Write a shareable preliminary parsing report without raw document text."""
import csv
import hashlib
import importlib.metadata
import json
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main():
    references = ROOT/'data/reference/parsing/references.csv'
    rows = list(csv.DictReader(references.open()))
    review_log = json.loads((references.parent/'review_log.json').read_text())
    by_page = {(r['document_id'], int(r['page'])): r for r in rows}
    for page in review_log['pages']:
        row = by_page[page['document_id'],page['page']]
        for path, expected in [(ROOT/row['reference_path'], page['reference_sha256']),
                               (ROOT/page['source_path'], page['source_sha256'])]:
            if hashlib.sha256(path.read_bytes()).hexdigest() != expected:
                raise SystemExit(f'Reviewed material changed; rereview before reporting: {path}')
    results = {}
    for mode in ['native','auto','ocr']:
        path = ROOT/f'data/processed/reference_pool/{mode}/evaluation_provisional.json'
        result = json.loads(path.read_text())
        if result['scored_pages'] != 39 or result['verified_pages'] != 0:
            raise SystemExit('Reference set changed; review report configuration.')
        results[mode] = {key: result[key] for key in ['status','scored_pages','verified_pages','provisional_review_pages',
                        'unverified_pages_skipped','by_dataset','by_source_type','normalization']}
    report = dict(generated_at_utc=datetime.now(timezone.utc).isoformat(),
                  scope='Aarav: Phase 1 document parsing',
                  reference_pool_pages=len(rows), reference_statuses=dict(Counter(r['status'] for r in rows)),
                  references_csv_sha256=hashlib.sha256(references.read_bytes()).hexdigest(),
                  versions={name: importlib.metadata.version(name) for name in ['pdfplumber','pypdfium2','pytesseract','jiwer']},
                  results=results,
                  observed_errors=['PDF text order interleaves columns, wrapped table cells and form fields.',
                                   'Native extraction omits graphic/logo text.',
                                   'OCR misses small scan headers and footers and misreads names/punctuation.',
                                   'Dense noisy FUNSD forms/tables remain difficult for the OCR baseline.'],
                  limitations=['Provisional reference review only; no independently human-verified reference pages yet.',
                               'One FUNSD handwriting page requires adjudication and is excluded from every method.',
                               'All pages are development data; clean/scan twins and shared templates are correlated.',
                               'Only one real MassMutual document is in this reference pool.',
                               'Image-only native extraction has no text by definition; its 100% CER/WER is a baseline, not a surprising finding.',
                               'Scores mix reading order with recognition errors and do not measure table-cell correctness.',
                               'Reference transcription and serialization may contain errors; do not present as final benchmark results.'],
                  next_actions=['Independent human review, especially the flagged handwriting page and numeric tables.',
                                'Freeze separate document/template-family test data before tuning.',
                                'Compare OCR preprocessing and modern parsers; train/evaluate the learned router after references are verified.'])
    directory = ROOT/'reports'
    directory.mkdir(exist_ok=True)
    (directory/'parsing_baseline.json').write_text(json.dumps(report,indent=2)+'\n')
    print(f'Preliminary report: {directory / "parsing_baseline.json"}')


if __name__ == '__main__':
    main()
