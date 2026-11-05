import json
import shutil
import tempfile
import unittest
from pathlib import Path

from scripts.check_project_entrypoint import run_check


@unittest.skipUnless(shutil.which('tesseract'),'Tesseract is required for the real-OCR regression check')
class ProjectEntrypointTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.folder=tempfile.TemporaryDirectory()
        cls.pages,_,cls.output=run_check(Path(cls.folder.name))

    @classmethod
    def tearDownClass(cls):cls.folder.cleanup()

    def test_default_command_routes_three_pdf_types(self):
        self.assertEqual([p['method'] for p in self.pages],['pdfplumber','tesseract','tesseract'])
        self.assertTrue(all(p['route']=='logistic_regression' for p in self.pages))

    def test_mixed_pdf_retains_scanned_body_identifiers(self):
        page=self.pages[2]
        self.assertGreater(page['features']['text_chars'],20)
        self.assertIn('C-4242',page['text']);self.assertIn('MOT-0000042',page['text'])

    def test_chunks_preserve_extracted_evidence(self):
        chunks=list(map(json.loads,(self.output/'auto/chunks.jsonl').read_text().splitlines()))
        for c in chunks:
            page=self.pages[c['page']-1]
            self.assertEqual(c['text'],page['text'][c['start']:c['end']])
            self.assertLessEqual(c['token_count'],800)


if __name__=='__main__':unittest.main()
