"""Build the complete sample handoff with separate ingestion and evaluation files."""
import csv
import hashlib
import json
import sys
import zipfile
from collections import Counter
from datetime import datetime
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]


def digest(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    handoff=ROOT/'data/processed/handoff'
    references=ROOT/'data/reference/benchmarks'
    frozen=json.loads((references/'freeze.json').read_text())
    for path,sha in frozen['artifacts_sha256'].items():
        if digest(references/path)!=sha:raise ValueError('Reference artifact changed: '+path)
    for section in ['inputs_sha256','source_documents_sha256','reference_text_sha256']:
        for path,sha in frozen[section].items():
            if digest(ROOT/path)!=sha:raise ValueError('Reference input changed: '+path)
    manifest=json.loads((handoff/'manifest.json').read_text())
    reference_report=json.loads((ROOT/'reports/reference_benchmarks.json').read_text())
    for path,sha in manifest['artifacts'].items():
        if digest(ROOT/path)!=sha:raise ValueError('Ingestion artifact changed')
    for path,sha in manifest['inputs_sha256'].items():
        if digest(ROOT/path)!=sha:raise ValueError('Handoff input changed: '+path)
    members={}
    def add(member,path):
        if member.startswith('/') or '..' in Path(member).parts or member in members:
            raise ValueError('Unsafe or duplicate archive member')
        members[member]=Path(path).read_bytes()
    for name in ['pages.jsonl','chunks.jsonl','manifest.json']:add('ingestion/'+name,handoff/name)
    for name in [*frozen['artifacts_sha256'],'freeze.json']:add('evaluation/'+name,references/name)
    history=references/'versions/v1'
    if history.exists():
        for path in sorted(history.glob('*')):
            if path.is_file():add('evaluation/history/v1/'+path.name,path)
    for split in ['development','test']:
        questions=[dict(question_id=q['question_id'],question=q['question'],split=q['split'])
            for q in map(json.loads,(references/f'qa_{split}.jsonl').read_text().splitlines())]
        members[f'evaluation/questions_for_inference/{split}.jsonl']=''.join(json.dumps(q,ensure_ascii=False)+'\n' for q in questions).encode()
    for name in ['reference_schema.json','reference_policy.json','page_router.json']:add('config/'+name,ROOT/'config'/name)
    for name in ['annotation_guide.md','phase1_report.md','proposal_updates.md']:add('docs/'+name,ROOT/'docs'/name)
    for name in ['handoff_tags.json','evaluation_protocol.json','scan_degradation.json']:
        add('selection/'+name,ROOT/'data/selection'/name)
    for name in manifest['evaluation_reports']+['reports/phase1_handoff.json']:
        add(name,ROOT/name)
    pages=list(map(json.loads,(handoff/'pages.jsonl').read_text().splitlines()))
    inventory={r['path']:r for r in csv.DictReader((ROOT/'data/processed/inventory.csv').open())}
    sources=[]
    for path in sorted({p['path'] for p in pages}):
        expected=next(p['sha256'] for p in pages if p['path']==path)
        if digest(ROOT/path)!=expected:raise ValueError('Source document changed: '+path)
        add(path,ROOT/path)
        entry=inventory[path]
        sources.append(dict(path=path,source_url=entry['source_url'],sha256=expected,
            dataset=entry['dataset'],selected_pages=[p['page'] for p in pages if p['path']==path]))
    members['sources.json']=(json.dumps(dict(scope='Only the 65 selected original source documents',documents=sources,
        attribution=dict(strata='Nikolai Sachok, Strata insurance corpus, https://huggingface.co/datasets/NikolaiSachok/strata-insurance-corpus ; CC BY 4.0, https://creativecommons.org/licenses/by/4.0/',
            funsd='FUNSD dataset, https://guillaumejaume.github.io/FUNSD/ ; source archive URLs are retained per file.',
            massmutual='MassMutual public insurance proposal; original source URL retained per file.')),indent=2)+'\n').encode()
    start='''Group 32 - Phase 1 sample handoff

Start with ingestion/pages.jsonl and ingestion/chunks.jsonl for extraction.
The ingestion manifest describes source identity, coordinates, offsets and splits.
Source paths in those records resolve relative to this ZIP's root. The 65
selected original source files are included under data/raw/ for source review.
This is a 70-page sample, not the whole downloaded corpus.

KEEP EVALUATION REFERENCES SEPARATE FROM INGESTION.
evaluation/extraction_development.jsonl and extraction_test.jsonl contain
corrected source text, role-specific entities, field-oriented relationships and
source evidence. They cover 65 checked pages; five unresolved pages are excluded.
Use docs/annotation_guide.md and config/reference_schema.json to interpret them.
The 65 reference chunks contain 691 entity mentions and 626 relationships.
They cover the declared field inventory, not every possible free-text concept.
Exact visibility flags preserve differences between source and parser output.

evaluation/qa_development.jsonl and qa_test.jsonl are ANSWER KEYS: 68 questions
with reference answers, source passages, split labels and negative-case reasons.
For inference, use evaluation/questions_for_inference/*.jsonl. Those copies
contain only the question ID, question text and split, without answer labels.
Never index reference text or answer keys in retrieval or load them into a graph.
Test references must not be used for tuning; use development references only.
There are 28 development and 40 held-out questions. Across both partitions,
the set has 42 single-page, 14 multi-document and 12 unanswerable questions.
Version 2 appends 18 held-out questions; the original 50 questions and 65
extraction reference chunks remain unchanged. Prior records are in evaluation/history/v1/.
Unanswerable cases apply to their stated source context, not every raw document.
These source-checked annotations do not claim independent human review or kappa.

Keep source group_id and split labels across all later processing. Synthetic
Strata data, real MassMutual proposal terms and non-insurance FUNSD controls have
different roles. Illustrations and question prompts are not customer facts.

docs/phase1_report.md contains the Phase 1 methods/results section.
docs/proposal_updates.md supplies replacement wording for the Phase 1 proposal sections.
reports/ contains parsing, routing, reference and scan robustness results.
selection/ contains the experiment protocol and sample layout/type/length tags.
The 80-run scan-degradation experiment uses development pages only and changes
no frozen reserved-test parser settings. The router matches the heuristic on the
reserved-test sample; no improvement is claimed there.
reports/statistical_comparisons.json adds grouped CER/WER confidence intervals,
paired delta intervals and Holm-adjusted signed-rank tests for all saved families.

For new parsing runs, use scripts/parse_project.py from the GitHub branch below.
It explicitly loads the frozen learned router and writes to data/processed/project/.
The legacy baseline command remains available for reproducing earlier experiments.
Real-OCR regression checks cover native, image-only and mixed PDFs. The default
legacy text-length heuristic can miss a scanned body when a digital header exists.

Code and setup instructions are on branch aarav/data-inventory:
https://github.com/tylertaz/group32-pdf-ocr/tree/aarav/data-inventory
Later phases still implement and evaluate extraction, graphs, retrieval and the
web application. This bundle supplies their parsing inputs and reference sets.

package_manifest.json lists SHA-256 hashes for every other ZIP member.
'''
    members['START_HERE.txt']=start.encode()
    package=dict(scope='Completed Phase 1 selected-sample inputs and reference preparation',
        parsing_pages=70,source_documents=65,ingestion_chunks=70,annotated_reference_chunks=65,
        entity_mentions=691,relationships=626,questions=reference_report['questions'],
        questions_by_split=reference_report['questions_by_split'],reference_version=reference_report['reference_version'],ocr_robustness_runs=80,
        reference_status='source_checked',independent_human_review=False,
        files_sha256={name:hashlib.sha256(content).hexdigest() for name,content in sorted(members.items())})
    members['package_manifest.json']=(json.dumps(package,indent=2)+'\n').encode()
    archive=handoff/'group32-phase1-handoff.zip'
    date=datetime.fromisoformat(frozen['frozen_at_utc']).timetuple()[:6]
    with zipfile.ZipFile(archive,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for name,content in sorted(members.items()):
            info=zipfile.ZipInfo(name,date_time=date);info.compress_type=zipfile.ZIP_DEFLATED
            z.writestr(info,content,compress_type=zipfile.ZIP_DEFLATED,compresslevel=6)
    with zipfile.ZipFile(archive) as z:
        if z.testzip() is not None:raise ValueError('ZIP integrity failure')
        for name,sha in package['files_sha256'].items():
            if hashlib.sha256(z.read(name)).hexdigest()!=sha:raise ValueError('ZIP member hash mismatch')
    report=dict(scope=package['scope'],archive=str(archive.relative_to(ROOT)),archive_bytes=archive.stat().st_size,
        archive_sha256=digest(archive),archive_members=len(members),contents={k:v for k,v in package.items() if k!='files_sha256'},
        inputs_sha256={str(p.relative_to(ROOT)):digest(p) for p in [Path(__file__),handoff/'manifest.json',references/'freeze.json']},
        reference_freeze_sha256=digest(references/'freeze.json'),ingestion_manifest_sha256=digest(handoff/'manifest.json'))
    (ROOT/'reports/final_handoff.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(report,indent=2))


if __name__=='__main__':main()
