"""Package learned-router source output for the extraction phase, without reference answers."""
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
    report=dict(scope='Aarav Phase 1 core implementation and evaluated sample handoff',
        page_count=len(pages),document_count=len({p['document_id'] for p in pages}),chunk_count=len(chunk_rows),
        by_dataset=dict(Counter(p['dataset'] for p in pages)),by_split=dict(Counter(p['split'] for p in pages)),
        by_extractor=dict(Counter(p['method'] for p in pages)),max_chunk_tokens=max(c['token_count'] for c in chunk_rows),
        artifacts={str(p.relative_to(ROOT)):digest(p) for p in [directory/'pages.jsonl',directory/'chunks.jsonl']},
        inputs_sha256={str(p.relative_to(ROOT)):digest(p) for p in input_paths},
        router_model_sha256=protocol['files_sha256']['config/page_router.json'],protocol_sha256=digest(protocol_path),
        completed=['Frozen local inventory and source hashes for the selected datasets.',
                   'Native/OCR baselines, OCR preprocessing experiment and modern-parser development comparisons.',
                   'Group-separated development/test assignment and source-checked reference preparation.',
                   'Logistic regression router with grouped development cross-validation.',
                   'Fixed reserved-test evaluation with text, currency, table-value and reading-order checks.',
                   'Page-linked text blocks, coordinates, source hashes and token-bounded chunks.'],
        evaluation_reports=['reports/router_evaluation.json','reports/heldout_evaluation.json',
                            'reports/docling_comparison.json','reports/smoldocling_comparison.json',
                            'reports/pdf_extract_kit_comparison.json','reports/ocr_preprocessing.json'],
        contract=dict(page_identity=['document_id','page','sha256'],
            coordinates='top-left; PDF points or source-image pixels, recorded per page',
            block_and_chunk_offsets='Exact character slices of the associated extracted page text',
            partitioning='Keep split and group_id when creating extraction training or evaluation sets',
            ingest='pages.jsonl/chunks.jsonl contain extracted source content; reference transcripts/answers are not included'),
        limitations=['The packaged sample is 70 pages, not the entire 1,245-page parsing inventory.',
            'Source-checked references retain their provenance; no independent human annotation is claimed.',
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
