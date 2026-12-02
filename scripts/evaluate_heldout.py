"""Evaluate frozen parsers on source-checked test references without test tuning."""
import csv
import hashlib
import json
import subprocess
import sys
from collections import defaultdict
from datetime import datetime,timezone
from pathlib import Path

import numpy as np
from jiwer import cer,wer,process_characters
from scipy.stats import wilcoxon

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from scripts.evaluate_parsing import normalize
from src.parsing import chunks
from src.routing import PageRouter
from src.layout_metrics import reading_order,numeric_table_cells
from src.value_metrics import currency_retention


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def pages_at(path):
    pages=[json.loads(s) for s in path.read_text().splitlines()]
    result={(p['document_id'],p['page']):p for p in pages}
    if len(result)!=len(pages):raise ValueError('Duplicate prediction identity')
    return result


def grouped_uncertainty(records,predictions):
    grouped=defaultdict(lambda:dict(characters=0,errors=0))
    page_errors=[]
    for r in records:
        text=normalize((ROOT/r['reference_path']).read_text())
        predicted=normalize(predictions[r['document_id'],int(r['page'])]['text'])
        result=process_characters(text,predicted)
        group=grouped[r['group_id']]
        group['characters']+=len(text)
        group['errors']+=result.substitutions+result.deletions+result.insertions
        page_errors.append(cer(text,predicted))
    values=np.asarray([[grouped[k]['characters'],grouped[k]['errors']] for k in sorted(grouped)],dtype=float)
    rng=np.random.default_rng(32)
    indices=rng.integers(0,len(values),size=(5000,len(values)))
    sums=values[indices].sum(axis=1)
    bounds=np.quantile(sums[:,1]/sums[:,0],[.025,.975]).tolist()
    return dict(group_count=len(values),cluster_bootstrap_samples=5000,corpus_cer_95_percent_interval=bounds,
                group_cer={k:v['errors']/v['characters'] for k,v in grouped.items()}),page_errors


def main():
    protocol_path=ROOT/'data/selection/evaluation_protocol.json'
    protocol=json.loads(protocol_path.read_text())
    for path,sha in protocol['files_sha256'].items():
        if digest(ROOT/path)!=sha:raise ValueError('Frozen model/parser protocol changed: '+path)
    reference_root=ROOT/'data/reference/test_parsing'
    frozen=json.loads((reference_root/'freeze.json').read_text())
    if frozen['evaluation_protocol_sha256']!=digest(protocol_path):raise ValueError('Reference protocol mismatch')
    for name,key in [('references.csv','reference_csv_sha256'),('layout_references.json','layout_references_sha256')]:
        if digest(reference_root/name)!=frozen[key]:raise ValueError('Frozen test annotations changed')
    for path,sha in frozen['reference_text_sha256'].items():
        if digest(ROOT/path)!=sha:raise ValueError('Frozen test transcript changed')
    selection=json.loads((ROOT/protocol['selection']).read_text())['documents']
    expected={(d['document_id'],1):d for d in selection}
    native_path=ROOT/'data/processed/heldout_test/native/pages.jsonl'
    ocr_path=ROOT/'data/processed/heldout_test/ocr/pages.jsonl'
    native,ocr=pages_at(native_path),pages_at(ocr_path)
    if set(native)!=set(expected) or set(ocr)!=set(expected):raise ValueError('All 30 test predictions must be retained')
    router=PageRouter.load(ROOT/'config/page_router.json')
    outputs={'native':native,'ocr':ocr,'heuristic':{},'logistic_regression':{}}
    for key,d in expected.items():
        for p in [native[key],ocr[key]]:
            if p['split']!='test' or p['sha256']!=d['sha256'] or digest(ROOT/d['path'])!=d['sha256']:
                raise ValueError('Test source/partition mismatch')
        decision=router.decide(native[key])
        image_input=native[key]['method']=='native_unavailable'
        heuristic_ocr=image_input or len(native[key]['text'].strip())<20
        outputs['heuristic'][key]=dict(ocr[key] if heuristic_ocr else native[key],route='heuristic')
        outputs['logistic_regression'][key]=dict(ocr[key] if decision['use_ocr'] else native[key],
                                                route='logistic_regression',routing=decision)
    destinations={'native':(ROOT/'data/processed/heldout_test','native'),
                  'ocr':(ROOT/'data/processed/heldout_test','ocr'),
                  'heuristic':(ROOT/'data/processed/heldout_test','auto'),
                  'logistic_regression':(ROOT/'data/processed/heldout_router','auto')}
    for label in ['heuristic','logistic_regression']:
        base,mode=destinations[label];directory=base/mode;directory.mkdir(parents=True,exist_ok=True)
        pages=list(outputs[label].values())
        (directory/'pages.jsonl').write_text(''.join(json.dumps(p,ensure_ascii=False)+'\n' for p in pages))
        (directory/'chunks.jsonl').write_text(''.join(json.dumps(c,ensure_ascii=False)+'\n' for p in pages for c in chunks(p)))
        (directory/'summary.json').write_text(json.dumps(dict(pages=len(pages),failures=[],
            note='Frozen routing of cached native/OCR candidates; no reference text read by the routing decision.',
            protocol_sha256=digest(protocol_path)),indent=2)+'\n')
    with (reference_root/'references.csv').open() as stream:references=list(csv.DictReader(stream))
    references=[r for r in references if r['status']=='provisional_review']
    if len(references)!=frozen['scored_pages']:raise ValueError('Scored page set changed')
    layout=json.loads((reference_root/'layout_references.json').read_text())
    comparisons={}
    for label,predictions in outputs.items():
        base,mode=destinations[label]
        subprocess.run([sys.executable,str(ROOT/'scripts/evaluate_parsing.py'),'--output-root',str(base),
            '--mode',mode,'--references',str(reference_root/'references.csv'),'--split','test'],check=True,capture_output=True,text=True)
        scores=json.loads((base/mode/'evaluation.json').read_text())
        pairs=defaultdict(list);orders=[];numeric=[];correct=0;details=[];pdf_correct=0;pdf_count=0;all_pairs=[]
        for ref in references:
            key=ref['document_id'],int(ref['page']);p=predictions[key]
            gold=(ROOT/ref['reference_path']).read_text();pairs[ref['dataset']].append((gold,p['text']))
            all_pairs.append((normalize(gold),normalize(p['text'])))
            n=cer(normalize(gold),normalize(native[key]['text']));o=cer(normalize(gold),normalize(ocr[key]['text']))
            chosen=cer(normalize(gold),normalize(p['text']));is_correct=chosen<=min(n,o)+1e-12
            correct+=is_correct
            if native[key]['method']!='native_unavailable':pdf_count+=1;pdf_correct+=is_correct
            details.append(dict(document_id=key[0],page=key[1],native_cer=n,ocr_cer=o,selected_cer=chosen,
                                method=p['method'],routing_correct=is_correct))
            anchors=layout['reading_order_anchors'].get(ref['review_id'])
            if anchors:orders.append(reading_order(p['text'],anchors))
            if ref['review_id'] in layout['policy_tables']:
                numeric.append(numeric_table_cells(p['tables'],layout['policy_tables'][ref['review_id']]))
        uncertainty,_=grouped_uncertainty(references,predictions)
        comparisons[label]=dict(by_dataset=scores['by_dataset'],by_source_type=scores['by_source_type'],
            corpus_cer=cer([a for a,b in all_pairs],[b for a,b in all_pairs]),
            corpus_wer=wer([a for a,b in all_pairs],[b for a,b in all_pairs]),
            scored_pages=scores['scored_pages'],routing_accuracy=correct/len(references),
            pdf_routing_accuracy=pdf_correct/pdf_count,scored_pdf_pages=pdf_count,
            ocr_pages_scored=sum(predictions[r['document_id'],int(r['page'])]['method']=='tesseract' for r in references),
            ocr_pages_all_inputs=sum(p['method']=='tesseract' for p in predictions.values()),
            currency_retention_by_dataset={ds:currency_retention(values) for ds,values in pairs.items()},
            reading_order=dict(annotated_pages=len(orders),expected_anchors=sum(x['expected_anchors'] for x in orders),
                matched_anchors=sum(x['matched_anchors'] for x in orders),compared_pairs=sum(x['compared_pairs'] for x in orders),
                inverted_pairs=sum(x['inverted_pairs'] for x in orders),
                pages_with_order_inversions=sum(x['inverted_pairs']>0 for x in orders),
                indeterminate_pages=sum(x['order_indeterminate'] for x in orders)),
            policy_numeric_table_cells=dict(annotated_pages=len(numeric),
                expected_cells=sum(x['expected_numeric_cells'] for x in numeric),
                correct_cells=sum(x['correct_numeric_cells'] for x in numeric)),
            uncertainty=uncertainty,per_page=details)
    a=comparisons['heuristic']['uncertainty']['group_cer'];b=comparisons['logistic_regression']['uncertainty']['group_cer']
    differences=np.asarray([b[k]-a[k] for k in sorted(a)])
    nonzero=int(np.count_nonzero(np.abs(differences)>1e-12))
    paired=dict(unit='related-record group',groups=len(differences),nonzero_differences=nonzero,
        two_sided_wilcoxon_p=float(wilcoxon(differences,zero_method='wilcox',alternative='two-sided').pvalue) if nonzero else 1.)
    report=dict(evaluated_at_utc=datetime.now(timezone.utc).isoformat(),
        scope='One frozen reserved-test evaluation; source-checked references, no test tuning',
        protocol_sha256=digest(protocol_path),reference_freeze_sha256=digest(reference_root/'freeze.json'),
        source_pages_requested=30,scored_pages=len(references),excluded_pages=frozen['excluded_pages'],
        remaining_unprocessed_reserve_pages=232-30,reference_status='source_checked_provisional',
        comparisons=comparisons,router_vs_heuristic_grouped_test=paired,
        inputs_sha256={str(path.relative_to(ROOT)):digest(path) for path in [native_path,ocr_path,
            reference_root/'references.csv',reference_root/'layout_references.json',ROOT/'scripts/evaluate_heldout.py',
            ROOT/'src/layout_metrics.py']},
        limitations=frozen['limitations']+[
            'Test grouping separates policyholders/claims and exact duplicates, but Strata template families remain shared.',
            'The six scored real forms are not an independent real-insurance publisher holdout.',
            'Source references were assisted by native PDF text or supplied FUNSD annotations; annotation errors and reference-construction bias remain possible.',
            'Reading-order anchors measure only ordering among matched phrases; coverage and missing/indeterminate anchors must be considered together.',
            'Numeric table-cell checks validate selected policy row/column/currency associations, not full table structure accuracy or detection precision.',
            'Cluster-bootstrap intervals condition on the selected source groups and do not include annotation uncertainty or shared-template dependence.',
            'The oracle lower-error route is used only to score decisions, never to select test extractors.',
            'No parser or model settings were changed after test annotations were sealed.'])
    (ROOT/'reports/heldout_evaluation.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps({label:dict(by_dataset=data['by_dataset'],pdf_routing_accuracy=data['pdf_routing_accuracy'],
        ocr_pages=data['ocr_pages_scored'],currency=data['currency_retention_by_dataset'],
        numeric_cells=data['policy_numeric_table_cells'],order=data['reading_order']) for label,data in comparisons.items()},indent=2))


if __name__=='__main__':
    main()
