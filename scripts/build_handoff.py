"""Package learned-router source output for the extraction phase, without reference answers."""
import argparse
import hashlib
import json
import sys
from collections import Counter
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from src.parsing import chunks


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--inputs-only',action='store_true',help='Prepare pages/chunks before constructing the reference benchmarks')
    args=parser.parse_args()
    protocol_path=ROOT/'data/selection/evaluation_protocol.json'
    protocol=json.loads(protocol_path.read_text())
    for path,sha in protocol['files_sha256'].items():
        if digest(ROOT/path)!=sha:raise ValueError('Frozen pipeline changed before handoff: '+path)
    assigned={d['document_id']:d for d in json.loads((ROOT/'data/selection/splits.json').read_text())['documents']}
    pages=[];seen=set();input_paths=[]
    for split,path in [('development',ROOT/'data/processed/router_fit/auto/pages.jsonl'),
                       ('test',ROOT/'data/processed/heldout_router/auto/pages.jsonl')]:
        input_paths.append(path)
        for line in path.read_text().splitlines():
            page=json.loads(line);entry=assigned[page['document_id']]
            key=page['document_id'],page['page']
            if key in seen or page['split']!=split or entry['split']!=split:
                raise ValueError('Duplicate page or partition mismatch')
            seen.add(key)
            if digest(ROOT/page['path'])!=page['sha256'] or page['sha256']!=entry['sha256']:
                raise ValueError('Source hash mismatch')
            if page['routing']['model_sha256']!=protocol['files_sha256']['config/page_router.json']:
                raise ValueError('Unexpected routing model')
            page.update(group_id=entry['group_id'],
                text_origin='ocr_recognized' if page['method']=='tesseract' else 'embedded_pdf_text',
                bbox_origin='ocr_detected' if page['method']=='tesseract' else 'native_pdf_coordinates',
                provenance_status='source_page_linked; extracted_text_requires_fact_validation')
            for block in page['blocks']:
                if page['text'][block['start']:block['end']]!=block['text']:
                    raise ValueError('Block offset mismatch')
            pages.append(page)
    if len(pages)!=70:raise ValueError('Expected 40 development and 30 test source pages')
    directory=ROOT/'data/processed/handoff';directory.mkdir(parents=True,exist_ok=True)
    (directory/'pages.jsonl').write_text(''.join(json.dumps(p,ensure_ascii=False)+'\n' for p in pages))
    chunk_rows=[]
    for p in pages:
        for c in chunks(p):
            c.update(source_sha256=p['sha256'],group_id=p['group_id'],route=p['route'],
                     router_model_sha256=p['routing']['model_sha256'])
            chunk_rows.append(c)
    (directory/'chunks.jsonl').write_text(''.join(json.dumps(c,ensure_ascii=False)+'\n' for c in chunk_rows))
    if args.inputs_only:
        print(json.dumps(dict(page_count=len(pages),chunk_count=len(chunk_rows),status='ingestion_inputs_prepared')))
        return
    reference_report=json.loads((ROOT/'reports/reference_benchmarks.json').read_text())
    scan_report=json.loads((ROOT/'reports/scan_degradation.json').read_text())
    statistics=json.loads((ROOT/'reports/statistical_comparisons.json').read_text())
    project_check=json.loads((ROOT/'reports/project_entrypoint.json').read_text())
    if reference_report['freeze_status']!='frozen':raise ValueError('Benchmark references must be sealed before final handoff')
    if reference_report['questions_by_split']['test']<40:raise ValueError('At least 40 held-out questions are required')
    if not project_check['passed']:raise ValueError('Standard parsing command failed its real-PDF check')
    form_types={
        'funsd-0000971160':'suggestion_form','funsd-0000989556':'product_specification',
        'funsd-0000999294':'product_test_tables','funsd-0001118259':'substitution_table',
        'funsd-82092117':'fax_cover',
        'funsd-91814768_91814769':'treasurer_report_table','funsd-82504862':'legal_case_form',
        'funsd-86236474_6476':'progress_report_form','funsd-86079776_9777':'blank_creative_template',
        'funsd-82254765':'event_request_table'}
    mass_layouts={1:'cover',2:'prose_and_ratings',3:'multi_column_prose',4:'prose_table_and_chart',
                  5:'proposal_terms_table',6:'underwriting_questionnaire'}
    tags=[]
    for p in pages:
        entry=assigned[p['document_id']]
        if p['dataset']=='massmutual':layout=mass_layouts[p['page']]
        elif p['dataset']=='funsd':layout=form_types.get(p['document_id'],'scanned_form')
        else:
            name=p['document_id'].removesuffix('-SCAN')
            layout=next((label for suffix,label in [('ADJ','key_value_and_narrative'),('ESTIMATE','estimate_table'),
                ('FNOL','claim_form_and_narrative'),('SETTLEMENT','settlement_letter'),('DENIAL','denial_letter'),
                ('DEC','declarations_and_coverage_table'),('SCHEDULE','coverage_table'),
                ('ENDORSEMENTS','endorsement_table'),('ACCIDENT','accident_form_and_sketch'),
                ('IDCARD','identity_specimen_and_key_values')] if name.endswith('-'+suffix)),'other')
        tags.append(dict(document_id=p['document_id'],page=p['page'],dataset=p['dataset'],split=p['split'],
            group_id=p['group_id'],source_sha256=p['sha256'],document_type=entry.get('document_type','form'),
            input_format=Path(p['path']).suffix.lstrip('.'),layout=layout,primary_language='en',
            text_length=len(p['text']),length_class='short' if len(p['text'])<1000 else 'medium' if len(p['text'])<2500 else 'long',
            synthetic=p['synthetic']))
    tag_path=ROOT/'data/selection/handoff_tags.json'
    tag_path.write_text(json.dumps(dict(scope='Source-reviewed profiles for the selected 70-page sample only',
        length_basis='Extracted text; does not establish completeness',pages=tags),indent=2)+'\n')
    report=dict(scope='Aarav Phase 1 core implementation and evaluated sample handoff',
        page_count=len(pages),document_count=len({p['document_id'] for p in pages}),chunk_count=len(chunk_rows),
        by_dataset=dict(Counter(p['dataset'] for p in pages)),by_split=dict(Counter(p['split'] for p in pages)),
        by_extractor=dict(Counter(p['method'] for p in pages)),max_chunk_tokens=max(c['token_count'] for c in chunk_rows),
        short_chunks=sum(c['short_chunk'] for c in chunk_rows),standard_parsing_command='scripts/parse_project.py',
        artifacts={str(p.relative_to(ROOT)):digest(p) for p in [directory/'pages.jsonl',directory/'chunks.jsonl']},
        inputs_sha256={str(p.relative_to(ROOT)):digest(p) for p in input_paths+[
            ROOT/'reports/reference_benchmarks.json',ROOT/'reports/scan_degradation.json',
            ROOT/'reports/statistical_comparisons.json',ROOT/'reports/project_entrypoint.json',
            ROOT/'docs/annotation_guide.md',ROOT/'docs/phase1_report.md',ROOT/'docs/proposal_updates.md',tag_path,Path(__file__)]},
        reference_benchmarks=dict(extraction_chunks=reference_report['extraction_chunks'],
            entity_mentions=reference_report['entity_mentions'],relations=reference_report['relations'],
            questions=reference_report['questions'],question_kinds=reference_report['question_kinds'],
            questions_by_split=reference_report['questions_by_split'],reference_version=reference_report['reference_version']),
        statistical_comparisons={name:dict(reference_pages=data['reference_pages'],source_groups=data['source_groups'],
            pairs=len(data['paired_comparisons'])) for name,data in statistics['families'].items()},
        scan_robustness=dict(source_pages=scan_report['source_pages'],rendered_images=scan_report['rendered_images'],ocr_runs=scan_report['ocr_runs']),
        sample_tags=str(tag_path.relative_to(ROOT)),
        router_model_sha256=protocol['files_sha256']['config/page_router.json'],protocol_sha256=digest(protocol_path),
        completed=['Frozen local inventory and source hashes for the selected datasets.',
                   'Native/OCR baselines, OCR preprocessing experiment and modern-parser development comparisons.',
                   'Group-separated development/test assignment and source-checked reference preparation.',
                   'Logistic regression router with grouped development cross-validation.',
                   'Fixed reserved-test evaluation with text, currency, table-value and reading-order checks.',
                   'Page-linked text blocks, coordinates, source hashes and token-bounded chunks.',
                   'Source-reviewed sample layout/type/length tags, annotation guide and Phase 1 report section.',
                   f"65 source-checked extraction reference chunks and {reference_report['questions']} evidence-linked QA questions, including 40 held-out questions.",
                   'Controlled development-only scan-degradation experiment with 80 OCR runs.',
                   'Grouped CER/WER confidence intervals and Holm-adjusted paired comparisons for every saved comparison family.',
                   'Standard learned-router entry point with a real-OCR native, scanned and mixed PDF regression check.'],
        evaluation_reports=['reports/router_evaluation.json','reports/heldout_evaluation.json',
                            'reports/docling_comparison.json','reports/smoldocling_comparison.json',
                            'reports/pdf_extract_kit_comparison.json','reports/ocr_preprocessing.json',
                            'reports/reference_benchmarks.json','reports/scan_degradation.json',
                            'reports/statistical_comparisons.json','reports/project_entrypoint.json'],
        contract=dict(page_identity=['document_id','page','sha256'],
            coordinates='top-left; PDF points or source-image pixels, recorded per page',
            block_and_chunk_offsets='Exact character slices of the associated extracted page text',
            partitioning='Keep split and group_id when creating extraction training or evaluation sets',
            ingest='pages.jsonl/chunks.jsonl contain extracted source content; reference transcripts/answers are not included'),
        limitations=['The packaged sample is 70 pages, not the entire 1,245-page parsing inventory.',
            'Source-checked references retain their provenance; no independent human annotation is claimed.',
            'Reference annotations cover declared fields; no exhaustive free-text ontology annotation or inter-rater agreement is claimed.',
            'Four reserved-test forms remain excluded from scoring for unresolved source text; their predictions remain packaged.',
            'Modern-parser comparisons are development results; reserved-test evaluation covers native/OCR/heuristic/learned routing.',
            'PDF-Extract-Kit table recognition was unavailable on this hardware; only layout/OCR was benchmarked.',
            'Shared template families remain across source groups.',
            'Entity/relation extraction, ontology modeling, graph construction, retrieval and the web interface belong to later phases.'])
    (directory/'manifest.json').write_text(json.dumps(report,indent=2)+'\n')
    (ROOT/'reports/phase1_handoff.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps({k:report[k] for k in ['page_count','document_count','chunk_count','by_split','by_extractor']},indent=2))


if __name__=='__main__':
    main()
