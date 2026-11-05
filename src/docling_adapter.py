"""Translate Docling JSON into the common page schema without Markdown syntax."""
from src.parsing import assemble


def source_box(box, page_height, scale_x=1., scale_y=1.):
    if box.get('coord_origin','TOPLEFT') == 'BOTTOMLEFT':
        top, bottom = page_height-box['t'], page_height-box['b']
    else:
        top, bottom = box['t'], box['b']
    return [box['l']*scale_x, min(top,bottom)*scale_y,
            box['r']*scale_x, max(top,bottom)*scale_y]


def resolve(document, reference):
    result = document
    for key in reference.removeprefix('#/').split('/'):
        result = result[int(key)] if isinstance(result,list) else result[key]
    return result


def adapt_document(document, ordered_refs, entry, source_dimensions, elapsed_seconds):
    pages = {}
    doc_pages = document['pages']
    if len(doc_pages) != len(source_dimensions):
        raise ValueError('Docling page count differs from source page count')
    for number, dimensions in source_dimensions.items():
        source_width, source_height, units = dimensions
        pages[number] = dict(document_id=entry['document_id'], dataset=entry['dataset'],
            path=entry['path'], sha256=entry['sha256'], synthetic=entry['synthetic'],split=entry['split'],
            page=number,width=source_width,height=source_height,coordinate_units=units,
            coordinate_origin='top-left',route='docling_standard_pipeline',method='docling_tesseract',
            blocks=[],tables=[],tables_status='docling_structure_model',warnings=[],
            elapsed_seconds=elapsed_seconds/len(source_dimensions),
            elapsed_scope='document conversion wall time amortized by source page count')
    seen = set()
    for reference in ordered_refs:
        if reference in seen:
            continue
        seen.add(reference)
        item = resolve(document,reference)
        if item.get('content_layer') == 'invisible':
            continue
        label = item.get('label','unknown')
        if reference.startswith('#/tables/'):
            data = item['data']
            grid = [['' for _ in range(data['num_cols'])] for _ in range(data['num_rows'])]
            for cell in data.get('table_cells',[]):
                row,col = cell['start_row_offset_idx'],cell['start_col_offset_idx']
                if not (0<=row<len(grid) and 0<=col<len(grid[row])):
                    raise ValueError('Invalid table cell coordinates')
                grid[row][col] = cell.get('text','')
            text = '\n'.join(' '.join(cell for cell in row if cell) for row in grid)
        else:
            text = item.get('text','')
            if label=='list_item' and item.get('marker') and not text.startswith(item['marker']):
                text = item['marker']+' '+text
        if not text:
            continue
        provenance = item.get('prov',[])
        if not provenance:
            raise ValueError(f'Text item lacks page provenance: {reference}')
        if len({p['page_no'] for p in provenance}) != 1:
            # Do not assign a whole merged table/text item to arbitrary pages.
            raise ValueError(f'Multi-span item needs explicit page splitting: {reference}')
        prov = provenance[0]
        number = prov['page_no']
        source_width,source_height,_ = source_dimensions[number]
        dimensions = doc_pages[str(number)]['size']
        sx,sy = source_width/dimensions['width'],source_height/dimensions['height']
        boxes = [source_box(p['bbox'],dimensions['height'],sx,sy) for p in provenance]
        bbox = [min(b[0] for b in boxes),min(b[1] for b in boxes),
                max(b[2] for b in boxes),max(b[3] for b in boxes)]
        bbox=[max(0,min(source_width,bbox[0])),max(0,min(source_height,bbox[1])),
              max(0,min(source_width,bbox[2])),max(0,min(source_height,bbox[3]))]
        block = dict(text=text,bbox=bbox,confidence=None,label=label,docling_ref=reference)
        pages[number]['blocks'].append(block)
        if reference.startswith('#/tables/'):
            cell_metadata = []
            for cell in data.get('table_cells',[]):
                converted = dict(cell)
                if cell.get('bbox'):
                    converted['bbox'] = source_box(cell['bbox'],dimensions['height'],sx,sy)
                cell_metadata.append(converted)
            pages[number]['tables'].append(dict(bbox=bbox,cells=grid,cell_metadata=cell_metadata,
                                                docling_ref=reference))
    for number,page in pages.items():
        # Keep Docling's body reading order, with detected page headers/footers
        # positioned outside it. This policy is fixed for every document.
        headers = [b for b in page['blocks'] if b['label']=='page_header']
        footers = [b for b in page['blocks'] if b['label']=='page_footer']
        body = [b for b in page['blocks'] if b['label'] not in {'page_header','page_footer'}]
        page['blocks'] = sorted(headers,key=lambda b:b['bbox'][1])+body+sorted(footers,key=lambda b:b['bbox'][1])
        page['text'] = assemble(page['blocks'])
    return list(pages.values())
