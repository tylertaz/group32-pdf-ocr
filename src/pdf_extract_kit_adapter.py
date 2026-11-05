"""Preserve OCR spans and layout predictions without inventing table cells."""
from src.parsing import assemble


def bbox(poly):
    if len(poly)!=8:
        raise ValueError('Expected four polygon corners')
    return [min(poly[::2]),min(poly[1::2]),max(poly[::2]),max(poly[1::2])]


def adapt_page(saved,entry,number,dimensions):
    width,height,units=dimensions
    image_width,image_height=saved['image_size']
    sx,sy=width/image_width,height/image_height

    def scaled(poly):
        return [[max(0,min(width,x*sx)),max(0,min(height,y*sy))] for x,y in zip(poly[::2],poly[1::2])]

    regions=[]
    for index,r in enumerate(saved['layout']):
        polygon=scaled(r['poly'])
        regions.append(dict(region_id=index,label=r['category_type'],confidence=r['score'],
            bbox=bbox([v for point in polygon for v in point])))
    blocks=[]
    for span in saved['ocr']:
        if not span['text'].strip():
            continue
        polygon=scaled(span['poly'])
        box=bbox([v for point in polygon for v in point])
        x0,y0,x1,y1=box
        area=max((x1-x0)*(y1-y0),1e-9)
        candidates=[]
        for r in regions:
            a,b,c,d=r['bbox']
            overlap=max(0,min(x1,c)-max(x0,a))*max(0,min(y1,d)-max(y0,b))/area
            if overlap>=.5:
                candidates.append((overlap,-(c-a)*(d-b),r['region_id']))
        region=regions[max(candidates)[2]] if candidates else None
        anchor=region['bbox'] if region else box
        blocks.append(dict(text=span['text'],bbox=box,source_polygon=polygon,
            confidence=span['score'],label=region['label'] if region else 'unassigned_ocr',
            layout_region_id=region['region_id'] if region else None,
            _order=(anchor[1],anchor[0],y0,x0)))
    blocks.sort(key=lambda b:b.pop('_order'))
    page=dict(**{k:entry[k] for k in ['document_id','dataset','path','sha256','synthetic','split']},
        page=number,width=width,height=height,coordinate_units=units,coordinate_origin='top-left',
        method='pdf_extract_kit_layout_paddleocr',route='pdf_extract_kit_layout_ocr',
        blocks=blocks,text=assemble(blocks),tables=[],layout_regions=regions,
        tables_status='layout_regions_only; structure_model_requires_cuda',
        text_origin='ocr_recognized',bbox_origin='ocr_detected',
        provenance_status='source_page_linked; OCR_not_independently_verified',
        warnings=[],elapsed_seconds=saved['elapsed_seconds'],
        elapsed_scope='layout detection plus full-page OCR; excludes rendering and initialization',
        reading_order='layout regions top-to-bottom then left-to-right; OCR spans within regions; unassigned spans retained')
    if not page['text'].strip():
        page['warnings'].append('Empty OCR prediction retained for evaluation.')
    return page
