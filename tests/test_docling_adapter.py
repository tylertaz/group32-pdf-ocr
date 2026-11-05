"""Exercise source provenance and table serialization without downloading models."""
import unittest
from src.docling_adapter import adapt_document


class DoclingAdapterTests(unittest.TestCase):
    def fixture(self):
        bbox=dict(l=10,t=90,r=90,b=80,coord_origin='BOTTOMLEFT')
        return dict(pages={'1':{'size':{'width':100,'height':100}}},
            texts=[dict(label='text',text='Policy 42',prov=[dict(page_no=1,bbox=bbox)]),
                   dict(label='page_header',text='HEADER',prov=[dict(page_no=1,bbox=bbox)]),
                   dict(label='page_footer',text='FOOTER',prov=[dict(page_no=1,bbox=bbox)])],
            tables=[dict(label='table',prov=[dict(page_no=1,bbox=bbox)],
                data=dict(num_rows=2,num_cols=2,table_cells=[
                    dict(start_row_offset_idx=0,start_col_offset_idx=0,text='Amount',col_span=2),
                    dict(start_row_offset_idx=1,start_col_offset_idx=0,text='Premium'),
                    dict(start_row_offset_idx=1,start_col_offset_idx=1,text='€25')]))])

    def entry(self):
        return dict(document_id='fixture',dataset='fixture',path='fixture.png',sha256='fixture',
                    synthetic=True,split='development')

    def test_reading_order_offsets_merged_cells_and_coordinate_scaling(self):
        pages=adapt_document(self.fixture(),['#/texts/0','#/tables/0','#/texts/2','#/texts/1','#/texts/0'],
                             self.entry(),{1:(200,300,'px')},2.)
        page=pages[0]
        self.assertEqual(page['text'],'HEADER\nPolicy 42\nAmount\nPremium €25\nFOOTER')
        self.assertEqual(page['blocks'][1]['bbox'],[20,30,180,60])
        self.assertEqual(page['tables'][0]['cells'],[['Amount',''],['Premium','€25']])
        self.assertEqual(page['text'].count('Amount'),1)
        for block in page['blocks']:
            self.assertEqual(page['text'][block['start']:block['end']],block['text'])

    def test_untraceable_text_fails_instead_of_inventing_a_page(self):
        document=self.fixture()
        document['texts'][0]['prov']=[]
        with self.assertRaisesRegex(ValueError,'lacks page provenance'):
            adapt_document(document,['#/texts/0'],self.entry(),{1:(100,100,'pt')},0.)

    def test_merged_multipage_items_require_explicit_handling(self):
        document=self.fixture()
        prov=document['tables'][0]['prov'][0]
        document['tables'][0]['prov']=[dict(prov),dict(prov,page_no=2)]
        with self.assertRaisesRegex(ValueError,'explicit page splitting'):
            adapt_document(document,['#/tables/0'],self.entry(),{1:(100,100,'pt')},0.)

    def test_multiple_spans_on_one_page_are_unioned_without_duplicating_text(self):
        document=self.fixture()
        document['texts'][0]['prov'].append(dict(page_no=1,
            bbox=dict(l=20,t=60,r=95,b=50,coord_origin='BOTTOMLEFT')))
        page=adapt_document(document,['#/texts/0'],self.entry(),{1:(100,100,'pt')},0.)[0]
        self.assertEqual(page['text'],'Policy 42')
        self.assertEqual(page['blocks'][0]['bbox'],[10,10,95,50])


if __name__=='__main__':
    unittest.main()
