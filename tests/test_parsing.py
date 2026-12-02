"""Check evidence offsets, routing and PDF/image behavior using generated fixtures."""
import hashlib
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from PIL import Image
from pypdf import PdfWriter
from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

from src.parsing import assemble, chunks, parse_document
from src.routing import FEATURE_NAMES,PageRouter


class ParsingTests(unittest.TestCase):
    def test_unicode_offsets_survive_chunking(self):
        blocks = [{'text': 'Premium €25. Café coverage. '*20}, {'text': 'Second line: policy 42.'}]
        text = assemble(blocks)
        for block in blocks:
            self.assertEqual(text[block['start']:block['end']], block['text'])
        page = dict(text=text, document_id='unicode', dataset='fixture', path='fixture.pdf',
                    page=3, method='pdfplumber', split='development', synthetic=True)
        result = list(chunks(page, max_tokens=32))
        self.assertEqual(''.join(c['text'] for c in result), text)
        self.assertTrue(all(c['token_count'] <= 32 for c in result))
        for chunk in result:
            self.assertEqual(text[chunk['start']:chunk['end']], chunk['text'])
            self.assertEqual(chunk['page'], 3)

    def test_blank_pdf_routes_to_ocr_but_text_pdf_stays_native(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            writer = PdfWriter()
            writer.add_blank_page(300, 400)
            page = writer.add_blank_page(300, 400)
            font = DictionaryObject({NameObject('/Type'): NameObject('/Font'),
                                     NameObject('/Subtype'): NameObject('/Type1'),
                                     NameObject('/BaseFont'): NameObject('/Helvetica')})
            page[NameObject('/Resources')] = DictionaryObject({NameObject('/Font'): DictionaryObject({NameObject('/F1'): font})})
            stream = DecodedStreamObject()
            stream.set_data(b'BT /F1 12 Tf 20 350 Td (Policy reference number 42. Premium is 25 dollars.) Tj ET')
            page[NameObject('/Contents')] = writer._add_object(stream)
            with (root/'fixture.pdf').open('wb') as file:
                writer.write(file)
            entry = dict(document_id='fixture', dataset='fixture', path='fixture.pdf',
                         sha256=hashlib.sha256((root/'fixture.pdf').read_bytes()).hexdigest(),
                         synthetic=True, split='development')
            fake = dict(text='OCR fixture', blocks=[], tables=[], method='tesseract',
                        tables_status='not_extracted', elapsed_seconds=0.)
            with patch('src.parsing.ocr_page', return_value=fake) as ocr:
                pages = list(parse_document(entry, root))
            self.assertEqual(ocr.call_count, 1)
            self.assertEqual([p['method'] for p in pages], ['tesseract', 'pdfplumber'])
            self.assertIn('number 42', pages[1]['text'])
            self.assertEqual([p['page'] for p in pages], [1, 2])
            router=PageRouter(dict(schema_version=1,feature_names=FEATURE_NAMES,
                mean=[0.]*4,scale=[1.]*4,coefficients=[0.]*4,intercept=100.,threshold=.5))
            with patch('src.parsing.ocr_page',return_value=fake) as ocr:
                learned=list(parse_document(entry,root,router=router))
            self.assertEqual(ocr.call_count,2)
            self.assertTrue(all(p['route']=='logistic_regression' for p in learned))
            self.assertTrue(all(p['routing']['use_ocr'] for p in learned))

    def test_source_hash_change_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            Image.new('RGB', (20, 20), 'white').save(root/'fixture.png')
            with self.assertRaisesRegex(ValueError, 'Source changed'):
                list(parse_document(dict(path='fixture.png', sha256='invalid'), root))


if __name__ == '__main__':
    unittest.main()
