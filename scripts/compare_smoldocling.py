"""Evaluate all SmolDocling pages, including empty/truncated predictions."""
import csv
import hashlib
import json
import subprocess
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from src.value_metrics import currency_retention,currency_values


def main():
    directory=ROOT/'data/processed/smoldocling/auto'
    summary=json.loads((directory/'summary.json').read_text())
    pages=[json.loads(line) for line in (directory/'pages.jsonl').read_text().splitlines()]
    expected_pages=[json.loads(line) for line in (ROOT/'data/processed/reference_pool/auto/pages.jsonl').read_text().splitlines()]
    expected={(p['document_id'],p['page']):p for p in expected_pages}
    predictions={(p['document_id'],p['page']):p for p in pages}
    if len(pages)!=40 or set(predictions)!=set(expected):
        raise SystemExit('SmolDocling must have the same 40 source pages before comparison.')
    for key,p in predictions.items():
        if p['sha256']!=expected[key]['sha256'] or hashlib.sha256((ROOT/p['path']).read_bytes()).hexdigest()!=p['sha256']:
            raise SystemExit(f'Source hash mismatch: {key}')
    subprocess.run([sys.executable,str(ROOT/'scripts/compare_docling.py')],check=True,capture_output=True,text=True)
    subprocess.run([sys.executable,str(ROOT/'scripts/evaluate_parsing.py'),'--output-root',
        str(ROOT/'data/processed/smoldocling'),'--include-provisional'],check=True,capture_output=True,text=True)
    prior=json.loads((ROOT/'reports/docling_comparison.json').read_text())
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
    comparisons['smoldocling']=dict(by_dataset=evaluation['by_dataset'],by_source_type=evaluation['by_source_type'],
        currency_retention_by_dataset={ds:currency_retention(texts) for ds,texts in pairs.items()},
        currency_mismatches=mismatches,table_detections=sum(len(p['tables']) for p in pages),
        scored_pages=evaluation['scored_pages'],
        note='All outputs, including failures represented by empty predictions, are included; table counts do not measure correctness.')
    report=dict(scope='Original SmolDocling preview benchmark on the same 40 development pages',
        references_scored=evaluation['scored_pages'],reference_statuses=prior['reference_statuses'],
        configuration=summary['configuration'],versions=summary['versions'],
        comparisons=comparisons,conversion_failures=summary['failures'],truncated_pages=summary['truncated_pages'],
        truncated_output_diagnostics=[dict(document_id=p['document_id'],page=p['page'],
            nonempty_lines=sum(bool(line.strip()) for line in p['text'].splitlines()),
            most_repeated_lines=[dict(text=line,count=count) for line,count in
                Counter(line.strip() for line in p['text'].splitlines() if line.strip()).most_common(5)])
            for p in pages if p.get('generation',{}).get('truncated')],
        empty_pages=[dict(document_id=p['document_id'],page=p['page']) for p in pages if not p['text'].strip()],
        generated_tokens=sum(p.get('generation',{}).get('tokens',0) for p in pages),
        total_page_processing_seconds=sum(p['elapsed_seconds'] for p in pages),
        inputs_sha256={str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in
            [ROOT/'config/smoldocling.json',ROOT/'data/selection/reference_pool.json',references,
             ROOT/'scripts/parse_smoldocling.py',ROOT/'src/smoldocling_adapter.py',
             ROOT/'src/docling_adapter.py',ROOT/'src/parsing.py',
             ROOT/'src/value_metrics.py',
             ROOT/'requirements-smoldocling-lock.txt',directory/'pages.jsonl',directory/'chunks.jsonl']},
        limitations=['provisional development references; not human-gold or held-out performance.',
                     'Shared templates and paired clean/scan pages are correlated.',
                     'Model-generated text can be unsupported; the benchmark does not certify factual grounding.',
                     'Locations are model-predicted; source-page links do not validate their accuracy.',
                     'Failed and truncated outputs are not dropped from scoring; one ambiguous reference page remains excluded for every method.',
                     'Table text uses the same fixed row-major serialization as Docling; table counts are not accuracy.',
                     'Currency matching is per page and does not validate signs or table-row association.',
                     'Currency normalization ignores LaTeX superscript-only math spans so footnote delimiters do not create dollar amounts.',
                     'MPS generation time and CPU/extractor baseline timing have different scopes; no speed ratio is claimed.'])
    (ROOT/'reports/smoldocling_comparison.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(comparisons['smoldocling'],indent=2))
    print(f'Failures: {len(summary["failures"])}; truncated: {len(summary["truncated_pages"])}')


if __name__=='__main__':
    main()
