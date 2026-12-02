"""Summarize saved experiments statistically without changing models or predictions."""
import csv
import hashlib
import importlib.metadata
import json
import sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from scripts.evaluate_parsing import normalize
from src.comparison_statistics import compare_grouped


def digest(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    inputs={};references={}
    def note(path):
        path=Path(path);inputs[str(path.relative_to(ROOT))]=digest(path)
        return path
    protocol_path=note(ROOT/'data/selection/evaluation_protocol.json')
    protocol=json.loads(protocol_path.read_text())
    for name,h in protocol['files_sha256'].items():
        if digest(ROOT/name)!=h:raise ValueError('Original test protocol changed')
    assigned={r['document_id']:r for r in json.loads(note(ROOT/'data/selection/splits.json').read_text())['documents']}
    def reference_set(name):
        result=[]
        for r in csv.DictReader(note(ROOT/name).open()):
            if r['status'] not in {'verified','provisional_review'}:continue
            path=note(ROOT/r['reference_path']);references[str(path.relative_to(ROOT))]=digest(path)
            entry=assigned[r['document_id']]
            result.append(dict(document_id=r['document_id'],page=int(r['page']),split=r['split'],dataset=r['dataset'],
                group_id=entry['group_id'],text=path.read_text(),source_sha256=entry['sha256']))
        return result
    development=reference_set('data/reference/parsing/references.csv')
    test=reference_set('data/reference/test_parsing/references.csv')
    def pages(name):
        rows=list(map(json.loads,note(ROOT/name).read_text().splitlines()))
        result={}
        for r in rows:
            key=r['document_id'],r['page']
            if key in result:raise ValueError('Duplicate prediction')
            entry=assigned[r['document_id']]
            if r.get('sha256',entry['sha256'])!=entry['sha256']:raise ValueError('Prediction source hash mismatch')
            result[key]=dict(r,group_id=entry['group_id'])
        return result
    dev_paths=dict(native='reference_pool/native',ocr='reference_pool/ocr',heuristic='reference_pool/auto',
        deskew='preprocessing/deskew/auto',docling='docling/auto',smoldocling='smoldocling/auto',
        pdf_extract_kit_layout_ocr='pdf_extract_kit/auto',learned_out_of_fold='router_cv/auto')
    dev_methods={m:pages(f'data/processed/{p}/pages.jsonl') for m,p in dev_paths.items()}
    image_refs=[r for r in development if dev_methods['heuristic'][r['document_id'],r['page']]['method']=='tesseract']
    variants=dict(baseline=dev_methods['heuristic'],deskew=dev_methods['deskew'])
    for name in ['otsu','adaptive','deskew_otsu','deskew_adaptive']:
        variants[name]=pages(f'data/processed/preprocessing/{name}/auto/pages.jsonl')
    test_paths=dict(native='heldout_test/native',ocr='heldout_test/ocr',heuristic='heldout_test/auto',learned='heldout_router/auto')
    test_methods={m:pages(f'data/processed/{p}/pages.jsonl') for m,p in test_paths.items()}
    scan_plan=json.loads(note(ROOT/'data/selection/scan_degradation.json').read_text())
    selected={(r['document_id'],r['page']) for r in scan_plan['pages']}
    scan_refs=[r for r in development if (r['document_id'],r['page']) in selected]
    scan_methods={}
    for path in sorted((ROOT/'data/processed/scan_degradation/predictions').glob('*.json')):
        row=json.loads(note(path).read_text());method=row['condition']+'/'+row['preprocessing_variant']
        scan_methods.setdefault(method,{})[row['document_id'],row['page']]=row
    if len(development)!=39 or len(test)!=26 or len(scan_refs)!=8 or len(image_refs)!=16:
        raise ValueError('Unexpected scored reference set')
    if len(scan_methods)!=10 or any(len(p)!=8 for p in scan_methods.values()):raise ValueError('Incomplete scan predictions')
    families={
        'development_parser_comparison':compare_grouped(development,dev_methods,normalize),
        'development_image_preprocessing':compare_grouped(image_refs,variants,normalize),
        'reserved_test_parsers':compare_grouped(test,test_methods,normalize),
        'development_controlled_scans':compare_grouped(scan_refs,scan_methods,normalize)}
    for name,result in families.items():
        result['interpretation']='Exploratory development comparison; no held-out claim' if result['split']=='development' else 'Post-hoc statistical summary of the unchanged frozen test experiment'
    for path in [Path(__file__),ROOT/'src/comparison_statistics.py',ROOT/'scripts/evaluate_parsing.py']:
        note(path)
    report=dict(scope='Additional uncertainty estimates for the unchanged Phase 1 experiments',
        frozen_parser_protocol_sha256=digest(protocol_path),families=families,inputs_sha256=inputs,
        reference_text_sha256=references,versions={n:importlib.metadata.version(n) for n in ['numpy','scipy','jiwer']},
        limitations=['These statistics were added after the saved experiment results; no model, threshold, preprocessing or prediction is changed.',
            'Development comparisons are exploratory and include methods examined during development.',
            'Bootstrap intervals condition on the sampled related-record groups, not unseen templates or annotation uncertainty.',
            'Clean/scan twins stay in the same resampling unit; shared template families can still create dependence between groups.',
            'Nominal 95% intervals are not simultaneous intervals; Holm adjusts signed-rank p-values within each reported family/metric only.',
            'Corpus-weighted bootstrap deltas and equally weighted group signed-rank tests estimate different summaries.',
            'Few source groups and zero/tied differences limit inference; p-values do not measure practical improvement.',
            'PDF-Extract-Kit results cover the actual layout/OCR configuration, with its documented table/formula limitations.',
            'Controlled degradation results describe synthetic development defects; timing, energy and table-grid accuracy are outside these tests.'])
    (ROOT/'reports/statistical_comparisons.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps({k:dict(pages=v['reference_pages'],groups=v['source_groups'],methods=len(v['methods']),pairs=len(v['paired_comparisons'])) for k,v in families.items()},indent=2))


if __name__=='__main__':main()
