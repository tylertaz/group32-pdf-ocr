"""Render a blind human-review packet without running any parser on reserved test pages."""
import csv
import hashlib
import json
import os
from pathlib import Path

import pypdfium2 as pdfium
from PIL import Image

ROOT=Path(__file__).resolve().parents[1]
FIELDS=['review_id','document_id','page','dataset','split','group_id','source_path','source_sha256',
        'reference_path','reference_sha256','prediction_draft','status','reference_kind','reviewer',
        'review_type','reviewed_at_utc','reading_order_checked','tables_checked','notes']


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_viewer(directory,packet):
    payload=dict(packet)
    seed_path=directory/'development-drafts.json'
    if seed_path.exists():
        seed=json.loads(seed_path.read_text())
        if seed['packet_id']!=packet['packet_id']:
            raise ValueError('Development drafts belong to another packet')
        by_id={p['review_id']:p for p in packet['pages']}
        seen=set()
        for record in seed['records']:
            page=by_id.get(record['review_id'])
            if (not page or page['split']!='development' or record['review_id'] in seen
                    or record['source_sha256']!=page['source_sha256']):
                raise ValueError('Draft must match a unique development source page')
            if (record.get('review_type')!='provisional' or record.get('human_attestation') is not False
                    or record['status'] not in {'provisional_review','needs_adjudication'}):
                raise ValueError('Draft seeding cannot assert human verification')
            seen.add(record['review_id'])
        payload['initial_records']=seed['records']
    template=(ROOT/'scripts/templates/human_review.html').read_text()
    embedded=json.dumps(payload,ensure_ascii=False).replace('<','\\u003c')
    (directory/'index.html').write_text(template.replace('__PACKET_JSON__',embedded),encoding='utf-8')


def render(path,number,target):
    if path.suffix.lower()=='.pdf':
        document=pdfium.PdfDocument(path)
        try:
            page=document[number-1]
            width,height=page.get_size()
            bitmap=page.render(scale=200/72)
            image=bitmap.to_pil().convert('RGB')
            bitmap.close();page.close()
            units='pt'
        finally:
            document.close()
    else:
        with Image.open(path) as source:
            if source.getexif().get(274,1)!=1:
                raise ValueError('EXIF rotation needs explicit source mapping')
            source.seek(number-1)
            image=source.convert('RGB')
            width,height=image.size;units='px'
    preview_width,preview_height=image.size
    image.save(target,format='PNG');image.close()
    return dict(width=width,height=height,coordinate_units=units,coordinate_origin='top-left',
                preview_width=preview_width,preview_height=preview_height)


def main():
    directory=ROOT/'data/reference/human_review'
    packet_path=directory/'packet.json'
    split_path=ROOT/'data/selection/splits.json'
    if packet_path.exists():
        packet=json.loads(packet_path.read_text())
        if packet['split_manifest_sha256']!=digest(split_path):
            raise SystemExit('Split manifest changed; do not overwrite an existing review packet')
        for p in packet['pages']:
            if digest(ROOT/p['source_path'])!=p['source_sha256']:
                raise SystemExit('Review source changed: '+p['source_path'])
        write_viewer(directory,packet)
        print('Existing review packet preserved: '+str(directory/'index.html'))
        return
    assigned={d['document_id']:d for d in json.loads(split_path.read_text())['documents']}
    legacy=list(csv.DictReader((ROOT/'data/reference/parsing/references.csv').open()))
    test=json.loads((ROOT/'data/selection/test_review.json').read_text())['documents']
    previews=directory/'previews';previews.mkdir(parents=True,exist_ok=True)
    records=[]
    for split in ['development','test']:
        folder=directory/split;folder.mkdir(exist_ok=True)
        source_rows=legacy if split=='development' else [dict(document_id=d['document_id'],page=1) for d in test]
        for index,r in enumerate(source_rows,1):
            d=assigned[r['document_id']]
            if d['split']!=split:
                raise ValueError('Review page is assigned to a different partition')
            review_id=('dev' if split=='development' else 'test')+f'-{index:03d}'
            reference=folder/(review_id+'.txt')
            if reference.exists():
                raise ValueError('Existing transcript must not be overwritten')
            reference.write_text('',encoding='utf-8')
            candidate=''
            candidate_path=''
            if split=='development':
                candidate=(ROOT/r['reference_path']).read_text()
                candidate_file=folder/(review_id+'.candidate.txt')
                candidate_file.write_text(candidate,encoding='utf-8')
                candidate_path=str(candidate_file.relative_to(ROOT))
            preview=previews/(review_id+'.png')
            dimensions=render(ROOT/d['path'],int(r['page']),preview)
            structure=folder/(review_id+'.structure.json')
            structure.write_text(json.dumps(dict(annotation_status='unannotated',
                coordinate_units=dimensions['coordinate_units'],coordinate_origin='top-left',
                reading_order=[],tables=[],note='Optional block order and table row/column annotations; empty lists are not verified absence.'),indent=2)+'\n')
            records.append(dict(review_id=review_id,document_id=d['document_id'],page=int(r['page']),
                dataset=d['dataset'],split=split,group_id=d['group_id'],source_path=d['path'],source_sha256=d['sha256'],
                source_href=os.path.relpath(ROOT/d['path'],directory),preview='previews/'+preview.name,
                preview_sha256=digest(preview),reference_path=str(reference.relative_to(ROOT)),
                prediction_draft=candidate_path,candidate_text=candidate,dimensions=dimensions,
                prior_status=r.get('status','unreviewed'),
                notes=('Previously excluded for ambiguous handwriting; needs independent adjudication.'
                       if r.get('status')=='needs_adjudication' else '')))
    packet_id=hashlib.sha256(json.dumps(dict(split_sha=digest(split_path),pages=records),sort_keys=True).encode()).hexdigest()
    packet=dict(packet_id=packet_id,split_manifest_sha256=digest(split_path),pages=records,
        human_verified_pages=0,purpose='Human source review; no test predictions or automatic verification')
    packet_path.write_text(json.dumps(packet,indent=2,ensure_ascii=False)+'\n')
    csv_rows=[]
    for p in records:
        csv_rows.append(dict(**{k:p[k] for k in ['review_id','document_id','page','dataset','split','group_id','source_path',
            'source_sha256','reference_path','prediction_draft']},reference_sha256=digest(ROOT/p['reference_path']),
            status='needs_adjudication' if p['prior_status']=='needs_adjudication' else 'needs_human_review',
            reference_kind='human_original_source_required',reviewer='',review_type='',reviewed_at_utc='',
            reading_order_checked='',tables_checked='',notes=p['notes']))
    for split in ['development','test','all']:
        target=directory/('references.csv' if split=='all' else split+'/references.csv')
        with target.open('w',newline='') as stream:
            writer=csv.DictWriter(stream,fieldnames=FIELDS);writer.writeheader()
            writer.writerows(r for r in csv_rows if split=='all' or r['split']==split)
    write_viewer(directory,packet)
    submission=dict(packet_id=packet_id,records=[dict(review_id=p['review_id'],source_sha256=p['source_sha256'],
        text='',status='needs_human_review',reviewer='',review_type='unconfirmed',human_attestation=False,
        source_checked=False,reading_order_checked=False,tables_checked='pending',unresolved_text=True,
        blank_page=False,reviewed_at_utc='',notes=p['notes']) for p in records])
    (directory/'submission-template.json').write_text(json.dumps(submission,indent=2,ensure_ascii=False)+'\n')
    (directory/'START_HERE.txt').write_text('''Open index.html in a browser. Everything stays local.

1. Start with DEVELOPMENT pages. Check the original page; type its full text in reading order.
2. Include printed headings, footers, table cells, currency symbols, punctuation and visible handwriting.
   Read columns in order and tables row by row. Do not fill an unclear scan from its clean twin.
3. The optional development draft is hidden initially. It is a candidate, never a verified reference.
   Test pages have no model draft. They must be transcribed independently before final parser evaluation.
4. Enter your name and check the source, reading order and table-text decisions. Explicitly attest that
   you are the human reviewer. Mark unclear text as needing adjudication; do not guess or verify it.
5. Download progress frequently. The browser also tries local storage; the downloaded JSON is your backup.
6. Import the downloaded JSON with:
   .venv/bin/python scripts/import_human_review.py --input /path/to/group32-review-submission.json
   Run this from the repository root. --validate-only checks the submission without updating references.

All 70 references start unverified and blank. Human review requires a person to inspect the original source.
The 40 development pages were used in parser comparisons. The 30 test pages are an annotation sample
inside a 232-page reserved test corpus. Do not tune parsers using test transcripts or run test inference
until model/preprocessing/router decisions are frozen. Related-record/template correlations remain.

*.structure.json files are optional templates for block order and table cells in source coordinates.
Their empty lists mean UNANNOTATED. Checking table TEXT in the viewer does not create table-structure gold.
Existing provisional references and preliminary benchmark reports are preserved separately.
''')
    print(f'Prepared {len(records)} source-only previews and blank references: {directory/"index.html"}')


if __name__=='__main__':
    main()
