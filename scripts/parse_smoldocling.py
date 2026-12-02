"""Render source pages, generate DocTags, and export page-linked SmolDocling output."""
import argparse
import hashlib
import importlib.metadata
import json
import os
import sys
import time
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
os.environ.setdefault('HF_HOME',str(ROOT/'.cache/huggingface'))
os.environ.setdefault('HF_HUB_DISABLE_XET','1')
os.environ.setdefault('TOKENIZERS_PARALLELISM','false')
os.environ['HF_HUB_OFFLINE']='1'

import pypdfium2 as pdfium
import torch
from PIL import Image
from transformers import AutoProcessor, AutoModelForImageTextToText
from huggingface_hub import snapshot_download
from docling_core.types.doc import ContentLayer, DoclingDocument
from docling_core.types.doc.document import DocTagsDocument
from src.smoldocling_adapter import adapt_page
from src.parsing import chunks


def images_for(entry,dpi):
    path=ROOT/entry['path']
    if hashlib.sha256(path.read_bytes()).hexdigest()!=entry['sha256']:
        raise ValueError('Source changed since selection')
    if path.suffix.lower()=='.pdf':
        document=pdfium.PdfDocument(path)
        try:
            for i in range(len(document)):
                page=document[i]
                width,height=page.get_size()
                bitmap=page.render(scale=dpi/72)
                image=bitmap.to_pil().convert('RGB')
                bitmap.close();page.close()
                yield i+1,image,(width,height,'pt')
        finally:
            document.close()
    else:
        with Image.open(path) as source:
            if source.getexif().get(274,1)!=1:
                raise ValueError('EXIF orientation needs explicit coordinate mapping')
            for i in range(getattr(source,'n_frames',1)):
                source.seek(i)
                image=source.convert('RGB')
                yield i+1,image,(image.width,image.height,'px')


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--selection',type=Path,default=ROOT/'data/selection/reference_pool.json')
    parser.add_argument('--output-root',type=Path,default=ROOT/'data/processed/smoldocling')
    parser.add_argument('--device',choices=['auto','cpu','mps'],default='auto')
    parser.add_argument('--limit-pages',type=int)
    parser.add_argument('--resume',action='store_true')
    parser.add_argument('--max-new-tokens',type=int,default=8192)
    parser.add_argument('--max-seconds',type=float,default=120.)
    args=parser.parse_args()
    if args.max_new_tokens<8 or args.max_seconds<=0 or (args.limit_pages is not None and args.limit_pages<1):
        parser.error('Use at least 8 new tokens, a positive time limit and a positive page limit.')
    device=('mps' if torch.backends.mps.is_available() else 'cpu') if args.device=='auto' else args.device
    if device=='mps' and not torch.backends.mps.is_available():
        raise SystemExit('MPS unavailable in this execution context; use --device cpu or enable local GPU access.')
    torch.set_num_threads(4)
    torch.manual_seed(0)
    model_config=json.loads((ROOT/'config/smoldocling.json').read_text())
    snapshot=snapshot_download(repo_id=model_config['repo_id'],revision=model_config['revision'],
                              allow_patterns=['*.json','*.safetensors','*.txt','*.model','*.jinja'],local_files_only=True)
    settings=dict(**model_config,device=device,dtype='float32',attention='sdpa',dpi=300,
                  prompt='Convert this page to docling.',max_new_tokens=args.max_new_tokens,
                  max_seconds=args.max_seconds,do_sample=False)
    configuration_sha=hashlib.sha256(json.dumps(settings,sort_keys=True).encode()).hexdigest()
    print(f'Loading {model_config["repo_id"]} on {device}',flush=True)
    processor=AutoProcessor.from_pretrained(snapshot,local_files_only=True)
    model=AutoModelForImageTextToText.from_pretrained(snapshot,dtype=torch.float32,
        attn_implementation='sdpa',local_files_only=True).to(device).eval()
    entries=json.loads(args.selection.read_text())['documents']
    directory=args.output_root/'auto';directory.mkdir(parents=True,exist_ok=True)
    raw=args.output_root/'raw';raw.mkdir(parents=True,exist_ok=True)
    pages,failures=[],[]
    stop=False
    for entry in entries:
        if stop:break
        for number,image,dimensions in images_for(entry,300):
            if args.limit_pages is not None and len(pages)>=args.limit_pages:
                image.close();stop=True;break
            print(f'Generating {entry["document_id"]} page {number}',flush=True)
            cache=raw/f'{entry["document_id"]}-p{number}.json'
            try:
                if args.resume and cache.exists():
                    saved=json.loads(cache.read_text())
                    if saved['configuration_sha256']!=configuration_sha or saved['source_sha256']!=entry['sha256']:
                        raise ValueError('Cached configuration/source mismatch')
                else:
                    started=time.perf_counter()
                    messages=[dict(role='user',content=[dict(type='image'),dict(type='text',text=settings['prompt'])])]
                    prompt=processor.apply_chat_template(messages,add_generation_prompt=True)
                    inputs=processor(text=prompt,images=[image],return_tensors='pt').to(device)
                    with torch.inference_mode():
                        output=model.generate(**inputs,max_new_tokens=args.max_new_tokens,max_time=args.max_seconds,
                                              do_sample=False,use_cache=True)
                    if device=='mps':torch.mps.synchronize()
                    tokens=output[0,inputs['input_ids'].shape[1]:].tolist()
                    doctags=processor.decode(tokens,skip_special_tokens=False).lstrip()
                    eos=model.generation_config.eos_token_id
                    eos_set=set(eos if isinstance(eos,list) else [eos])
                    generation=dict(tokens=len(tokens),ended_with_eos=bool(tokens and tokens[-1] in eos_set),
                                    truncated=bool(tokens and tokens[-1] not in eos_set))
                    tags_document=DocTagsDocument.from_doctags_and_image_pairs([doctags],[image])
                    document=DoclingDocument.load_from_doctags(tags_document,document_name=entry['document_id'])
                    layers={ContentLayer.BODY,ContentLayer.FURNITURE,ContentLayer.BACKGROUND,ContentLayer.NOTES}
                    ordered=[]
                    for root in [document.body,document.furniture]:
                        ordered += [item.self_ref for item,_ in document.iterate_items(root=root,traverse_pictures=True,
                            included_content_layers=layers)]
                    saved=dict(document=document.export_to_dict(),ordered_refs=ordered,doctags=doctags,
                               elapsed_seconds=time.perf_counter()-started,generation=generation,
                               configuration_sha256=configuration_sha,source_sha256=entry['sha256'])
                    cache.write_text(json.dumps(saved,ensure_ascii=False)+'\n')
                    del inputs,output
                pages.append(adapt_page(saved,entry,number,dimensions))
                print(f'  {saved["generation"]["tokens"]} tokens; {saved["elapsed_seconds"]:.1f}s; truncated={saved["generation"]["truncated"]}',flush=True)
            except Exception as error:
                failures.append(dict(document_id=entry['document_id'],page=number,error=str(error)))
                print(f'FAILED: {error}',flush=True)
                # Do not omit failed pages from accuracy evaluation.
                width,height,units=dimensions
                pages.append(dict(**{k:entry[k] for k in ['document_id','dataset','path','sha256','synthetic','split']},
                    page=number,width=width,height=height,coordinate_units=units,coordinate_origin='top-left',
                    text='',blocks=[],tables=[],tables_status='conversion_failed',method='smoldocling',route='failed',
                    elapsed_seconds=0.,warnings=[str(error)],text_origin='model_generated',
                    provenance_status='source_page_linked; conversion_failed'))
            finally:
                image.close()
            (directory/'pages.jsonl').write_text(''.join(json.dumps(p,ensure_ascii=False)+'\n' for p in pages))
            summary=dict(method='smoldocling',pages=len(pages),failures=failures,configuration=settings,
                         configuration_sha256=configuration_sha,versions={n:importlib.metadata.version(n) for n in
                         ['torch','transformers','docling-core','Pillow']},
                         truncated_pages=[dict(document_id=p['document_id'],page=p['page']) for p in pages
                                          if p.get('generation',{}).get('truncated')],
                         limitations=['Generative transcription can omit or invent text and values.',
                                      'Locations are model predictions, not verified evidence spans.',
                                      'Development pool and provisional references; no held-out or human-gold claim.',
                                      'Model processor resizes/tiles images internally; generation capped per page.'])
            (directory/'summary.json').write_text(json.dumps(summary,indent=2)+'\n')
    (directory/'chunks.jsonl').write_text(''.join(json.dumps(c,ensure_ascii=False)+'\n' for p in pages for c in chunks(p)))
    print(f'Finished {len(pages)} pages; failures={len(failures)}',flush=True)
    return bool(failures)


if __name__=='__main__':
    raise SystemExit(main())
