"""Exercise native, raster-only and mixed PDFs through the standard command with real OCR."""
import hashlib
import json
import subprocess
import sys
from pathlib import Path

from PIL import Image,ImageDraw,ImageFont
from pypdf import PdfWriter
from pypdf.generic import ArrayObject,DecodedStreamObject,DictionaryObject,NameObject

ROOT=Path(__file__).resolve().parents[1]


def digest(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def add_native_text(writer,page,text,y):
    resources=page.get('/Resources',DictionaryObject()).get_object()
    fonts=resources.get('/Font',DictionaryObject()).get_object()
    font=DictionaryObject({NameObject('/Type'):NameObject('/Font'),NameObject('/Subtype'):NameObject('/Type1'),
        NameObject('/BaseFont'):NameObject('/Helvetica')})
    fonts[NameObject('/FCheck')]=writer._add_object(font);resources[NameObject('/Font')]=fonts
    page[NameObject('/Resources')]=resources
    stream=DecodedStreamObject();stream.set_data(f'BT /FCheck 10 Tf 15 {y} Td ({text}) Tj ET'.encode())
    contents=page.raw_get('/Contents') if '/Contents' in page else ArrayObject()
    contents=contents if isinstance(contents,ArrayObject) else ArrayObject([contents])
    contents.append(writer._add_object(stream));page[NameObject('/Contents')]=contents


def create_fixture(directory):
    directory=Path(directory);directory.mkdir(parents=True,exist_ok=True)
    image=Image.new('RGB',(1800,2400),'white');draw=ImageDraw.Draw(image);font=ImageFont.load_default(size=62)
    for y,text in zip([400,560,720,880],['INSURANCE SOURCE CHECK','Claim C-4242','Policy MOT-0000042','Premium USD 125.00']):
        draw.text((150,y),text,fill='black',font=font)
    raster=directory/'raster.pdf';image.save(raster,resolution=300);image.close()
    writer=PdfWriter();native=writer.add_blank_page(432,576)
    add_native_text(writer,native,'Native policy MOT-0000042 with premium USD 125.00 and a recorded claim.',520)
    writer.append(raster);writer.append(raster)
    mixed=writer.pages[2];height=float(mixed.mediabox.top)
    mixed.mediabox.top=height+36;mixed.cropbox.top=height+36
    add_native_text(writer,mixed,'Mixed PDF routing check: development fixture source.',height+10)
    path=directory/'three-input-types.pdf'
    with path.open('wb') as stream:writer.write(stream)
    entry=dict(document_id='project-routing-fixture',dataset='fixture',path=str(path.resolve()),
        sha256=digest(path),synthetic=True,split='development')
    selection=directory/'selection.json';selection.write_text(json.dumps(dict(documents=[entry]),indent=2)+'\n')
    return selection


def run_check(directory):
    directory=Path(directory);selection=create_fixture(directory);output=directory/'parsed'
    completed=subprocess.run([sys.executable,str(ROOT/'scripts/parse_project.py'),
        '--selection',str(selection),'--output-root',str(output)],capture_output=True,text=True)
    if completed.returncode:raise RuntimeError(completed.stderr or completed.stdout)
    pages=list(map(json.loads,(output/'auto/pages.jsonl').read_text().splitlines()))
    if len(pages)!=3 or [p['method'] for p in pages]!=['pdfplumber','tesseract','tesseract']:
        raise AssertionError('Standard command did not preserve native/scanned/mixed routing')
    for page in pages[1:]:
        if 'C-4242' not in page['text'] or 'MOT-0000042' not in page['text']:
            raise AssertionError('Real OCR lost the scanned source identifiers')
    for page in pages:
        for block in page['blocks']:
            if page['text'][block['start']:block['end']]!=block['text']:raise AssertionError('Evidence offset mismatch')
    return pages,selection,output


def main():
    pages,selection,output=run_check(ROOT/'data/processed/project_entrypoint_check')
    report=dict(scope='Real-OCR regression check of the standard learned-router entry point',
        inputs=['native PDF','image-only PDF','mixed native-header and scanned-body PDF'],
        passed=True,pages=[dict(page=p['page'],extractor=p['method'],route=p['route'],
            image_coverage=p.get('features',{}).get('image_coverage'),
            probability_ocr=p['routing']['probability_ocr'],source_identifiers_present='MOT-0000042' in p['text']) for p in pages],
        inputs_sha256={str(p.relative_to(ROOT)):digest(p) for p in [Path(__file__),ROOT/'scripts/parse_project.py',
            ROOT/'scripts/parse_documents.py',ROOT/'src/parsing.py',ROOT/'config/page_router.json',selection,
            selection.parent/'three-input-types.pdf',output/'auto/pages.jsonl']},
        limitations=['Generated development fixtures verify execution and regression behavior, not population accuracy.',
            'The original baseline command and frozen test protocol remain unchanged.',
            'This standard command explicitly enables the existing frozen learned router; it does not retrain or retune it.'])
    (ROOT/'reports/project_entrypoint.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(report['pages'],indent=2))


if __name__=='__main__':main()
