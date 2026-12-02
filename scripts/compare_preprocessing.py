"""Compare fixed OCR preprocessing variants on the existing development pool.

Native pages are reused unchanged; only the 17 image inputs are reprocessed.
Reference answers never participate in preprocessing or variant selection at inference.
"""
import argparse
import csv
import hashlib
import importlib.metadata
import json
import subprocess
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.parsing import chunks, parse_document
from src.preprocessing import VARIANTS


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--variants', nargs='+', choices=VARIANTS, default=list(VARIANTS[1:]))
    parser.add_argument('--summarize-only', action='store_true', help='Reuse completed variant outputs; do not repeat OCR')
    args = parser.parse_args()
    selected = json.loads((ROOT/'data/selection/reference_pool.json').read_text())['documents']
    baseline_root = ROOT/'data/processed/reference_pool'
    baseline = [json.loads(s) for s in (baseline_root/'auto/pages.jsonl').read_text().splitlines()]
    if len(baseline) != 40 or any(d['split'] != 'development' for d in selected):
        raise SystemExit('Expected the complete 40-page development pool')
    for entry in selected:
        if hashlib.sha256((ROOT/entry['path']).read_bytes()).hexdigest() != entry['sha256']:
            raise SystemExit(f"Source changed: {entry['path']}")
    results = {'baseline': json.loads((baseline_root/'auto/evaluation_provisional.json').read_text())}
    all_runs = {'baseline': baseline}
    for variant in args.variants:
        print(f'Variant {variant}', flush=True)
        output_root = ROOT/f'data/processed/preprocessing/{variant}'
        output = output_root/'auto'
        output.mkdir(parents=True, exist_ok=True)
        pages = ([json.loads(s) for s in (output/'pages.jsonl').read_text().splitlines()]
                 if args.summarize_only else [dict(p) for p in baseline if p['method'] != 'tesseract'])
        failures = []
        for entry in ([] if args.summarize_only else selected):
            if not any(p['document_id'] == entry['document_id'] and p['method'] == 'tesseract' for p in baseline):
                continue
            print(f"  {entry['document_id']}", flush=True)
            try:
                pages.extend(parse_document(entry, ROOT, mode='auto', preprocessing=variant))
            except Exception as error:
                failures.append({'document_id':entry['document_id'], 'error':str(error)})
        order = {d['document_id']: i for i,d in enumerate(selected)}
        pages.sort(key=lambda p:(order[p['document_id']],p['page']))
        if args.summarize_only:
            for page in pages:
                if page['method']=='tesseract' and page.get('preprocessing',{}).get('variant')!=variant:
                    raise SystemExit(f'Wrong saved preprocessing variant for {page["document_id"]}')
        summary = dict(variant=variant, pages=len(pages), failures=failures,
                       methods=dict(Counter(p['method'] for p in pages)),
                       native_pages_reused=True, ocr_segmentation='psm 3',
                       parameters='Fixed across all pages; no reference-driven per-page choices')
        (output/'summary.json').write_text(json.dumps(summary,indent=2)+'\n')
        if failures or len(pages) != len(baseline):
            raise SystemExit(f'Incomplete variant; inspect {output / "summary.json"}')
        (output/'pages.jsonl').write_text(''.join(json.dumps(p,ensure_ascii=False)+'\n' for p in pages))
        (output/'chunks.jsonl').write_text(''.join(json.dumps(c,ensure_ascii=False)+'\n' for p in pages for c in chunks(p)))
        subprocess.run([sys.executable, str(ROOT/'scripts/evaluate_parsing.py'), '--output-root',
                        str(output_root), '--include-provisional'],check=True,capture_output=True,text=True)
        results[variant] = json.loads((output/'evaluation_provisional.json').read_text())
        all_runs[variant] = pages
    comparison = {}
    baseline_scores = {(r['document_id'],r['page']):r for r in results['baseline']['pages']}
    for variant,result in results.items():
        changed = [r for r in result['pages'] if baseline_scores[r['document_id'],r['page']]['method']=='tesseract']
        wins = sum(r['cer'] < baseline_scores[r['document_id'],r['page']]['cer']-1e-12 for r in changed)
        losses = sum(r['cer'] > baseline_scores[r['document_id'],r['page']]['cer']+1e-12 for r in changed)
        ocr_pages = [p for p in all_runs[variant] if p['method']=='tesseract']
        comparison[variant] = dict(by_dataset=result['by_dataset'], by_source_type=result['by_source_type'],
            scored_pages=result['scored_pages'], ocr_scored_pages=len(changed),
            ocr_pages_improved=wins, ocr_pages_worsened=losses, ocr_pages_tied=len(changed)-wins-losses,
            total_ocr_seconds=sum(p['elapsed_seconds'] for p in ocr_pages),
            applied_rotation_degrees={p['document_id']:p.get('preprocessing',{}).get('rotation_degrees',0.)
                                      for p in ocr_pages},
            per_page_cer=[dict(document_id=r['document_id'],page=r['page'],cer=r['cer'],
                              delta_from_baseline=r['cer']-baseline_scores[r['document_id'],r['page']]['cer']) for r in changed])
    report = dict(scope='Fixed preprocessing comparison on 40 development pages, 39 provisional references',
        generated_at_utc=datetime.now(timezone.utc).isoformat(),
        inputs_sha256={str(path.relative_to(ROOT)):hashlib.sha256(path.read_bytes()).hexdigest() for path in
                       [ROOT/'data/selection/reference_pool.json',ROOT/'data/reference/parsing/references.csv',
                        ROOT/'src/preprocessing.py', ROOT/'src/parsing.py']},
        reference_text_sha256={r['reference_path']:hashlib.sha256((ROOT/r['reference_path']).read_bytes()).hexdigest()
                               for r in csv.DictReader((ROOT/'data/reference/parsing/references.csv').open())},
        versions={name:importlib.metadata.version(name) for name in ['Pillow','numpy','scipy','pytesseract']},
        variants=comparison,
        preferred_candidate='deskew' if 'deskew' in comparison else None,
        selection_rationale='Deskew improved both corpus CER and WER on image inputs in this development comparison. '
                            'Deskew+adaptive had lower CER but substantially higher WER; no per-page oracle selection is deployed.',
        limitations=['No independently human-verified references; one handwriting page excluded from all scores.',
                     'Only image OCR varies; 23 native PDF pages are reused unchanged.',
                     'Clean/scan twins and shared templates are correlated; no held-out claims or significance tests.',
                     'Parameters are fixed; results do not justify per-page selection using reference answers.',
                     'Baseline timing is from the earlier run; timing is descriptive, not a controlled speed benchmark.',
                     'CER/WER mix reading-order and recognition errors; table-cell reconstruction is not evaluated.',
                     'Deskew searches only small angles; no 90-degree orientation correction.'])
    output_report = ROOT/'reports/ocr_preprocessing.json'
    output_report.write_text(json.dumps(report,indent=2)+'\n')
    print(f'Report: {output_report}',flush=True)


if __name__ == '__main__':
    main()
