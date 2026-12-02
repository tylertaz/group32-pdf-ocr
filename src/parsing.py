"""Native PDF and Tesseract baselines with page-relative evidence offsets."""
import hashlib
import os
import time
from collections import defaultdict
from pathlib import Path

import pdfplumber
import pypdfium2 as pdfium
import pytesseract
from PIL import Image
import tiktoken
from src.preprocessing import prepare_image

os.environ.setdefault('TIKTOKEN_CACHE_DIR', str(Path(__file__).resolve().parents[1]/'.cache/tiktoken'))


def assemble(blocks):
    text = ''
    for block in blocks:
        if text:
            text += '\n'
        block['start'] = len(text)
        text += block['text']
        block['end'] = len(text)
    return text


def native_page(page):
    start = time.perf_counter()
    blocks = [{'text': line['text'], 'bbox': [line['x0'], line['top'], line['x1'], line['bottom']],
               'confidence': None} for line in page.extract_text_lines(return_chars=False)]
    tables = [{'bbox': list(table.bbox), 'cells': table.extract()}
              for table in page.find_tables()]
    return {'text': assemble(blocks), 'blocks': blocks, 'tables': tables,
            'tables_status': 'native_line_detection_baseline', 'method': 'pdfplumber',
            'elapsed_seconds': time.perf_counter() - start,
            'features': {'text_chars': len(page.chars),
                         'text_density': len(page.chars) / max(page.width * page.height, 1),
                         'image_count': len(page.images),
                         'image_coverage': min(1., sum(max(0, x['x1']-x['x0']) * max(0, x['bottom']-x['top'])
                                                       for x in page.images) / max(page.width * page.height, 1))}}


def ocr_page(image, scale_x=1., scale_y=1., language='eng', timeout=120, preprocessing='baseline'):
    start = time.perf_counter()
    prepared = prepare_image(image, preprocessing)
    try:
        data = pytesseract.image_to_data(prepared.image, lang=language,
                                        config='--psm 3', output_type=pytesseract.Output.DICT,
                                        timeout=timeout)
    except Exception:
        prepared.image.close()
        raise
    lines = defaultdict(list)
    for index, text in enumerate(data['text']):
        if text.strip():
            lines[(data['block_num'][index], data['par_num'][index], data['line_num'][index])].append(index)
    blocks = []
    for indices in lines.values():
        left = min(data['left'][i] for i in indices)
        top = min(data['top'][i] for i in indices)
        right = max(data['left'][i] + data['width'][i] for i in indices)
        bottom = max(data['top'][i] + data['height'][i] for i in indices)
        confidences = [float(data['conf'][i]) / 100 for i in indices if float(data['conf'][i]) >= 0]
        polygon = prepared.source_polygon([left,top,right,bottom])
        polygon = [[max(0,min(image.width,x))*scale_x, max(0,min(image.height,y))*scale_y] for x,y in polygon]
        blocks.append({'text': ' '.join(data['text'][i] for i in indices),
                       'bbox': [min(p[0] for p in polygon), min(p[1] for p in polygon),
                                max(p[0] for p in polygon), max(p[1] for p in polygon)],
                       'source_polygon': polygon,
                       'confidence': sum(confidences)/len(confidences) if confidences else None})
    prepared.image.close()
    return {'text': assemble(blocks), 'blocks': blocks, 'tables': [], 'preprocessing': prepared.metadata,
            'tables_status': 'not_extracted_by_ocr_baseline', 'method': 'tesseract',
            'elapsed_seconds': time.perf_counter() - start}


def parse_document(entry, root, mode='auto', dpi=300, language='eng', preprocessing='baseline', router=None):
    path = root / entry['path']
    if hashlib.sha256(path.read_bytes()).hexdigest() != entry['sha256']:
        raise ValueError(f'Source changed since pilot selection: {path}')
    meta = {key: entry[key] for key in ('document_id', 'dataset', 'path', 'sha256', 'synthetic', 'split')}

    def record(number, width, height, units, result, route):
        return dict(meta, page=number, width=width, height=height, coordinate_units=units,
                    coordinate_origin='top-left', route=route, **result)

    if path.suffix.lower() == '.pdf':
        rendered = None
        try:
            with pdfplumber.open(path) as pdf:
                for index, page in enumerate(pdf.pages):
                    native = native_page(page)
                    routing=router.decide(native) if router is not None and mode=='auto' else None
                    use_ocr = mode == 'ocr' or (mode == 'auto' and
                        (routing['use_ocr'] if routing else len(native['text'].strip()) < 20))
                    if use_ocr:
                        if rendered is None:
                            rendered = pdfium.PdfDocument(path)
                        render_page = rendered[index]
                        bitmap = render_page.render(scale=dpi/72)
                        image = bitmap.to_pil().copy()
                        bitmap.close()
                        render_page.close()
                        result = ocr_page(image, page.width/image.width, page.height/image.height, language,
                                          preprocessing=preprocessing)
                        image.close()
                        result['features'] = native['features']
                        result['elapsed_seconds'] += native['elapsed_seconds']
                    else:
                        result = native
                    if routing is not None:result['routing']=routing
                    yield record(index+1, page.width, page.height, 'pt', result,
                                 'forced' if mode != 'auto' else 'logistic_regression' if routing else 'heuristic')
        finally:
            if rendered is not None:
                rendered.close()
    else:
        with Image.open(path) as image:
            for index in range(getattr(image, 'n_frames', 1)):
                image.seek(index)
                if mode == 'native':
                    result = {'text': '', 'blocks': [], 'tables': [], 'method': 'native_unavailable',
                              'tables_status': 'not_assessed', 'elapsed_seconds': 0.}
                else:
                    result = ocr_page(image, language=language, preprocessing=preprocessing)
                    if router is not None and mode=='auto':
                        result['routing']=router.decide(dict(method='native_unavailable'))
                yield record(index+1, image.width, image.height, 'px', result, 'image_input')


def chunks(page, max_tokens=800):
    """Page-bounded token chunks; short pages/tails may contain fewer than 400 tokens."""
    if max_tokens < 8:
        raise ValueError('Token budget must be at least 8')
    encoder = tiktoken.get_encoding('cl100k_base')
    text, begin, index = page['text'], 0, 1
    while begin < len(text):
        # Find a character boundary within budget, including pathological long words.
        low, high = begin+1, len(text)
        end = begin
        while low <= high:
            middle = (low+high)//2
            if len(encoder.encode(text[begin:middle], disallowed_special=())) <= max_tokens:
                end, low = middle, middle+1
            else:
                high = middle-1
        if end < len(text):
            boundary = max(text.rfind(' ', begin, end), text.rfind('\n', begin, end))
            if boundary > begin+(end-begin)//2:
                end = boundary+1
        if end == begin:
            raise ValueError('Unable to fit a character in token budget')
        chunk_text = text[begin:end]
        token_count = len(encoder.encode(chunk_text, disallowed_special=()))
        chunk = {'chunk_id': f"{page['document_id']}:p{page['page']}:c{index}",
               'document_id': page['document_id'], 'dataset': page['dataset'],
               'source_path': page['path'], 'page': page['page'], 'method': page['method'],
               'start': begin, 'end': end, 'text': chunk_text,
               'token_count': token_count, 'tokenizer': 'cl100k_base',
               'short_chunk': token_count < 400,
               'split': page['split'], 'synthetic': page['synthetic']}
        for key in ('text_origin','bbox_origin','provenance_status'):
            if key in page:
                chunk[key]=page[key]
        yield chunk
        begin, index = end, index+1
