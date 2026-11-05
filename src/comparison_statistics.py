"""Paired source-group bootstrap intervals and multiplicity-adjusted comparisons."""
import itertools
import warnings

import numpy as np
from jiwer import process_characters,process_words
from scipy.stats import wilcoxon


def holm_adjust(pvalues):
    if any(not 0<=p<=1 for p in pvalues):raise ValueError('Invalid p-value')
    ordered=sorted(range(len(pvalues)),key=lambda i:pvalues[i]);adjusted=[0.]*len(pvalues);previous=0.
    for rank,index in enumerate(ordered):
        previous=max(previous,min(1.,pvalues[index]*(len(pvalues)-rank)))
        adjusted[index]=previous
    return adjusted


def compare_grouped(records,methods,normalize,*,samples=5000,seed=32):
    """All methods see the same pages; resample whole groups with shared indices."""
    if not records or samples<100:raise ValueError('Empty reference set or insufficient bootstrap samples')
    keys=[(r['document_id'],int(r['page'])) for r in records]
    if len(set(keys))!=len(keys):raise ValueError('Duplicate source reference page')
    if len({r['split'] for r in records})!=1:raise ValueError('Do not pool development and test references')
    groups=sorted({r['group_id'] for r in records});index={g:i for i,g in enumerate(groups)}
    denominators=np.zeros((len(groups),2),dtype=float)
    errors={m:np.zeros((len(groups),2),dtype=float) for m in methods}
    for ref,key in zip(records,keys):
        gold=normalize(ref['text']);group=index[ref['group_id']]
        if not gold:raise ValueError('Empty gold reference')
        denominators[group]+=[len(gold),len(gold.split())]
        for method,predictions in methods.items():
            if key not in predictions:raise ValueError('Method is missing a scored source page: '+method)
            page=predictions[key]
            if page.get('split')!=ref['split']:raise ValueError('Prediction/reference split mismatch')
            if page.get('group_id',ref['group_id'])!=ref['group_id']:raise ValueError('Prediction/reference group mismatch')
            predicted=normalize(page['text']);chars=process_characters(gold,predicted);words=process_words(gold,predicted)
            errors[method][group]+=[chars.substitutions+chars.deletions+chars.insertions,
                                   words.substitutions+words.deletions+words.insertions]
    rng=np.random.default_rng(seed);draws=rng.integers(0,len(groups),size=(samples,len(groups)))
    boot_denominators=denominators[draws].sum(axis=1)
    if np.any(boot_denominators<=0):raise ValueError('Invalid bootstrap reference denominator')
    rates={m:e.sum(axis=0)/denominators.sum(axis=0) for m,e in errors.items()}
    bootstrap={m:e[draws].sum(axis=1)/boot_denominators for m,e in errors.items()}
    summaries={}
    for method in methods:
        summaries[method]={metric:dict(estimate=float(rates[method][i]),
            ci95=np.quantile(bootstrap[method][:,i],[.025,.975]).tolist())
            for i,metric in enumerate(['cer','wer'])}
    comparisons=[]
    for a,b in itertools.combinations(methods,2):
        result=dict(a=a,b=b,delta_definition='b minus a; negative favors b')
        for i,metric in enumerate(['cer','wer']):
            differences=(errors[b][:,i]-errors[a][:,i])/denominators[:,i]
            nonzero=int(np.count_nonzero(np.abs(differences)>1e-12));notices=[]
            if nonzero:
                with warnings.catch_warnings(record=True) as caught:
                    warnings.simplefilter('always')
                    test=wilcoxon(differences,zero_method='wilcox',alternative='two-sided',method='auto')
                pvalue=float(test.pvalue);statistic=float(test.statistic)
                notices=[str(w.message) for w in caught]
            else:pvalue=1.;statistic=0.
            result[metric]=dict(corpus_delta=float(rates[b][i]-rates[a][i]),
                paired_cluster_bootstrap_ci95=np.quantile(bootstrap[b][:,i]-bootstrap[a][:,i],[.025,.975]).tolist(),
                median_group_delta=float(np.median(differences)),nonzero_groups=nonzero,
                group_deltas={g:float(d) for g,d in zip(groups,differences)},
                wilcoxon_statistic=statistic,wilcoxon_p=pvalue,wilcoxon_warnings=notices)
        comparisons.append(result)
    for metric in ['cer','wer']:
        adjusted=holm_adjust([c[metric]['wilcoxon_p'] for c in comparisons])
        for c,p in zip(comparisons,adjusted):
            c[metric].update(wilcoxon_p_holm=p,reject_after_holm_at_05=p<.05)
    return dict(reference_pages=len(records),source_groups=len(groups),split=records[0]['split'],
        bootstrap_samples=samples,seed=seed,bootstrap_unit='whole related-record source group',
        interval_estimand='Corpus error rate weighted by reference characters/words',
        signed_rank_estimand='Paired differences between equally weighted source-group error rates',
        correction='Holm within this family, separately for CER and WER; all method pairs included',
        methods=summaries,paired_comparisons=comparisons)
