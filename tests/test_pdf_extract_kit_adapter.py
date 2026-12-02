import unittest
from src.pdf_extract_kit_adapter import adapt_page
from src.parsing import chunks


def region(x0,y0,x1,y1,label='plain text'):
    return dict(poly=[x0,y0,x1,y0,x1,y1,x0,y1],category_type=label,score=.9)


def span(x0,y0,x1,y1,text):
    return dict(poly=[x0,y0,x1,y0,x1,y1,x0,y1],text=text,score=.8)


class PdfExtractKitAdapterTests(unittest.TestCase):
    def adapt(self,layout,ocr):
        return adapt_page(dict(layout=layout,ocr=ocr,image_size=[1000,1000],elapsed_seconds=1.),
            dict(document_id='fixture',dataset='fixture',path='fixture.pdf',sha256='fixture',synthetic=True,split='development'),
            4,(200,300,'pt'))

    def test_columns_keep_regions_together_and_unassigned_text_is_retained(self):
        page=self.adapt([region(0,0,400,800),region(600,0,1000,800)],
            [span(610,20,990,40,'right top'),span(10,60,390,80,'left bottom'),
             span(10,20,390,40,'left top'),span(10,900,390,920,'unassigned footer')])
        self.assertEqual(page['page'],4)
        self.assertEqual([b['text'] for b in page['blocks']],
                         ['left top','left bottom','right top','unassigned footer'])
        self.assertEqual(page['blocks'][0]['bbox'],[2,6,78,12])
        self.assertIsNone(page['blocks'][-1]['layout_region_id'])
        for b in page['blocks']:
            self.assertEqual(page['text'][b['start']:b['end']],b['text'])
        chunk=next(chunks(page))
        self.assertEqual(chunk['text_origin'],'ocr_recognized')
        self.assertIn('not_independently_verified',chunk['provenance_status'])

    def test_detected_table_does_not_become_invented_cells_or_duplicate_text(self):
        page=self.adapt([region(0,0,900,900,'table')],[span(10,20,500,40,'Premium €25')])
        self.assertEqual(page['tables'],[])
        self.assertEqual(page['layout_regions'][0]['label'],'table')
        self.assertEqual(page['text'],'Premium €25')
        self.assertEqual(page['blocks'][0]['label'],'table')

    def test_empty_page_is_kept_with_warning(self):
        page=self.adapt([],[])
        self.assertEqual(page['text'],'')
        self.assertEqual(page['blocks'],[])
        self.assertEqual(len(page['warnings']),1)


if __name__=='__main__':
    unittest.main()
