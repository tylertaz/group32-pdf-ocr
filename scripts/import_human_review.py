"""Import explicitly human-attested transcripts after validating the complete submission."""
import argparse
import csv
import hashlib
import json
import sys
from datetime import datetime,timezone
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from src.human_review import validate_record


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def apply_submission(root,directory,submission,input_sha256,validate_only=False):
    packet=json.loads((directory/'packet.json').read_text())
    if submission.get('packet_id')!=packet['packet_id']:
        raise ValueError('Submission belongs to a different review packet')
    if packet['split_manifest_sha256']!=digest(root/'data/selection/splits.json'):
        raise ValueError('Frozen split manifest changed')
    expected={p['review_id']:p for p in packet['pages']}
    if not isinstance(submission.get('records'),list):
        raise ValueError('Submission records must be a list')
    seen=set();accepted=[]
    for record in submission.get('records',[]):
        identity=record.get('review_id')
        if identity not in expected or identity in seen:
            raise ValueError('Unknown or duplicate review ID')
        seen.add(identity)
        page=expected[identity]
        if digest(root/page['source_path'])!=page['source_sha256']:
            raise ValueError('Source changed since review packet preparation')
        result=validate_record(record,page)
        if result is not None:
            accepted.append((result,page))
    csv_path=directory/'references.csv'
    with csv_path.open() as stream:
        rows=list(csv.DictReader(stream))
    by_id={r['review_id']:r for r in rows}
    if set(by_id)!=set(expected) or len(rows)!=len(expected):
        raise ValueError('Reference CSV no longer covers the review packet')
    # Complete all checks before changing any transcripts or statuses.
    for row in rows:
        page=expected[row['review_id']]
        for key in ['document_id','page','split','source_path','source_sha256','reference_path']:
            if str(row[key])!=str(page[key]):
                raise ValueError('Reference CSV metadata differs from frozen packet')
        if digest(root/row['reference_path'])!=row['reference_sha256']:
            raise ValueError('Existing transcript changed outside the import workflow: '+row['review_id'])
    summary=dict(validated_records=len(accepted),verified_records=sum(r['status']=='verified' for r,p in accepted),
                 adjudication_records=sum(r['status']=='needs_adjudication' for r,p in accepted),
                 pending_records_ignored=len(seen)-len(accepted),validate_only=validate_only)
    if validate_only or not accepted:
        return summary
    events=[]
    for record,page in accepted:
        row=by_id[page['review_id']]
        target=root/row['reference_path']
        target.write_text(record['text'],encoding='utf-8')
        row.update(status=record['status'],reviewer=record['reviewer'],review_type='human',
            reviewed_at_utc=record['reviewed_at_utc'],reference_sha256=digest(target),
            reading_order_checked='yes' if record['reading_order_checked'] else 'no',
            tables_checked=record['tables_checked'],reference_kind='human_source_transcript',notes=record.get('notes',''))
        events.append(dict(review_id=page['review_id'],document_id=page['document_id'],page=page['page'],
            split=page['split'],status=row['status'],reviewer=row['reviewer'],review_type='human',
            reviewed_at_utc=row['reviewed_at_utc'],source_sha256=page['source_sha256'],
            reference_sha256=row['reference_sha256'],submission_sha256=input_sha256))
    for split in ['all','development','test']:
        output=directory/('references.csv' if split=='all' else split+'/references.csv')
        with output.open('w',newline='') as stream:
            writer=csv.DictWriter(stream,fieldnames=list(rows[0]));writer.writeheader()
            writer.writerows(r for r in rows if split=='all' or r['split']==split)
    log_path=directory/'review_log.json'
    log=json.loads(log_path.read_text()) if log_path.exists() else dict(events=[])
    log['events'].extend(events)
    log['last_imported_at_utc']=datetime.now(timezone.utc).isoformat()
    log_path.write_text(json.dumps(log,indent=2)+'\n')
    return summary


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input',required=True,type=Path)
    parser.add_argument('--validate-only',action='store_true')
    args=parser.parse_args()
    result=apply_submission(ROOT,ROOT/'data/reference/human_review',json.loads(args.input.read_text()),
                            digest(args.input),args.validate_only)
    print(json.dumps(result,indent=2))


if __name__=='__main__':
    main()
