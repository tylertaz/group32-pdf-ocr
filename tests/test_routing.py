import json
import math
import tempfile
import unittest
from pathlib import Path
import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from scripts.train_router import export_model
from src.routing import FEATURE_NAMES,PageRouter,feature_vector


def model(intercept=0.):
    return dict(schema_version=1,feature_names=FEATURE_NAMES,mean=[0.]*4,scale=[1.]*4,
                coefficients=[0.]*4,intercept=intercept,threshold=.5)


def page(chars=100,density=.002,coverage=.1,count=1):
    return dict(method='pdfplumber',features=dict(text_chars=chars,text_density=density,
        image_coverage=coverage,image_count=count))


class RouterTests(unittest.TestCase):
    def test_features_ignore_text_identifiers_and_answers(self):
        original=page();other=dict(original,text='Unrelated private text',document_id='other',
                                   dataset='other',reference='Different answer',target=1)
        self.assertEqual(feature_vector(original),feature_vector(other))
        self.assertAlmostEqual(feature_vector(original)[0],math.log1p(100))
        self.assertEqual(feature_vector(dict(method='native_unavailable')),[0.,0.,1.,math.log(2)])

    def test_exported_json_probabilities_match_fitted_pipeline(self):
        examples=[page(0,0,1),page(12,.0001,.8),page(1000,.005,0),page(500,.003,.05)]
        x=np.asarray([feature_vector(p) for p in examples]);y=np.asarray([1,1,0,0])
        pipeline=make_pipeline(StandardScaler(),LogisticRegression(C=1.,max_iter=1000)).fit(x,y)
        exported=export_model(pipeline,dict(scope='test fixture'))
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'model.json';path.write_text(json.dumps(exported))
            router=PageRouter.load(path)
            np.testing.assert_allclose([router.decide(p)['probability_ocr'] for p in examples],
                                       pipeline.predict_proba(x)[:,1],rtol=1e-12,atol=1e-12)

    def test_image_files_always_require_ocr_and_extreme_logits_are_stable(self):
        router=PageRouter(model(-1000.))
        result=router.decide(dict(method='native_unavailable'))
        self.assertTrue(result['use_ocr']);self.assertEqual(result['probability_ocr'],0.)
        self.assertEqual(result['forced_reason'],'image_input_has_no_native_parser')
        self.assertEqual(PageRouter(model(1000.)).decide(page())['probability_ocr'],1.)

    def test_malformed_models_or_missing_features_fail_explicitly(self):
        with self.assertRaises(ValueError):PageRouter(dict(model(),scale=[0.]*4))
        with self.assertRaises(ValueError):feature_vector(dict(method='pdfplumber'))
        with self.assertRaises(ValueError):feature_vector(page(coverage=1.1))
        with self.assertRaises(ValueError):feature_vector(page(chars=-1))


if __name__=='__main__':
    unittest.main()
