"""Train a structural page router and evaluate it with group-separated development folds."""
import csv
import hashlib
import importlib.metadata
import json
import sys
from collections import Counter,defaultdict
from datetime import datetime,timezone
from pathlib import Path

import numpy as np
from jiwer import cer,wer
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import StratifiedGroupKFold
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from scripts.evaluate_parsing import normalize
from src.parsing import chunks
from src.routing import FEATURE_NAMES,PageRouter,feature_vector


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_pages(path):
    pages=[json.loads(line) for line in path.read_text().splitlines()]
    result={(p['document_id'],p['page']):p for p in pages}
    if len(result)!=len(pages):raise ValueError('Duplicate page identity')
    return result


def export_model(pipeline,metadata):
    scaler,model=pipeline.steps[0][1],pipeline.steps[1][1]
    if model.classes_.tolist()!=[0,1]:raise ValueError('Router requires both extractor labels')
    return dict(schema_version=1,feature_names=FEATURE_NAMES,mean=scaler.mean_.tolist(),scale=scaler.scale_.tolist(),
        coefficients=model.coef_[0].tolist(),intercept=float(model.intercept_[0]),threshold=.5,
        ocr_preprocessing='baseline',dpi=300,language='eng',training=metadata)


def fit(x,y):
    model=make_pipeline(StandardScaler(),LogisticRegression(C=1.,solver='lbfgs',max_iter=1000,random_state=32))
    model.fit(x,y)
    return model


def main():
    reference_path=ROOT/'data/reference/human_review/development/references.csv'
    with reference_path.open() as stream:
        references=[r for r in csv.DictReader(stream) if r['status'] in {'provisional_review','verified'}]
    assigned=json.loads((ROOT/'data/selection/splits.json').read_text())
    by_document={d['document_id']:d for d in assigned['documents']}
    paths={mode:ROOT/f'data/processed/reference_pool/{mode}/pages.jsonl' for mode in ['native','ocr','auto']}
    pages={mode:load_pages(path) for mode,path in paths.items()}
    records=[]
    for ref in references:
        entry=by_document[ref['document_id']]
        if ref['split']!='development' or entry['split']!='development':
            raise ValueError('Router training cannot consume reserved test references')
        if digest(ROOT/entry['path'])!=entry['sha256'] or ref['source_sha256']!=entry['sha256']:
            raise ValueError('Training source hash mismatch')
        if digest(ROOT/ref['reference_path'])!=ref['reference_sha256']:
            raise ValueError('Training transcript hash mismatch')
        key=ref['document_id'],int(ref['page'])
        native,ocr,heuristic=[pages[m][key] for m in ['native','ocr','auto']]
        if any(p['sha256']!=entry['sha256'] or p['split']!='development' for p in [native,ocr,heuristic]):
            raise ValueError('Cached prediction source/partition mismatch')
        gold=normalize((ROOT/ref['reference_path']).read_text())
        native_cer=cer(gold,normalize(native['text']));ocr_cer=cer(gold,normalize(ocr['text']))
        records.append(dict(document_id=key[0],page=key[1],dataset=ref['dataset'],group_id=entry['group_id'],
            reference_status=ref['status'],native=native,ocr=ocr,heuristic=heuristic,gold=gold,
            native_cer=native_cer,ocr_cer=ocr_cer,target=int(ocr_cer<native_cer-1e-12),
            vector=feature_vector(native),forced_image=native['method']=='native_unavailable'))
    if len(records)<10:raise ValueError('Too few checked development pages')
    x=np.asarray([r['vector'] for r in records]);y=np.asarray([r['target'] for r in records])
    groups=np.asarray([r['group_id'] for r in records])
    splitter=StratifiedGroupKFold(n_splits=5,shuffle=True,random_state=32)
    folds=[];seen=set()
    for fold,(train,validation) in enumerate(splitter.split(x,y,groups),1):
        train_groups=set(groups[train]);validation_groups=set(groups[validation])
        if train_groups & validation_groups or seen & set(validation):
            raise ValueError('Cross-validation group/page leakage')
        seen.update(validation)
        if len(set(y[train]))!=2:raise ValueError('Fold training lacks both extractor classes')
        model=fit(x[train],y[train])
        exported=export_model(model,dict(scope='development cross-validation fold',fold=fold))
        router=PageRouter(exported)
        for i in validation:
            decision=router.decide(records[i]['native'])
            expected=float(model.predict_proba(x[i:i+1])[0,1])
            if not np.isclose(decision['probability_ocr'],expected,atol=1e-12,rtol=1e-12):
                raise ValueError('Exported router does not match fitted inference')
            records[i].update(decision=decision,fold=fold)
        folds.append(dict(fold=fold,training_pages=len(train),validation_pages=len(validation),
            training_groups=sorted(train_groups),validation_groups=sorted(validation_groups),
            training_label_counts=dict(Counter(str(int(v)) for v in y[train])),
            model=exported))
    if len(seen)!=len(records):raise ValueError('Some pages were not scored out of fold')
    comparisons={}
    selected_pages=[]
    details=[]
    for name in ['native','ocr','heuristic','router_oof','oracle_lower_cer']:
        grouped=defaultdict(list);pdf=[];chosen_errors=[];ocr_count=0;correct=0;all_pairs=[]
        for r in records:
            if name=='native':selected=r['native']
            elif name=='ocr':selected=r['ocr']
            elif name=='heuristic':selected=r['heuristic']
            elif name=='oracle_lower_cer':selected=r['ocr'] if r['target'] else r['native']
            else:selected=r['ocr'] if r['decision']['use_ocr'] else r['native']
            expected=r['gold'];actual=normalize(selected['text'])
            grouped[r['dataset']].append((expected,actual))
            all_pairs.append((expected,actual))
            error=cer(expected,actual);best=min(r['native_cer'],r['ocr_cer'])
            correct+=int(error<=best+1e-12);chosen_errors.append(error-best)
            ocr_count+=int(selected['method']=='tesseract')
            if not r['forced_image']:pdf.append(dict(correct=error<=best+1e-12,ocr=selected['method']=='tesseract',
                                                       expected=expected,actual=actual))
            if name=='router_oof':
                page=dict(selected,route='logistic_regression_development_oof',group_id=r['group_id'],
                          routing=dict(r['decision'],development_fold=r['fold']))
                selected_pages.append(page)
                details.append(dict(document_id=r['document_id'],page=r['page'],dataset=r['dataset'],group_id=r['group_id'],
                    fold=r['fold'],native_cer=r['native_cer'],ocr_cer=r['ocr_cer'],selected_cer=error,
                    chosen_extractor=selected['method'],probability_ocr=r['decision']['probability_ocr'],
                    forced_image=r['forced_image'],routing_correct=error<=best+1e-12,cer_regret=error-best))
        comparisons[name]=dict(by_dataset={ds:dict(pages=len(pairs),corpus_cer=cer([a for a,b in pairs],[b for a,b in pairs]),
            corpus_wer=wer([a for a,b in pairs],[b for a,b in pairs])) for ds,pairs in grouped.items()},
            corpus_cer=cer([a for a,b in all_pairs],[b for a,b in all_pairs]),
            corpus_wer=wer([a for a,b in all_pairs],[b for a,b in all_pairs]),
            routing_accuracy=correct/len(records),pdf_routing_accuracy=sum(p['correct'] for p in pdf)/len(pdf),
            mean_page_cer_regret=float(np.mean(chosen_errors)),ocr_pages=ocr_count,
            forced_image_pages=sum(r['forced_image'] for r in records) if name!='native' else 0,
            pdf_ocr_pages=sum(p['ocr'] for p in pdf),scored_pdf_pages=len(pdf))
    final=fit(x,y)
    training=dict(scope='All checked development references; final model fit after cross-validation',pages=len(records),
        groups=len(set(groups)),reference_statuses=dict(Counter(r['reference_status'] for r in records)),
        reference_csv_sha256=digest(reference_path),split_manifest_sha256=digest(ROOT/'data/selection/splits.json'),
        label='OCR=1 if normalized OCR CER is strictly lower than native CER; ties prefer native',
        parameters=dict(C=1.,solver='lbfgs',max_iter=1000,random_state=32),
        versions={n:importlib.metadata.version(n) for n in ['scikit-learn','numpy','jiwer']})
    model=export_model(final,training)
    final_router=PageRouter(model)
    if not np.allclose([final_router.decide(r['native'])['probability_ocr'] for r in records],
                       final.predict_proba(x)[:,1],atol=1e-12,rtol=1e-12):
        raise ValueError('Final JSON model differs from fitted probabilities')
    model_path=ROOT/'config/page_router.json'
    model_text=json.dumps(model,indent=2)+'\n'
    protocol_path=ROOT/'data/selection/evaluation_protocol.json'
    if protocol_path.exists():
        protocol=json.loads(protocol_path.read_text())
        if hashlib.sha256(model_text.encode()).hexdigest()!=protocol['files_sha256']['config/page_router.json']:
            raise ValueError('Training would replace the frozen final model; preserve it and define a new experiment instead')
    model_path.write_text(model_text)
    directory=ROOT/'data/processed/router_cv/auto';directory.mkdir(parents=True,exist_ok=True)
    (directory/'pages.jsonl').write_text(''.join(json.dumps(p,ensure_ascii=False)+'\n' for p in selected_pages))
    (directory/'chunks.jsonl').write_text(''.join(json.dumps(c,ensure_ascii=False)+'\n' for p in selected_pages for c in chunks(p)))
    report=dict(generated_at_utc=datetime.now(timezone.utc).isoformat(),scope='Five-fold grouped development cross-validation',
        reference_pages=len(records),groups=len(set(groups)),label_counts=dict(Counter(str(int(v)) for v in y)),
        feature_names=FEATURE_NAMES,folds=folds,comparisons=comparisons,per_page=details,
        final_model_path=str(model_path.relative_to(ROOT)),final_model_sha256=digest(model_path),
        inputs_sha256={str(p.relative_to(ROOT)):digest(p) for p in [reference_path,ROOT/'data/selection/splits.json',
            ROOT/'scripts/train_router.py',ROOT/'src/routing.py',*paths.values()]},
        limitations=['Development cross-validation is not final reserved-test performance.',
            'References are source-checked provisional drafts; one ambiguous handwriting page remains excluded.',
            'Templates are shared across groups; only related-record groups are separated.',
            'Image inputs require OCR structurally; PDF routing accuracy is reported separately to avoid inflating learned-decision results.',
            'Training scan examples are image files, not scanned PDFs; native-text-free PDF behavior is not validated by this pool.',
            'The oracle is an evaluation lower bound and cannot be used for routing at inference.',
            'A final model fitted on all development pages is provided; its training-fit predictions are not the cross-validation scores.',
            'OCR preprocessing remains the fixed baseline; this experiment does not combine parser/preprocessing model selection.',
            'Routing scores are classifier outputs, not probabilities of factual correctness.',
            'Cached extractor times are descriptive and do not constitute a controlled end-to-end speed benchmark.'])
    (ROOT/'reports/router_evaluation.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps({name:dict(corpus_cer=data['corpus_cer'],routing_accuracy=data['routing_accuracy'],
        pdf_routing_accuracy=data['pdf_routing_accuracy'],ocr_pages=data['ocr_pages']) for name,data in comparisons.items()},indent=2))


if __name__=='__main__':
    main()
