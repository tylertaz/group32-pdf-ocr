"""Benchmark PDF-Extract-Kit layout and Latin-script OCR locally on source pages."""
import argparse
import hashlib
import importlib.metadata
import importlib.util
import json
import os
import subprocess
import sys
import time
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
os.environ.setdefault('MPLCONFIGDIR',str(ROOT/'.cache/matplotlib'))
os.environ.setdefault('YOLO_CONFIG_DIR',str(ROOT/'.cache/ultralytics'))
os.environ.setdefault('OMP_NUM_THREADS','1')
os.environ.setdefault('OPENBLAS_NUM_THREADS','1')
os.environ.setdefault('FLAGS_use_mkldnn','0')

import pypdfium2 as pdfium
import torch
from PIL import Image
from src.parsing import chunks
from src.pdf_extract_kit_adapter import adapt_page


def source_pages(entry):
    path=ROOT/entry['path']
    if hashlib.sha256(path.read_bytes()).hexdigest()!=entry['sha256']:
        raise ValueError('Source changed since selection')
    if path.suffix.lower()=='.pdf':
        document=pdfium.PdfDocument(path)
        try:
            for i in range(len(document)):
                page=document[i]
                width,height=page.get_size()
                bitmap=page.render(scale=300/72)
                image=bitmap.to_pil().convert('RGB')
                bitmap.close();page.close()
                yield i+1,image,(width,height,'pt')
        finally:
            document.close()
    else:
        with Image.open(path) as source:
            if source.getexif().get(274,1)!=1:
                raise ValueError('EXIF rotation needs explicit coordinate mapping')
            for i in range(getattr(source,'n_frames',1)):
                source.seek(i)
                image=source.convert('RGB')
                yield i+1,image,(image.width,image.height,'px')


def load_component(name,path):
    # Import selected upstream files directly. The toolkit's tasks/__init__.py
    # eagerly imports unused formula/CUDA modules, which this run does not use.
    spec=importlib.util.spec_from_file_location(name,path)
    module=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--selection',type=Path,default=ROOT/'data/selection/reference_pool.json')
    parser.add_argument('--output-root',type=Path,default=ROOT/'data/processed/pdf_extract_kit')
    parser.add_argument('--limit-pages',type=int)
    parser.add_argument('--resume',action='store_true')
    args=parser.parse_args()
    if args.limit_pages is not None and args.limit_pages<1:
        parser.error('Page limit must be positive')
    config=json.loads((ROOT/'config/pdf_extract_kit.json').read_text())
    source=ROOT/'.cache/pdf-extract-kit'
    revision=subprocess.check_output(['git','-C',str(source),'rev-parse','HEAD'],text=True).strip()
    if revision!=config['source_revision']:
        raise SystemExit('Toolkit source revision differs from pinned revision')
    model_root=ROOT/'.cache/pdf-extract-kit-models'
    manifest=json.loads((model_root/'manifest.json').read_text())
    if manifest['config']!=config:
        raise SystemExit('Model manifest configuration mismatch')
    for f in manifest['files']:
        if hashlib.sha256((model_root/f['path']).read_bytes()).hexdigest()!=f['sha256']:
            raise SystemExit(f'Model file hash mismatch: {f["path"]}')
    onnx_manifest=json.loads((model_root/'onnx_manifest.json').read_text())
    if onnx_manifest['original']!=manifest:
        raise SystemExit('ONNX conversion used different original weights')
    for f in onnx_manifest['files']:
        if hashlib.sha256((model_root/f['path']).read_bytes()).hexdigest()!=f['sha256']:
            raise SystemExit('Converted model hash mismatch')
    settings=dict(**config,device='cpu',torch_threads=4,ocr_threads='ONNX Runtime default',dpi=300,layout_img_size=1024,
        layout_conf=.25,layout_iou=.45,ocr_detection_lang='en',ocr_recognition='Latin PP-OCRv3',det_db_box_thresh=.3,
        use_angle_cls=False,ocr_backend='onnxruntime',drop_score=.5,
        det_limit_side_len=960,ocr_version='PP-OCRv4',
        reading_order='layout anchors top-to-bottom, left-to-right; spans within regions; unmatched spans kept',
        table_structure='unavailable_cuda_required',formula_recognition='disabled')
    versions={name:importlib.metadata.version(name) for name in
              ['torch','torchvision','paddlepaddle','paddleocr','paddle2onnx','onnxruntime','doclayout-yolo','numpy','pypdfium2']}
    sys.path.insert(0,str(source))
    torch.set_num_threads(4)
    torch.manual_seed(0)
    print('Importing selected upstream layout and OCR components',flush=True)
    layout_module=load_component('pdfkit_selected_layout',source/'pdf_extract_kit/tasks/layout_detection/models/yolo.py')
    ocr_module=load_component('pdfkit_selected_ocr',source/'pdf_extract_kit/tasks/ocr/models/paddle_ocr.py')
    import paddleocr
    dictionary=Path(paddleocr.__file__).parent/config['rec_dictionary']
    settings['rec_dictionary_sha256']=hashlib.sha256(dictionary.read_bytes()).hexdigest()
    configuration_sha=hashlib.sha256(json.dumps(dict(settings=settings,versions=versions,
        models=manifest['files'],onnx=onnx_manifest),sort_keys=True).encode()).hexdigest()
    print('Loading local layout/OCR weights',flush=True)
    layout=layout_module.LayoutDetectionYOLO(dict(model_path=str(model_root/config['layout_model']),
        img_size=1024,conf_thres=.25,iou_thres=.45,visualize=False,device='cpu'))
    ocr=ocr_module.ModifiedPaddleOCR(dict(lang='en',use_gpu=False,use_angle_cls=False,use_onnx=True,
        det_model_dir=str(model_root/'detection.onnx'),rec_model_dir=str(model_root/'recognition.onnx'),
        cls_model_dir=str(model_root/config['cls_model_dir']),det_db_box_thresh=.3,drop_score=.5,
        rec_char_dict_path=str(dictionary),
        det_limit_side_len=960,ocr_version='PP-OCRv4',enable_mkldnn=False,cpu_threads=1,
        show_log=False,save_crop_res=False))
    if ocr.text_detector.predictor.get_providers()!=['CPUExecutionProvider'] or ocr.text_recognizer.predictor.get_providers()!=['CPUExecutionProvider']:
        raise SystemExit('This benchmark requires the CPU ONNX execution provider')
    directory=args.output_root/'auto';directory.mkdir(parents=True,exist_ok=True)
    raw=args.output_root/'raw';raw.mkdir(parents=True,exist_ok=True)
    pages,failures=[],[]
    stop=False
    for entry in json.loads(args.selection.read_text())['documents']:
        if stop:break
        for number,image,dimensions in source_pages(entry):
            if args.limit_pages is not None and len(pages)>=args.limit_pages:
                image.close();stop=True;break
            print(f'Processing {entry["document_id"]} page {number}',flush=True)
            cache=raw/f'{entry["document_id"]}-p{number}.json'
            try:
                if args.resume and cache.exists():
                    saved=json.loads(cache.read_text())
                    if saved['configuration_sha256']!=configuration_sha or saved['source_sha256']!=entry['sha256']:
                        raise ValueError('Cached configuration/source mismatch')
                else:
                    started=time.perf_counter()
                    with torch.inference_mode():
                        result=layout.predict([image],str(raw))[0]
                    regions=[]
                    for box,score,label in zip(result.boxes.xyxy.tolist(),result.boxes.conf.tolist(),result.boxes.cls.tolist()):
                        x0,y0,x1,y1=box
                        regions.append(dict(poly=[x0,y0,x1,y0,x1,y1,x0,y1],score=score,
                                            category_type=layout.id_to_names[int(label)]))
                    spans=[]
                    recognized=ocr.ocr(image,cls=False)[0] or []
                    for polygon,(text,score) in recognized:
                        spans.append(dict(poly=[v for point in polygon for v in point],text=text,score=float(score)))
                    saved=dict(layout=regions,ocr=spans,image_size=list(image.size),
                        elapsed_seconds=time.perf_counter()-started,
                        source_sha256=entry['sha256'],configuration_sha256=configuration_sha)
                    cache.write_text(json.dumps(saved,ensure_ascii=False)+'\n')
                page=adapt_page(saved,entry,number,dimensions)
                pages.append(page)
                print(f'  {len(page["blocks"])} OCR spans; {len(page["layout_regions"])} layout regions; {saved["elapsed_seconds"]:.1f}s',flush=True)
            except Exception as error:
                print(f'FAILED: {error}',flush=True)
                failures.append(dict(document_id=entry['document_id'],page=number,error=str(error)))
                width,height,units=dimensions
                pages.append(dict(**{k:entry[k] for k in ['document_id','dataset','path','sha256','synthetic','split']},
                    page=number,width=width,height=height,coordinate_units=units,coordinate_origin='top-left',
                    text='',blocks=[],tables=[],layout_regions=[],tables_status='conversion_failed',
                    method='pdf_extract_kit_layout_paddleocr',route='failed',elapsed_seconds=0.,warnings=[str(error)]))
            finally:
                image.close()
            (directory/'pages.jsonl').write_text(''.join(json.dumps(p,ensure_ascii=False)+'\n' for p in pages))
            summary=dict(method='pdf_extract_kit_layout_paddleocr',pages=len(pages),failures=failures,
                configuration=settings,configuration_sha256=configuration_sha,versions=versions,
                model_files=manifest['files'],onnx_conversion=onnx_manifest,
                scope='Layout detection plus Latin-script OCR through ONNX Runtime, with a fixed custom ordering adapter',
                limitations=['No learned reading-order model; custom layout-based geometric ordering.',
                    'No table cell structure: upstream StructEqTable requires NVIDIA CUDA.',
                    'Formula detection/recognition not enabled.',
                    'Native Paddle 2.6.2 CPU inference crashed on this Mac; original weights converted to ONNX without quantization.',
                    'Numerical parity with native Paddle inference could not be checked on this hardware.',
                    'Full-page OCR retains unmatched spans; layout does not gate text detection.',
                    'Development pool with provisional references; not human gold or held-out performance.'])
            (directory/'summary.json').write_text(json.dumps(summary,indent=2)+'\n')
    (directory/'chunks.jsonl').write_text(''.join(json.dumps(c,ensure_ascii=False)+'\n' for p in pages for c in chunks(p)))
    print(f'Finished {len(pages)} pages; failures={len(failures)}',flush=True)
    return bool(failures)


if __name__=='__main__':
    raise SystemExit(main())
