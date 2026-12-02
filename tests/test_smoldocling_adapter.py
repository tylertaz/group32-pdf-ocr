import unittest
from src.smoldocling_adapter import adapt_page
from src.parsing import chunks


class SmolDoclingAdapterTests(unittest.TestCase):
    def saved(self,text='Generated €25',truncated=False):
        return dict(document={'pages':{'1':{'size':{'width':100,'height':100}}},
            'texts':[dict(label='text',text=text,prov=[dict(page_no=1,bbox=dict(l=10,t=10,r=90,b=20,coord_origin='TOPLEFT'))])]},
            ordered_refs=['#/texts/0'],elapsed_seconds=1.,generation=dict(tokens=10,truncated=truncated))

    def entry(self):
        return dict(document_id='fixture',dataset='fixture',path='fixture.pdf',sha256='fixture',
                    synthetic=True,split='development')

    def test_page_mapping_does_not_claim_generated_text_is_verified(self):
        page=adapt_page(self.saved(),self.entry(),4,(200,300,'pt'))
        self.assertEqual(page['page'],4)
        self.assertEqual(page['text_origin'],'model_generated')
        self.assertEqual(page['bbox_origin'],'model_predicted')
        self.assertIn('not_independently_verified',page['provenance_status'])
        self.assertEqual(page['blocks'][0]['bbox'],[20,30,180,60])
        self.assertIsNone(page['blocks'][0]['confidence'])
        chunk=next(chunks(page))
        self.assertEqual(chunk['text_origin'],'model_generated')
        self.assertIn('not_independently_verified',chunk['provenance_status'])

    def test_truncated_and_empty_results_still_produce_a_page_for_scoring(self):
        page=adapt_page(self.saved(text='',truncated=True),self.entry(),2,(100,100,'px'))
        self.assertEqual(page['text'],'')
        self.assertEqual(page['page'],2)
        self.assertEqual(len(page['warnings']),2)


if __name__=='__main__':
    unittest.main()
