"""Freeze group-separated parsing partitions using metadata and exposure history only."""
import csv
import hashlib
import json
import sys
from collections import Counter,defaultdict
from datetime import datetime,timezone
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from src.splitting import partition,audit_partition,rank

SEED='group32-phase1-split-v1'


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def exposure_history():
    exposed=dict(sha256=set(),paths=set(),document_ids=set())
    evidence=[]
    for path in sorted((ROOT/'data/processed').rglob('pages.jsonl')):
        for line in path.read_text().splitlines():
            p=json.loads(line)
            for field,key in [('sha256','sha256'),('path','paths'),('document_id','document_ids')]:
                if p.get(field):exposed[key].add(p[field])
        evidence.append(dict(path=str(path.relative_to(ROOT)),sha256=digest(path)))
    for path in sorted((ROOT/'data/processed').glob('**/raw/*.json')):
        p=json.loads(path.read_text())
        if p.get('source_sha256'):exposed['sha256'].add(p['source_sha256'])
    reference=ROOT/'data/reference/parsing/references.csv'
    for r in csv.DictReader(reference.open()):
        exposed['document_ids'].add(r['document_id'])
    evidence.append(dict(path=str(reference.relative_to(ROOT)),sha256=digest(reference)))
    return exposed,evidence


def inventory():
    manifest=json.loads((ROOT/'data/reference/strata/manifest.json').read_text())['documents']
    metadata={'data/raw/strata/'+d['path']:d for d in manifest}
    documents=[]
    for r in csv.DictReader((ROOT/'data/processed/inventory.csv').open()):
        if r['status']!='ok':
            raise ValueError('Inventory contains errors; resolve before freezing')
        if digest(ROOT/r['path'])!=r['sha256']:
            raise ValueError('Inventory source hash mismatch: '+r['path'])
        d=dict(document_id=r['document_id'],dataset=r['dataset'],path=r['path'],sha256=r['sha256'],
            document_type=r['document_type'],format=r['format'],synthetic=r['synthetic'].lower()=='true',
            original_split=r['split'],page_count=int(r['page_count']) if r['page_count'] else None,
            parsing_eligible=r['format'] in {'pdf','jpg','jpeg','png','tif','tiff'})
        if r['dataset']=='strata':
            m=metadata[r['path']]
            d.update(document_id=m['doc_id'],entity_ids=m.get('entity_ids',[]),scanned_of=m.get('scanned_of'))
        elif r['dataset']=='funsd':
            d['document_id']='funsd-'+Path(r['path']).stem
        elif r['dataset']=='massmutual':
            d['document_id']='massmutual-'+Path(r['path']).stem
        documents.append(d)
    return documents


def choose_review_test(assigned):
    candidates=[d for d in assigned if d['split']=='test' and d['parsing_eligible']]
    by_id={d['document_id']:d for d in candidates}
    manifest=json.loads((ROOT/'data/reference/strata/manifest.json').read_text())['documents']
    pairs=defaultdict(list)
    for d in manifest:
        if d['doc_id'] in by_id and d.get('scanned_of') in by_id:
            clean,scan=by_id[d['scanned_of']],by_id[d['doc_id']]
            if clean['page_count']==scan['page_count']==1:
                pairs[d['doc_type']].append((clean,scan))
    for kind in pairs:
        pairs[kind].sort(key=lambda pair:rank(SEED,pair[0]['document_id']))
    chosen=[]
    usage=Counter()
    for kind,count in [('fnol_scanned',2),('settlement_letter_scanned',2),('denial_letter_scanned',1),
                       ('accident_statement_scanned',1),('id_card_scanned',2)]:
        pool=list(pairs[kind])
        for _ in range(count):
            if not pool:
                raise ValueError('Insufficient reserved pairs for '+kind)
            available=min(pool,key=lambda pair:(usage[pair[0]['group_id']],rank(SEED,pair[0]['document_id'])))
            chosen.extend(available);usage[available[0]['group_id']]+=1;pool.remove(available)
    # Include native policy tables, not just clean/scan claim and ID pairs.
    for kind in ['policy_declarations','policy_schedule']:
        pool=[d for d in candidates if d['dataset']=='strata' and d['document_type']==kind and d['page_count']==1]
        for _ in range(2):
            if not pool:raise ValueError('Insufficient reserved native policy pages')
            d=min(pool,key=lambda d:(usage[d['group_id']],rank(SEED,d['document_id'])))
            chosen.append(d);usage[d['group_id']]+=1;pool.remove(d)
    forms=sorted((d for d in candidates if d['dataset']=='funsd'),key=lambda d:rank(SEED,d['document_id']))[:10]
    if len(forms)!=10:
        raise ValueError('Insufficient official FUNSD testing forms')
    return chosen+forms


def main():
    directory=ROOT/'data/selection'
    output=directory/'splits.json'
    if output.exists():
        saved=json.loads(output.read_text())
        for path,sha in saved['input_sha256'].items():
            if digest(ROOT/path)!=sha:
                raise SystemExit('Frozen inputs changed; do not silently regenerate partitions: '+path)
        for d in saved['documents']:
            if digest(ROOT/d['path'])!=d['sha256']:
                raise SystemExit('Frozen source changed: '+d['path'])
        print('Frozen partitions unchanged; no files overwritten.')
        return
    documents=inventory()
    exposed,evidence=exposure_history()
    assigned=partition(documents,exposed,SEED)
    checks=audit_partition(documents,assigned,exposed)
    review=choose_review_test(assigned)
    created=datetime.now(timezone.utc).isoformat()
    inputs={str(p.relative_to(ROOT)):digest(p) for p in [ROOT/'data/processed/inventory.csv',
        ROOT/'data/reference/strata/manifest.json',ROOT/'data/selection/reference_pool.json',
        ROOT/'scripts/freeze_splits.py',ROOT/'src/splitting.py']}
    contents=dict(created_at_utc=created,seed=SEED,strata_test_group_fraction=.2,input_sha256=inputs,
        purpose='Frozen development and reserved test cohorts; no test parsing/scoring performed',
        grouping='Strata policyholder/policy/claim IDs, scanned_of links and exact SHA-256 duplicates; FUNSD official partition; MassMutual publisher case study',
        exposure_at_freeze={k:sorted(v) for k,v in exposed.items()},exposure_evidence=evidence,documents=assigned)
    directory.mkdir(parents=True,exist_ok=True)
    output.write_text(json.dumps(contents,indent=2)+'\n')
    for name,entries,purpose in [
        ('development', [d for d in assigned if d['split']=='development' and d['parsing_eligible']],
         'Development/training candidate corpus; future internal validation must also group by group_id'),
        ('test_reserved',[d for d in assigned if d['split']=='test' and d['parsing_eligible']],
         'Reserved test corpus; annotate independently and freeze the model before final inference'),
        ('test_review',review,'30-page annotation sample within the reserved test cohort; no predictions generated')]:
        (directory/(name+'.json')).write_text(json.dumps(dict(purpose=purpose,split_manifest_sha256=digest(output),documents=entries),indent=2)+'\n')
    counts={s:dict(Counter(d['dataset'] for d in assigned if d['split']==s)) for s in ['development','test','excluded']}
    report=dict(created_at_utc=created,seed=SEED,split_manifest_sha256=digest(output),documents_by_split_and_dataset=counts,
        parsing_documents_by_split=dict(Counter(d['split'] for d in assigned if d['parsing_eligible'])),
        parsing_pages_by_split={s:sum(d['page_count'] for d in assigned if d['parsing_eligible'] and d['split']==s)
                                for s in ['development','test']},
        strata_groups_by_split={s:len({d['group_id'] for d in assigned if d['dataset']=='strata' and d['split']==s})
                               for s in ['development','test']},
        test_review_pages=30,test_review_by_type=dict(Counter(d['document_type'] for d in review)),
        exposure_document_count_at_freeze=len(exposed['document_ids']),checks=checks,
        human_verified_pages=0,test_predictions_generated=0,
        limitations=['Reservation establishes no known prior parser outputs in this repository; it cannot establish external access history.',
            'Strata template families are shared across partitions; this tests new related-record groups, not unseen templates.',
            'Staff/agent IDs and insurer branding may cross partitions; policyholder/policy/claim IDs do not.',
            'The seven global/aggregate Strata documents are excluded, including registers containing held-out records.',
            'DOCX files receive a group partition but are not eligible for the current PDF/image parsers.',
            'MassMutual documents stay in development; there is no separate real insurance publisher holdout here.',
            'FUNSD testing forms are a separate real-form task, not insurance-domain test labels.',
            'The 30-page annotation sample is small and correlated within clean/scanned pairs; report datasets separately.'])
    (ROOT/'reports/split_audit.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(report,indent=2))


if __name__=='__main__':
    main()
