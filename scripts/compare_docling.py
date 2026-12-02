"""Compare the completed Docling run with the same development references."""
import csv
import hashlib
import json
import subprocess
import sys
from collections import defaultdict
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from src.value_metrics import currency_retention,currency_values


def main():
    selection=ROOT/'data/selection/reference_pool.json'
    entries=json.loads(selection.read_text())['documents']
    references=ROOT/'data/reference/parsing/references.csv'
    refs=[r for r in csv.DictReader(references.open()) if r['status'] in {'verified','provisional_review'}]
    expected_keys={(r['document_id'],int(r['page'])) for r in refs}
    summary=json.loads((ROOT/'data/processed/docling/auto/summary.json').read_text())
    if summary['failures'] or summary['pages']!=40:
        raise SystemExit('Docling run incomplete; inspect its summary before comparing')
    subprocess.run([sys.executable,str(ROOT/'scripts/evaluate_parsing.py'),'--output-root',
                    str(ROOT/'data/processed/docling'),'--include-provisional'],check=True,capture_output=True,text=True)
    comparisons={}
    for label,directory in [('native',ROOT/'data/processed/reference_pool/native'),
                            ('ocr',ROOT/'data/processed/reference_pool/ocr'),
                            ('heuristic',ROOT/'data/processed/reference_pool/auto'),
                            ('heuristic_deskew',ROOT/'data/processed/preprocessing/deskew/auto'),
                            ('docling',ROOT/'data/processed/docling/auto')]:
        pages=[json.loads(s) for s in (directory/'pages.jsonl').read_text().splitlines()]
        page_map={(p['document_id'],p['page']):p for p in pages}
        if len(page_map)!=40 or not expected_keys.issubset(page_map):
            raise SystemExit(f'Unmatched comparison page set: {label}')
        evaluation=json.loads((directory/'evaluation_provisional.json').read_text())
        if {(r['document_id'],r['page']) for r in evaluation['pages']}!=expected_keys:
            raise SystemExit(f'Unmatched scored page set: {label}')
        pairs=defaultdict(list)
        currency_mismatches=[]
        for ref in refs:
            page=page_map[ref['document_id'],int(ref['page'])]
            reference_text=(ROOT/ref['reference_path']).read_text()
            pairs[ref['dataset']].append((reference_text,page['text']))
            expected,actual=currency_values(reference_text),currency_values(page['text'])
            if expected!=actual:
                currency_mismatches.append(dict(document_id=ref['document_id'],page=int(ref['page']),
                    missing=[dict(currency=k[0],value=k[1],count=v) for k,v in (expected-actual).items()],
                    extra=[dict(currency=k[0],value=k[1],count=v) for k,v in (actual-expected).items()]))
        comparisons[label]=dict(by_dataset=evaluation['by_dataset'],by_source_type=evaluation['by_source_type'],
            currency_retention_by_dataset={dataset:currency_retention(texts) for dataset,texts in pairs.items()},
            currency_mismatches=currency_mismatches,
            table_detections=sum(len(p['tables']) for p in pages),scored_pages=evaluation['scored_pages'],
            note='Table counts are detections, not precision/recall or evidence of correct table structure.')
    revisions=summary['model_revisions']
    configuration=dict(summary['options'])
    # Omit unused chart-engine presets from the shareable configuration.
    if not configuration.get('do_chart_extraction'):
        configuration.pop('chart_extraction_options',None)
    report=dict(scope='Docling standard pipeline vs Phase 1 baselines on the same 40 development pages',
                references_scored=len(refs),reference_statuses=dict(provisional_review=sum(r['status']=='provisional_review' for r in refs),
                    human_verified=sum(r['status']=='verified' for r in refs)),
                inputs_sha256={str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest()
                               for p in [selection,references,ROOT/'src/docling_adapter.py',ROOT/'scripts/parse_docling.py']},
                comparisons=comparisons,docling_versions=summary['versions'],model_revisions=revisions,
                docling_configuration=configuration,
                docling_full_configuration_sha256=hashlib.sha256(json.dumps(summary['options'],sort_keys=True).encode()).hexdigest(),
                conversion_warnings=summary.get('conversion_warnings',{}),
                observed_numeric_errors=comparisons['docling']['currency_mismatches'],
                limitations=['provisional development references; not independently human-verified or held-out results.',
                             'Shared templates and clean/scan twins are correlated.',
                             'Docling uses the same Tesseract engine but different regions, resampling, orientation checks and layout/table models.',
                             'Fixed serialization keeps Docling body order and detected headers/footers; table cells are row-major, without Markdown.',
                             'Currency retention counts matching €/$ numeric values per page, normalizing commas/decimals; it does not verify signs, row/column association or full table correctness.',
                             'Detection counts do not establish table quality; manually annotated table structures are still needed.',
                             'Baseline extractor timing and whole-document Docling time have different scopes; no speed ratio is claimed.'])
    (ROOT/'reports/docling_comparison.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps({name:data['by_dataset'] for name,data in comparisons.items()},indent=2))


if __name__=='__main__':
    main()
