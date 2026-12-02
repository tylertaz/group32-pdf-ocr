"""Page routing from structural features; no reference text is read at inference."""
import hashlib
import json
import math
from pathlib import Path

FEATURE_NAMES=['log_text_chars','log_text_density_per_million','image_coverage','log_image_count']


def feature_vector(page):
    features=page.get('features')
    if features is None:
        if page.get('method')!='native_unavailable':
            raise ValueError('Native page features are missing')
        features=dict(text_chars=0,text_density=0.,image_count=1,image_coverage=1.)
    chars=float(features['text_chars']);density=float(features['text_density'])
    count=float(features['image_count']);coverage=float(features['image_coverage'])
    if not all(math.isfinite(x) for x in [chars,density,count,coverage]) or min(chars,density,count,coverage)<0 or coverage>1:
        raise ValueError('Invalid structural page features')
    return [math.log1p(chars),math.log1p(density*1_000_000),coverage,math.log1p(count)]


class PageRouter:
    def __init__(self,model,model_sha256=None):
        if model.get('feature_names')!=FEATURE_NAMES or model.get('schema_version')!=1:
            raise ValueError('Unsupported router model schema')
        for key in ['mean','scale','coefficients']:
            values=model[key]
            if len(values)!=len(FEATURE_NAMES) or not all(math.isfinite(float(v)) for v in values):
                raise ValueError('Invalid router coefficients/scaler')
        if min(model['scale'])<=0 or not math.isfinite(model['intercept']):
            raise ValueError('Invalid router scaling/intercept')
        if not 0<model['threshold']<1:
            raise ValueError('Invalid routing threshold')
        self.model=model
        self.sha256=model_sha256 or hashlib.sha256(json.dumps(model,sort_keys=True).encode()).hexdigest()

    @classmethod
    def load(cls,path):
        data=Path(path).read_bytes()
        return cls(json.loads(data),hashlib.sha256(data).hexdigest())

    def decide(self,page):
        vector=feature_vector(page)
        linear=self.model['intercept']+sum(c*(x-m)/s for x,m,s,c in
            zip(vector,self.model['mean'],self.model['scale'],self.model['coefficients']))
        if linear>=0:
            probability=1/(1+math.exp(-linear))
        else:
            exponential=math.exp(linear);probability=exponential/(1+exponential)
        image_only=page.get('method')=='native_unavailable'
        return dict(use_ocr=image_only or probability>=self.model['threshold'],
            probability_ocr=probability,threshold=self.model['threshold'],model_sha256=self.sha256,
            forced_reason='image_input_has_no_native_parser' if image_only else None,
            features=dict(zip(FEATURE_NAMES,vector)))
