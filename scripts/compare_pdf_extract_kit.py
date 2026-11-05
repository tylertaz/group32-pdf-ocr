"""Compare the layout/OCR-only PDF-Extract-Kit run with the same development pool."""
import csv
import hashlib
import json
import subprocess
import sys
from collections import Counter,defaultdict
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from src.value_metrics import currency_retention,currency_values


def main():
    directory=ROOT/'data/processed/pdf_extract_kit/auto'
    summary=json.loads((directory/'summary.json').read_text())
    pages=[json.loads(line) for line in (directory/'pages.jsonl').read_text().splitlines()]
    expected_pages=[json.loads(line) for line in (ROOT/'data/processed/reference_pool/auto/pages.jsonl').read_text().splitlines()]
    expected={(p['document_id'],p['page']):p for p in expected_pages}
    predictions={(p['document_id'],p['page']):p for p in pages}
    if len(pages)!=40 or set(predictions)!=set(expected):
        raise SystemExit('Comparison requires the same 40 source pages, including failures.')
    for key,p in predictions.items():
        if p['sha256']!=expected[key]['sha256'] or hashlib.sha256((ROOT/p['path']).read_bytes()).hexdigest()!=p['sha256']:
            raise SystemExit(f'Source hash mismatch: {key}')
    subprocess.run([sys.executable,str(ROOT/'scripts/compare_smoldocling.py')],check=True,capture_output=True,text=True)
    subprocess.run([sys.executable,str(ROOT/'scripts/evaluate_parsing.py'),'--output-root',
        str(ROOT/'data/processed/pdf_extract_kit'),'--include-provisional'],check=True,capture_output=True,text=True)
    prior=json.loads((ROOT/'reports/smoldocling_comparison.json').read_text())
    evaluation=json.loads((directory/'evaluation_provisional.json').read_text())
    references=ROOT/'data/reference/parsing/references.csv'
    refs=[r for r in csv.DictReader(references.open()) if r['status'] in {'verified','provisional_review'}]
    pairs=defaultdict(list)
    mismatches=[]
    for ref in refs:
        gold=(ROOT/ref['reference_path']).read_text()
        page=predictions[ref['document_id'],int(ref['page'])]
        pairs[ref['dataset']].append((gold,page['text']))
        gold_values,actual=currency_values(gold),currency_values(page['text'])
        if gold_values!=actual:
            mismatches.append(dict(document_id=ref['document_id'],page=int(ref['page']),
                missing=[dict(currency=k[0],value=k[1],count=n) for k,n in (gold_values-actual).items()],
                extra=[dict(currency=k[0],value=k[1],count=n) for k,n in (actual-gold_values).items()]))
    comparisons=prior['comparisons']
    comparisons['pdf_extract_kit_layout_ocr']=dict(by_dataset=evaluation['by_dataset'],
        by_source_type=evaluation['by_source_type'],scored_pages=evaluation['scored_pages'],
        currency_retention_by_dataset={ds:currency_retention(texts) for ds,texts in pairs.items()},
        currency_mismatches=mismatches,
        layout_region_counts=dict(Counter(r['label'] for p in pages for r in p['layout_regions'])),
        structured_tables_extracted=0,
        note='Official layout and Latin-script OCR models with custom reading-order adapter; table regions are not cell structures.')
    report=dict(scope=summary['scope'],reference_statuses=prior['reference_statuses'],
        references_scored=evaluation['scored_pages'],configuration=summary['configuration'],
        versions=summary['versions'],model_files=summary['model_files'],onnx_conversion=summary['onnx_conversion'],comparisons=comparisons,
        conversion_failures=summary['failures'],
        empty_pages=[dict(document_id=p['document_id'],page=p['page']) for p in pages if not p['text'].strip()],
        per_page_scores=evaluation['pages'],total_page_processing_seconds=sum(p['elapsed_seconds'] for p in pages),
        currency_symbols_scored=['€','$','£'],
        inputs_sha256={str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in
            [ROOT/'config/pdf_extract_kit.json',ROOT/'data/selection/reference_pool.json',references,
             ROOT/'scripts/parse_pdf_extract_kit.py',ROOT/'src/pdf_extract_kit_adapter.py',
             ROOT/'src/parsing.py',ROOT/'src/value_metrics.py',ROOT/'requirements-pdf-extract-kit-lock.txt',
             directory/'pages.jsonl',directory/'chunks.jsonl']},
        limitations=summary['limitations']+[
            'This is a custom assembly of the model toolbox, not a benchmark of MinerU or all PDF-Extract-Kit modules.',
            'Clean/scanned twins and shared templates are correlated.',
            'Failed pages are retained as empty predictions; the same ambiguous reference remains excluded for every method.',
            'Currency matching is text-level per page; no sign, field or table-row correctness claim.',
            'Raw OCR confidence is not the probability that text or facts are correct.',
            'Timings have different scopes/devices across methods; no speed ratio is claimed.'])
    (ROOT/'reports/pdf_extract_kit_comparison.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(comparisons['pdf_extract_kit_layout_ocr'],indent=2))
    print(f'Failures: {len(summary["failures"])}')


if __name__=='__main__':
    main()
