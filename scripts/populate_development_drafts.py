"""Populate source-checked development drafts without asserting human verification."""
import argparse
import csv
import hashlib
import json
import sys
from collections import Counter
from datetime import datetime,timezone
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from scripts.prepare_human_review import write_viewer


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def populate(root,corrections=None):
    directory=root/'data/reference/human_review'
    packet=json.loads((directory/'packet.json').read_text())
    if digest(root/'data/selection/splits.json')!=packet['split_manifest_sha256']:
        raise ValueError('Frozen partition identity changed')
    canonical=root/'data/reference/parsing'
    with (canonical/'references.csv').open() as stream:
        candidates={(r['document_id'],int(r['page'])):r for r in csv.DictReader(stream)}
    log=json.loads((canonical/'review_log.json').read_text())
    prior={(p['document_id'],p['page']):p for p in log['pages']}
    with (directory/'references.csv').open() as stream:
        rows=list(csv.DictReader(stream))
    by_id={r['review_id']:r for r in rows}
    seed_path=directory/'development-drafts.json'
    previous=json.loads(seed_path.read_text()) if seed_path.exists() else dict(records=[])
    previous_text={r['review_id']:r['text'] for r in previous['records']}
    now=datetime.now(timezone.utc).isoformat()
    prepared=[];updates=[];preserved=[]
    corrections=corrections or {}
    valid_ids={p['review_id'] for p in packet['pages'] if p['split']=='development'}
    if set(corrections)-valid_ids:
        raise ValueError('Corrections must refer to development pages only')
    for page in packet['pages']:
        row=by_id[page['review_id']]
        if digest(root/row['reference_path'])!=row['reference_sha256']:
            raise ValueError('A packet transcript was edited outside its recorded workflow')
        if page['split']!='development':
            continue
        identity=page['document_id'],page['page']
        candidate=candidates[identity];evidence=prior[identity]
        if candidate['status'] not in {'provisional_review','needs_adjudication'}:
            raise ValueError('Source candidate is not a provisional development reference')
        if (digest(root/page['source_path'])!=page['source_sha256']
                or evidence['source_sha256']!=page['source_sha256']
                or digest(root/candidate['reference_path'])!=evidence['reference_sha256']):
            raise ValueError('Prior source/reference checks do not match the current files')
        if row['review_type']=='human' or row['status']=='verified':
            preserved.append(page['review_id']);continue
        current=(root/row['reference_path']).read_text()
        if current and (row['review_type']!='provisional' or previous_text.get(page['review_id'])!=current):
            raise ValueError('Existing work would be overwritten: '+page['review_id'])
        text=(root/candidate['reference_path']).read_text()
        status=candidate['status']
        notes='Source-checked development draft; independent human verification pending.'
        override=corrections.get(page['review_id'])
        if override:
            if override['source_sha256']!=page['source_sha256'] or override['reference_sha256']!=evidence['reference_sha256']:
                raise ValueError('Correction source/reference hashes do not match')
            text=override['text'];notes+=' '+override['notes']
        record=dict(review_id=page['review_id'],source_sha256=page['source_sha256'],text=text,
            status=status,review_type='provisional',reviewer='',human_attestation=False,
            source_checked=False,reading_order_checked=False,tables_checked='pending',
            unresolved_text=status=='needs_adjudication',blank_page=False,reviewed_at_utc='',notes=notes)
        prepared.append(record)
        updates.append((row,text,status,notes,candidate))
    # All checks precede any transcript writes. Human or independently edited work is preserved.
    for row,text,status,notes,candidate in updates:
        path=root/row['reference_path'];path.write_text(text,encoding='utf-8')
        unchanged=(row['status']==status and row['review_type']=='provisional'
                   and row['reference_sha256']==digest(path) and row['notes']==notes)
        reviewed_at=row['reviewed_at_utc'] if unchanged else now
        row.update(reference_sha256=digest(path),status=status,review_type='provisional',
            reviewer='Provisional source review',reference_kind='provisional_source_draft',
            reviewed_at_utc=reviewed_at,reading_order_checked=candidate['reading_order_checked'],
            tables_checked=candidate['tables_checked'],notes=notes)
    seed=dict(packet_id=packet['packet_id'],prepared_at_utc=now,
              purpose='Development drafts only; no human attestations or test references',records=prepared)
    seed_path.write_text(json.dumps(seed,indent=2,ensure_ascii=False)+'\n')
    for split in ['all','development','test']:
        output=directory/('references.csv' if split=='all' else split+'/references.csv')
        with output.open('w',newline='') as stream:
            writer=csv.DictWriter(stream,fieldnames=list(rows[0]));writer.writeheader()
            writer.writerows(r for r in rows if split=='all' or r['split']==split)
    write_viewer(directory,packet)
    report=dict(prepared_at_utc=now,scope='Reuse checked development sources and prepare provisional review drafts',
        development_drafts=len(prepared),statuses=dict(Counter(r['status'] for r in prepared)),
        preserved_human_reviews=preserved,human_verified_pages=sum(r['status']=='verified' for r in rows),
        test_drafts_generated=0,correction_pages=sorted(corrections),
        provenance='Existing source/reference hashes checked against the prior review log; no new independent annotation claimed.',
        limitations=['Drafts remain provisional; no human attestation was supplied.',
                     'Ambiguous handwriting remains excluded from scoring.',
                     'Reserved test pages remain unannotated and unscored.'])
    (root/'reports').mkdir(exist_ok=True)
    (root/'reports/development_reference_review.json').write_text(json.dumps(report,indent=2)+'\n')
    return report


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--corrections',type=Path,help='Optional source-hash-bound development draft corrections')
    args=parser.parse_args()
    path=args.corrections or ROOT/'data/reference/human_review/development-corrections.json'
    corrections=json.loads(path.read_text()) if path.exists() else None
    print(json.dumps(populate(ROOT,corrections),indent=2))


if __name__=='__main__':
    main()
