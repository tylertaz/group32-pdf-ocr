"""Entity and triplet metrics, per dataset and split, with grouped bootstrap CIs
and paired Wilcoxon / Holm comparisons (same protocol as Phase 1:
5,000 resamples of whole group_ids, seed 32, identical draws for every method).
"""
import collections
import itertools
import warnings

import numpy as np
from scipy.stats import wilcoxon

from src.comparison_statistics import holm_adjust  # Aarav's implementation, unmodified

from . import ontology as ont
from .align import entity_sets, gold_by_chunk, match_counts, relaxed_key

SAMPLES, SEED = 5000, 32


def prf(tp, fp, fn):
    p = tp / (tp + fp) if tp + fp else 0.0
    r = tp / (tp + fn) if tp + fn else 0.0
    f = 2 * p * r / (p + r) if p + r else 0.0
    return {'precision': round(p, 4), 'recall': round(r, 4), 'f1': round(f, 4), 'tp': tp, 'fp': fp, 'fn': fn}


def _supported(preds):
    """Only predictions whose evidence span contains the object can be correct."""
    return [p if p.get('object_in_evidence', True) else {**p, 'object': '\x00unsupported\x00'} for p in preds]


def chunk_counts(preds, gold_entry):
    """All counts for one scored chunk."""
    gold = gold_entry['triplets']
    preds = _supported(preds)
    out = {}
    for mode in ('strict', 'relaxed', 'endpoint', 'relaxed_noanchor', 'endpoint_noanchor'):
        tp, fp, fn, _ = match_counts(preds, gold, mode)
        out[mode] = (tp, fp, fn)
    observable = [g for g in gold if g['observable']]
    tp, _, fn, _ = match_counts(preds, observable, 'relaxed')
    out['ceiling'] = (tp, 0, fn)
    tp, _, fn, _ = match_counts(preds, observable, 'endpoint')
    out['ceiling_pair'] = (tp, 0, fn)
    pe = entity_sets(preds, 'value', from_triplets=True)
    ge = entity_sets(gold_entry['entities'], 'value', from_triplets=False)
    out['entity_value'] = (len(pe & ge), len(pe - ge), len(ge - pe))
    for mode in ('strict', 'relaxed'):
        pe = entity_sets(preds, mode, from_triplets=True)
        ge = entity_sets(gold_entry['entities'], mode, from_triplets=False)
        out['entity_' + mode] = (len(pe & ge), len(pe - ge), len(ge - pe))
        per_type = {}
        for typ in {t for t, _ in pe | ge}:
            p = {x for x in pe if x[0] == typ}
            g = {x for x in ge if x[0] == typ}
            per_type[typ] = (len(p & g), len(p - g), len(g - p))
        out['entity_type_' + mode] = per_type
    return out


def vocabulary_ceiling(gold_entries, ontologies):
    hit = total = 0
    for entry in gold_entries:
        onto = ont.for_dataset(ontologies, entry['record']['dataset'])
        for g in entry['triplets']:
            total += 1
            hit += ont.field_allowed(onto, g['predicate'], g['field'])
    return {'expressible': hit, 'total': total, 'share': round(hit / total, 4) if total else None}


def _sum(rows, key):
    a = np.array([r[key] for r in rows], dtype=float).reshape(-1, 3)
    return tuple(int(x) for x in a.sum(axis=0)) if len(a) else (0, 0, 0)


def summarise(per_chunk, gold_map, ontologies):
    """per_chunk: {chunk_id: counts}. Returns metrics dict."""
    rows = list(per_chunk.values())
    out = {mode: prf(*_sum(rows, mode)) for mode in ('strict', 'relaxed', 'endpoint')}
    out['pair'] = out['endpoint']  # alias: pair-level (subject value, object value)
    out['entity_value'] = prf(*_sum(rows, 'entity_value'))
    out['anchor_dependent_matches'] = {
        'triplet_relaxed': out['relaxed']['tp'] - _sum(rows, 'relaxed_noanchor')[0],
        'pair': out['endpoint']['tp'] - _sum(rows, 'endpoint_noanchor')[0]}
    tp, _, fn = _sum(rows, 'ceiling')
    out['observable_only_recall'] = round(tp / (tp + fn), 4) if tp + fn else None
    out['observable_gold'] = tp + fn
    tp, _, fn = _sum(rows, 'ceiling_pair')
    out['observable_only_pair_recall'] = round(tp / (tp + fn), 4) if tp + fn else None
    for mode in ('strict', 'relaxed'):
        out['entity_' + mode] = prf(*_sum(rows, 'entity_' + mode))
        by_type = collections.defaultdict(lambda: [0, 0, 0])
        for r in rows:
            for typ, c in r['entity_type_' + mode].items():
                for i in range(3):
                    by_type[typ][i] += c[i]
        out['entity_' + mode + '_by_type'] = {t: prf(*c) for t, c in sorted(by_type.items())}
    out['vocabulary_ceiling'] = vocabulary_ceiling([gold_map[c] for c in per_chunk], ontologies)
    out['chunks'] = len(rows)
    out['gold_triplets'] = sum(len(gold_map[c]['triplets']) for c in per_chunk)
    return out


def score(predictions, references, ontologies, *, exclude_chunks=()):
    """predictions: {chunk_id: [triplet dicts]} (accepted). Returns
    {'by_dataset': {...}, 'all_chunks': {...}, 'per_chunk': {...}}"""
    gold_map = gold_by_chunk(references)
    per_chunk = {}
    for chunk_id, entry in gold_map.items():
        if chunk_id in exclude_chunks:
            continue
        per_chunk[chunk_id] = chunk_counts(predictions.get(chunk_id, []), entry)
    by_ds = collections.defaultdict(dict)
    for cid, c in per_chunk.items():
        by_ds[gold_map[cid]['record']['dataset']][cid] = c
    return {'by_dataset': {ds: summarise(pc, gold_map, ontologies) for ds, pc in sorted(by_ds.items())},
            'per_chunk': per_chunk, 'gold_map': gold_map}


# ---------------------------------------------------------------- statistics

def _group_counts(per_chunk, gold_map, chunk_ids, mode):
    groups = sorted({gold_map[c]['record']['group_id'] for c in chunk_ids})
    index = {g: i for i, g in enumerate(groups)}
    counts = np.zeros((len(groups), 3))
    for c in chunk_ids:
        counts[index[gold_map[c]['record']['group_id']]] += per_chunk[c][mode]
    return groups, counts


def _f1(counts):
    tp, fp, fn = counts[..., 0], counts[..., 1], counts[..., 2]
    denom = 2 * tp + fp + fn
    return np.divide(2 * tp, denom, out=np.zeros_like(tp, dtype=float), where=denom > 0)


def bootstrap(method_scores, dataset, mode='relaxed', samples=SAMPLES, seed=SEED):
    """method_scores: {method: score() output}. Same chunk set and same draws for all."""
    any_score = next(iter(method_scores.values()))
    gold_map = any_score['gold_map']
    chunk_ids = sorted(c for c in any_score['per_chunk'] if gold_map[c]['record']['dataset'] == dataset)
    if not chunk_ids:
        return None
    groups, _ = _group_counts(any_score['per_chunk'], gold_map, chunk_ids, mode)
    rng = np.random.default_rng(seed)
    draws = rng.integers(0, len(groups), size=(samples, len(groups)))
    result = {'groups': len(groups), 'chunks': len(chunk_ids), 'samples': samples, 'seed': seed, 'mode': mode, 'methods': {}}
    group_f1 = {}
    for method, sc in method_scores.items():
        if sorted(c for c in sc['per_chunk'] if gold_map[c]['record']['dataset'] == dataset) != chunk_ids:
            raise ValueError('Methods must be scored on identical chunks')
        _, counts = _group_counts(sc['per_chunk'], gold_map, chunk_ids, mode)
        boot = _f1(counts[draws].sum(axis=1))
        point = float(_f1(counts.sum(axis=0)))
        result['methods'][method] = {'f1': round(point, 4), 'ci95': [round(float(np.percentile(boot, 2.5)), 4), round(float(np.percentile(boot, 97.5)), 4)]}
        group_f1[method] = (_f1(counts), counts, boot)
    return result, group_f1


def paired_tests(group_f1, pairs, samples=SAMPLES, seed=SEED):
    """Wilcoxon signed-rank on group-level F1 differences + Holm; plus paired delta CI."""
    tests = []
    for a, b in pairs:
        if a not in group_f1 or b not in group_f1:
            continue
        fa, _, ba = group_f1[a]
        fb, _, bb = group_f1[b]
        diff = fa - fb
        if np.allclose(diff, 0):
            p = 1.0
        else:
            with warnings.catch_warnings():
                warnings.simplefilter('ignore')
                p = float(wilcoxon(fa, fb, zero_method='wilcox').pvalue)
        delta = ba - bb
        tests.append({'a': a, 'b': b, 'mean_group_f1_diff': round(float(diff.mean()), 4),
                      'corpus_f1_delta_ci95': [round(float(np.percentile(delta, 2.5)), 4), round(float(np.percentile(delta, 97.5)), 4)],
                      'wilcoxon_p': round(p, 6), 'n_groups': int(len(diff))})
    adjusted = holm_adjust([t['wilcoxon_p'] for t in tests]) if tests else []
    for t, p in zip(tests, adjusted):
        t['holm_p'] = round(p, 6)
    return tests


def all_pairs(methods):
    return list(itertools.combinations(methods, 2))


# ---------------------------------------------------------------- calibration

def calibration(confidences, correct, bins=10):
    confidences = np.asarray(confidences, dtype=float)
    correct = np.asarray(correct, dtype=float)
    table, ece = [], 0.0
    edges = np.linspace(0, 1, bins + 1)
    for i in range(bins):
        lo, hi = edges[i], edges[i + 1]
        mask = (confidences >= lo) & ((confidences < hi) if i < bins - 1 else (confidences <= hi))
        n = int(mask.sum())
        if n:
            acc, conf = float(correct[mask].mean()), float(confidences[mask].mean())
            ece += n / len(confidences) * abs(acc - conf)
            table.append({'bin': [round(lo, 2), round(hi, 2)], 'n': n, 'mean_confidence': round(conf, 4), 'accuracy': round(acc, 4)})
        else:
            table.append({'bin': [round(lo, 2), round(hi, 2)], 'n': 0})
    return {'ece': round(ece, 4) if len(confidences) else None, 'n': int(len(confidences)), 'table': table}


def correct_flags(preds, gold_entry):
    """Per-prediction relaxed correctness (for calibration / audits)."""
    _, _, _, flags = match_counts(_supported(preds), gold_entry['triplets'], 'relaxed') if gold_entry else (0, 0, 0, [False] * len(preds))
    return flags


__all__ = ['score', 'bootstrap', 'paired_tests', 'calibration', 'prf', 'relaxed_key']
