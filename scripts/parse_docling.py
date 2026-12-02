"""Run Docling locally with Tesseract and map output to the Phase 1 schema."""
import argparse
import hashlib
import importlib.metadata
import json
import logging
import os
import sys
import time
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
os.environ.setdefault('HF_HOME',str(ROOT/'.cache/huggingface'))
os.environ.setdefault('DOCLING_CACHE_DIR',str(ROOT/'.cache/docling'))
os.environ.setdefault('HF_HUB_DISABLE_XET','1')
os.environ.setdefault('TOKENIZERS_PARALLELISM','false')
if '--offline' in sys.argv:
    os.environ['HF_HUB_OFFLINE']='1'

from docling.datamodel.accelerator_options import AcceleratorDevice, AcceleratorOptions
from docling.datamodel.base_models import InputFormat
from docling.datamodel.pipeline_options import PdfPipelineOptions,TesseractCliOcrOptions
from docling.document_converter import DocumentConverter,ImageFormatOption,PdfFormatOption
from docling_core.types.doc import ContentLayer
from PIL import Image
from pypdf import PdfReader
from src.docling_adapter import adapt_document
from src.parsing import chunks


class WarningCapture(logging.Handler):
    def __init__(self):
        super().__init__(level=logging.WARNING)
        self.events=[]

    def emit(self,record):
        self.events.append(dict(level=record.levelname,logger=record.name,message=record.getMessage()))


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--selection',type=Path,default=ROOT/'data/selection/reference_pool.json')
    parser.add_argument('--output-root',type=Path,default=ROOT/'data/processed/docling')
    parser.add_argument('--initialize-only',action='store_true')
    parser.add_argument('--limit',type=int)
    parser.add_argument('--resume',action='store_true')
    parser.add_argument('--offline',action='store_true',help='Use cached models without network access')
    args=parser.parse_args()
    logging.basicConfig(level=logging.INFO)
    capture=WarningCapture()
    logging.getLogger().addHandler(capture)
    options=PdfPipelineOptions()
    options.do_ocr=True
    options.do_table_structure=True
    options.ocr_options=TesseractCliOcrOptions(lang=['eng'],psm=3,scale=300/72)
    options.accelerator_options=AcceleratorOptions(device=AcceleratorDevice.CPU,num_threads=4)
    options.document_timeout=300
    options.enable_remote_services=False
    configuration_sha256=hashlib.sha256(json.dumps(options.model_dump(mode='json'),sort_keys=True).encode()).hexdigest()
    converter=DocumentConverter(allowed_formats=[InputFormat.PDF,InputFormat.IMAGE],format_options={
        InputFormat.PDF:PdfFormatOption(pipeline_options=options),
        InputFormat.IMAGE:ImageFormatOption(pipeline_options=options)})
    started=time.perf_counter()
    converter.initialize_pipeline(InputFormat.PDF)
    initialization_seconds=time.perf_counter()-started
    if args.initialize_only:
        print(f'Docling models ready in {initialization_seconds:.2f} seconds')
        return
    entries=json.loads(args.selection.read_text())['documents']
    if args.limit:
        entries=entries[:args.limit]
    directory=args.output_root/'auto'
    raw=args.output_root/'raw'
    directory.mkdir(parents=True,exist_ok=True)
    raw.mkdir(parents=True,exist_ok=True)
    pages,failures=[],[]
    for entry in entries:
        print(f"Converting {entry['document_id']}",flush=True)
        path=ROOT/entry['path']
        cache=raw/(entry['document_id']+'.json')
        try:
            if hashlib.sha256(path.read_bytes()).hexdigest()!=entry['sha256']:
                raise ValueError('Source changed since selection')
            if path.suffix=='.pdf':
                source_dimensions={i+1:(float(p.mediabox.width),float(p.mediabox.height),'pt')
                                   for i,p in enumerate(PdfReader(path).pages)}
            else:
                with Image.open(path) as image:
                    if image.getexif().get(274,1)!=1:
                        raise ValueError('EXIF orientation needs a source-coordinate transform')
                    source_dimensions={1:(image.width,image.height,'px')}
            if args.resume and cache.exists():
                saved=json.loads(cache.read_text())
                if saved['source_sha256']!=entry['sha256']:
                    raise ValueError('Cached source hash mismatch')
                if saved.get('configuration_sha256',configuration_sha256)!=configuration_sha256:
                    raise ValueError('Cached pipeline configuration mismatch')
            else:
                capture.events.clear()
                started=time.perf_counter()
                result=converter.convert(path)
                elapsed=time.perf_counter()-started
                if str(result.status.value)!='success':
                    raise ValueError(f'Docling conversion status: {result.status}')
                doc=result.document
                layers={ContentLayer.BODY,ContentLayer.FURNITURE,ContentLayer.BACKGROUND,ContentLayer.NOTES}
                ordered=[]
                for root in [doc.body,doc.furniture]:
                    ordered += [item.self_ref for item,_ in doc.iterate_items(root=root,traverse_pictures=True,
                                                                             included_content_layers=layers)]
                saved=dict(document=doc.export_to_dict(),ordered_refs=ordered,elapsed_seconds=elapsed,
                           source_sha256=entry['sha256'],configuration_sha256=configuration_sha256,
                           conversion_warnings=list(capture.events))
                cache.write_text(json.dumps(saved,ensure_ascii=False)+'\n')
            pages.extend(adapt_document(saved['document'],saved['ordered_refs'],entry,source_dimensions,saved['elapsed_seconds']))
        except Exception as error:
            logging.exception('Failed %s',entry['document_id'])
            failures.append(dict(document_id=entry['document_id'],error=str(error)))
        # Checkpoint completed documents so a failed later file doesn't erase work.
        (directory/'pages.jsonl').write_text(''.join(json.dumps(p,ensure_ascii=False)+'\n' for p in pages))
    (directory/'chunks.jsonl').write_text(''.join(json.dumps(c,ensure_ascii=False)+'\n' for p in pages for c in chunks(p)))
    cached_models={str(p.relative_to(ROOT/'.cache/huggingface/hub')):p.read_text().strip()
                   for p in (ROOT/'.cache/huggingface/hub').glob('models--*/refs/*') if p.is_file()}
    summary=dict(method='docling_tesseract',pages=len(pages),documents_requested=len(entries),failures=failures,
                 initialization_seconds=initialization_seconds,options=options.model_dump(mode='json'),
                 versions={n:importlib.metadata.version(n) for n in ['docling-slim','docling-core','docling-ibm-models','torch','transformers']},
                 model_revisions=cached_models,
                 limitations=['Development pool with provisional reference candidates, not a held-out benchmark.',
                              'Plain row-major table serialization; no Markdown delimiters added.',
                              'Conversion wall time amortized over pages; not comparable with extractor-only baseline timing.',
                              'Same Tesseract engine; Docling layout/OCR regions/rendering differ from baseline.'])
    summary['conversion_warnings']={entry['document_id']:json.loads((raw/(entry['document_id']+'.json')).read_text()).get('conversion_warnings',[])
                                    for entry in entries if (raw/(entry['document_id']+'.json')).exists()}
    (directory/'summary.json').write_text(json.dumps(summary,indent=2)+'\n')
    print(json.dumps({k:summary[k] for k in ['pages','documents_requested','failures']},indent=2),flush=True)
    return bool(failures)


if __name__=='__main__':
    raise SystemExit(main())
