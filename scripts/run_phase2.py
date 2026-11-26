"""Phase 2 entry point: extraction -> validation -> evaluation -> handoff.

    python scripts/run_phase2.py --split development            # dev scores, threshold curves, stats
    python scripts/run_phase2.py --freeze baseline              # freeze a method (threshold from dev report)
    python scripts/run_phase2.py --handoff baseline --name triplets_baseline_v0   # all 70 chunks -> handoff/phase2/
    python scripts/run_phase2.py --split test --frozen          # sealed test evaluation (frozen settings only)

LLM methods read cached responses (run scripts/run_phase2_llm.py first); this
script never calls a model for a response that is not cached.
"""
import argparse
import collections
import json
import random
import shutil
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.extraction import baseline_regex, baseline_spacy, common as C, evaluate as E, freeze as F  # noqa: E402
from src.extraction import handoff as H, hybrid as HY, llm_extract as L, ontology as O, validator as V  # noqa: E402
from src.extraction.align import gold_by_chunk, match_counts, relaxed_key  # noqa: E402

FEWSHOT = json.loads((C.CONFIG / 'prompts' / 'fewshot_v1.json').read_text(encoding='utf-8'))['fewshot_chunks']
ALL_METHODS = ['baseline', 'qwen-ontology', 'mistral-ontology', 'qwen-ontologyv2', 'mistral-ontologyv2',
               'qwen-ontozero', 'qwen-open', 'mistral-open']



def thr(r):
    if r.get('threshold') is None:
        ct = r.get('component_thresholds') or {}
        return 'hyb(' + '/'.join(f'{v:.2f}' for v in ct.values()) + ')'
    return f"{r['threshold']:.2f}"

def triplet_scored(method):
    """Open mode invents predicate/field names, so only pair-level and value-level scores apply."""
    return not method.endswith('-open')


def is_llm(method):
    return method != 'baseline' and not method.startswith('hybrid+')


CONFIDENCE_CLUSTER = 0.8  # amendment 2026-11-25: >80% of LLM confidences at one value -> threshold 0


def confidence_profile(raw, ids):
    vals = [round(float(t['confidence']), 2) for c in ids for t in raw[c]['triplets']
            if isinstance(t, dict) and isinstance(t.get('confidence'), (int, float)) and not isinstance(t.get('confidence'), bool)]
    if not vals:
        return {'n': 0, 'top_value': None, 'top_share': None, 'distinct': 0}
    top, n = collections.Counter(vals).most_common(1)[0]
    return {'n': len(vals), 'top_value': top, 'top_share': round(n / len(vals), 4), 'distinct': len(set(vals))}
THRESHOLDS = [round(0.05 * i, 2) for i in range(20)]
HANDOFF_DIR = C.ROOT / 'handoff' / 'phase2'


# ------------------------------------------------------------------ raw triplets

def raw_for(method, chunks, onto, info):
    """{chunk_id: {'triplets': [...], 'json_failed': bool, ...}}; LLM from cache only."""
    out = {}
    if method == 'baseline':
        for ch in chunks:
            out[ch['chunk_id']] = {'triplets': baseline_regex.extract(ch), 'json_failed': False, 'latency_s': None}
        return out
    model, mode = method.split('-')
    digest = info['models'][model]['digest']
    for ch in chunks:
        r = L.extract(ch, model, mode, onto, digest, cache_only=True)
        if r is None:
            return None
        out[ch['chunk_id']] = r
    return out


def model_name(method, info):
    if method == 'baseline':
        m = baseline_spacy.model_info()
        return f"{baseline_regex.VERSION}+spacy-{m['spacy']}/{m['model']}-{m['model_version']}"
    if method.startswith('hybrid+'):
        return 'hybrid(' + model_name('baseline', info) + ' + ' + model_name(method[len('hybrid+'):], info) + ')'
    model, mode = method.split('-')
    meta = info['models'][model]
    return f"{meta['name']}@{meta['digest'][:12]}/{meta['quantization']}/{mode}"


def validate_all(method, raw, chunks_by_id, onto, threshold, *, multi_span=True, grounding_only=None):
    grounding_only = method.endswith('-open') if grounding_only is None else grounding_only
    result = {}
    for cid, r in raw.items():
        acc, rej = V.validate_chunk(r['triplets'], chunks_by_id[cid], onto, threshold, multi_span=multi_span,
                                    grounding_only=grounding_only, json_failed=r.get('json_failed', False))
        result[cid] = (acc, rej)
    return result


def predictions(validated):
    return {cid: [{**a['raw'], 'object_in_evidence': a['object_in_evidence']} for a in acc] for cid, (acc, _) in validated.items()}


def scored_ids(references, split):
    ids = {r['linked_input_chunk_ids'][0] for r in references}
    return ids - set(FEWSHOT) if split == 'development' else ids


# ------------------------------------------------------------------ diagnostics

def hallucination(raw, validated, gold_map, ids, by_dataset):
    out = {}
    for ds in C.DATASETS:
        cids = [c for c in ids if by_dataset[c] == ds]
        if not cids:
            continue
        wellformed = grounded_fail = accepted = acc_obj_not_in_ev = 0
        match_acc = match_rej = 0
        reasons, all_reasons = collections.Counter(), collections.Counter()
        norm_ev = sub_case = obj_case = 0
        json_failed = sum(bool(raw[c].get('json_failed')) for c in cids)
        repaired = sum(bool(raw[c].get('repaired')) for c in cids)
        for c in cids:
            acc, rej = validated[c]
            gold_keys = collections.Counter(relaxed_key(g) for g in gold_map[c]['triplets'])
            for a in acc:
                wellformed += 1
                accepted += 1
                acc_obj_not_in_ev += not a['object_in_evidence']
                norm_ev += a['evidence_match'] == 'normalized'
                sub_case += a['subject_match'] == 'casefold'
                obj_case += a['object_match'] == 'casefold'
                k = relaxed_key({**a['raw'], 'field': a['raw'].get('field')})
                if gold_keys[k] > 0:
                    match_acc += 1
            for rj in rej:
                reasons[rj['reason']] += 1
                all_reasons.update(rj['reasons'])
                if rj['reason'] == 'invalid_json' and rj['raw'] is None:
                    continue
                if rj['reason'] != 'invalid_json':
                    wellformed += 1
                    grounded_fail += any(x in V.GROUNDING_REASONS for x in rj['reasons'])
                    try:
                        if gold_keys[relaxed_key({**rj['raw'], 'field': rj['raw'].get('field')})] > 0:
                            match_rej += 1
                    except (KeyError, TypeError, AttributeError):
                        pass
        out[ds] = {
            'chunks': len(cids), 'json_failed_chunks': json_failed, 'json_repaired_chunks': repaired,
            'raw_wellformed_triplets': wellformed, 'accepted': accepted,
            'unsupported_rate_before': round(grounded_fail / wellformed, 4) if wellformed else None,
            'unsupported_rate_after': 0.0 if accepted else None,
            'accepted_object_not_in_evidence_rate': round(acc_obj_not_in_ev / accepted, 4) if accepted else None,
            'false_rejection_rate': round(match_rej / (match_acc + match_rej), 4) if match_acc + match_rej else None,
            'gold_matching_raw': match_acc + match_rej, 'gold_matching_rejected': match_rej,
            'evidence_normalization_rate': round(norm_ev / accepted, 4) if accepted else None,
            'subject_casefold_rate': round(sub_case / accepted, 4) if accepted else None,
            'object_casefold_rate': round(obj_case / accepted, 4) if accepted else None,
            'rejections_primary': dict(reasons), 'rejections_all_reasons': dict(all_reasons),
        }
    return out


def calibration_for(method, raw, chunks_by_id, onto, gold_map, ids):
    if method == 'baseline':
        return None
    val0 = validate_all(method, {c: raw[c] for c in ids}, chunks_by_id, onto, 0.0)
    confs, correct = [], []
    for c in ids:
        acc, _ = val0[c]
        preds = [{**a['raw'], 'object_in_evidence': a['object_in_evidence']} for a in acc]
        flags = E.correct_flags(preds, gold_map[c])
        confs += [float(p['confidence']) for p in preds]
        correct += flags
    return E.calibration(confs, correct)


def threshold_curve(method, raw, chunks_by_id, onto, references, ids):
    """Threshold maximising dev micro-F1: relaxed triplet F1, or pair F1 for open mode."""
    metric = 'relaxed' if triplet_scored(method) else 'endpoint'
    curve = []
    for t in THRESHOLDS:
        val = validate_all(method, {c: raw[c] for c in ids}, chunks_by_id, onto, t)
        sc = E.score(predictions(val), references, onto, exclude_chunks=set(gold_by_chunk(references)) - ids)
        tp = sum(m[metric]['tp'] for m in sc['by_dataset'].values())
        fp = sum(m[metric]['fp'] for m in sc['by_dataset'].values())
        fn = sum(m[metric]['fn'] for m in sc['by_dataset'].values())
        curve.append({'threshold': t, 'metric': metric, **E.prf(tp, fp, fn),
                      'by_dataset_f1': {ds: m[metric]['f1'] for ds, m in sc['by_dataset'].items()}})
    best = max(curve, key=lambda r: (r['f1'], -r['threshold']))  # tie -> lowest threshold (keeps recall)
    return curve, best['threshold']


def error_analysis(raw, validated, gold_map, ids, examples_per=3, seed=32):
    rng = random.Random(seed)
    buckets = collections.defaultdict(list)
    for c in sorted(ids):
        acc, rej = validated[c]
        preds = [{**a['raw'], 'object_in_evidence': a['object_in_evidence']} for a in acc]
        gold = gold_map[c]['triplets']
        _, _, _, flags = match_counts(preds, gold, 'relaxed')
        pred_keys = collections.Counter(relaxed_key(p) for p, f in zip(preds, flags) if f)
        unmatched_preds = [p for p, f in zip(preds, flags) if not f]
        for g in gold:
            k = relaxed_key(g)
            if pred_keys[k] > 0:
                pred_keys[k] -= 1
                continue
            if raw[c].get('json_failed'):
                cause = 'json_failure'
            elif not g['observable']:
                cause = 'ocr_error'
            elif any(relaxed_key(p)[3] == k[3] and relaxed_key(p)[0] == k[0] for p in unmatched_preds):
                cause = 'wrong_field'
            elif any(relaxed_key(p)[1:] == k[1:] for p in unmatched_preds):
                cause = 'wrong_subject'
            elif g['predicate'] in ('provides_coverage', 'limit', 'deductible'):
                cause = 'missing_table_row'
            elif any(rj['raw'] and isinstance(rj['raw'], dict) and rj['raw'].get('field') == g['field'] for rj in rej):
                cause = 'rejected_by_validator'
            else:
                cause = 'missed'
            buckets['fn:' + cause].append({'chunk_id': c, 'gold': {k2: g[k2] for k2 in ('subject', 'predicate', 'field', 'object')}})
        for p in unmatched_preds:
            pk = relaxed_key(p)
            if not p['object_in_evidence']:
                cause = 'evidence_does_not_contain_object'
            elif any(relaxed_key(g)[:3] == pk[:3] for g in gold):
                cause = 'wrong_value'
            elif any(relaxed_key(g)[3] == pk[3] for g in gold):
                cause = 'wrong_field_or_subject'
            else:
                cause = 'outside_annotation_scope_or_invented'
            buckets['fp:' + cause].append({'chunk_id': c, 'pred': {k2: p.get(k2) for k2 in ('subject', 'predicate', 'field', 'object', 'evidence')}})
        for rj in rej:
            if rj['reason'] == 'object_not_in_chunk':
                buckets['rejected:invented_value'].append({'chunk_id': c, 'raw': rj['raw']})
    return {k: {'count': len(v), 'examples': rng.sample(v, min(examples_per, len(v)))} for k, v in sorted(buckets.items())}


def runtime(raw, ids):
    lat = [raw[c]['latency_s'] for c in ids if raw[c].get('latency_s') is not None]
    if not lat:
        return None
    pt = [raw[c].get('prompt_tokens') or 0 for c in ids]
    ot = [raw[c].get('output_tokens') or 0 for c in ids]
    return {'mean_latency_s': round(sum(lat) / len(lat), 2), 'total_latency_s': round(sum(lat), 1),
            'mean_prompt_tokens': round(sum(pt) / len(pt), 1), 'mean_output_tokens': round(sum(ot) / len(ot), 1)}


# ------------------------------------------------------------------ main flows

def method_state(method, chunks, chunks_by_id, onto, info, references, ids, frozen_entry):
    """raw + threshold + validated for one non-hybrid method (None if responses are missing)."""
    raw = raw_for(method, chunks, onto, info)
    if raw is None:
        return None
    profile = confidence_profile(raw, ids) if is_llm(method) else None
    curve, rule = None, None
    if frozen_entry is not None:
        threshold = frozen_entry['threshold']
    else:
        curve, threshold = threshold_curve(method, raw, chunks_by_id, onto, references, ids)
        if is_llm(method) and profile['top_share'] is not None and profile['top_share'] > CONFIDENCE_CLUSTER:
            threshold, rule = 0.0, (f"verbalised confidence has no signal: {profile['top_share']:.1%} of triplets at "
                                    f"{profile['top_value']} (> {CONFIDENCE_CLUSTER:.0%}); threshold set to 0, grounding only")
    return {'raw': raw, 'threshold': threshold, 'curve': curve, 'confidence_profile': profile, 'threshold_rule': rule,
            'validated': validate_all(method, raw, chunks_by_id, onto, threshold)}


def hybrid_state(method, states):
    llm = method[len('hybrid+'):]
    if 'baseline' not in states or llm not in states:
        return None
    b, l = states['baseline'], states[llm]
    merged, stats = HY.merge(b['validated'], l['validated'])
    raw = {c: {'triplets': b['raw'][c]['triplets'] + l['raw'][c]['triplets'], 'json_failed': False,
               'repaired': l['raw'][c].get('repaired'), 'latency_s': l['raw'][c].get('latency_s'),
               'prompt_tokens': l['raw'][c].get('prompt_tokens'), 'output_tokens': l['raw'][c].get('output_tokens'),
               'llm_json_failed': l['raw'][c].get('json_failed')} for c in b['raw']}
    return {'raw': raw, 'threshold': None, 'thresholds': {'baseline': b['threshold'], llm: l['threshold']}, 'curve': None,
            'confidence_profile': None, 'threshold_rule': None, 'validated': merged, 'hybrid_stats': stats,
            'components': ['baseline', llm]}


def evaluate_split(split, frozen):
    onto = O.load()
    info = L.server_info()
    references = C.load_references(split, allow_test=frozen)
    chunks = C.load_chunks(split)
    chunks_by_id = {c['chunk_id']: c for c in chunks}
    ids = scored_ids(references, split)
    gold_map = gold_by_chunk(references)
    by_dataset = {c: gold_map[c]['record']['dataset'] for c in gold_map}
    exclude = set(gold_map) - ids
    freeze = F.load()
    report = {'split': split, 'created': time.strftime('%Y-%m-%dT%H:%M:%S%z'), 'scored_chunks': len(ids),
              'excluded_from_scoring': sorted(exclude), 'fewshot_chunks_excluded': split == 'development',
              'unreferenced_chunks': sorted(set(chunks_by_id) - set(gold_map)),
              'ollama': info, 'methods': {}, 'not_run': {}}
    states, scores = {}, {}
    candidates = ALL_METHODS + [h for h in hybrid_methods() if h not in ALL_METHODS]
    for method in candidates:
        if frozen:
            if method not in freeze['methods']:
                report['not_run'][method] = 'not frozen'
                continue
            F.check_frozen(method)
        if method.startswith('hybrid+'):
            st = hybrid_state(method, states)
        else:
            st = method_state(method, chunks, chunks_by_id, onto, info, references, ids,
                              freeze['methods'][method] if frozen else None)
        if st is None:
            report['not_run'][method] = 'no cached responses for every chunk in this split (or missing component)'
            continue
        states[method] = st
        raw, validated = st['raw'], st['validated']
        sc = E.score(predictions(validated), references, onto, exclude_chunks=exclude)
        scores[method] = sc
        hall = hallucination(raw, validated, gold_map, ids, by_dataset)
        if not method.startswith('hybrid+'):  # false rejections under the original single-span rule
            single = hallucination(raw, validate_all(method, raw, chunks_by_id, onto, st['threshold'], multi_span=False),
                                   gold_map, ids, by_dataset)
            for ds in hall:
                hall[ds]['false_rejection_rate_single_span_rule'] = single[ds]['false_rejection_rate']
                hall[ds]['gold_matching_rejected_single_span_rule'] = single[ds]['gold_matching_rejected']
                hall[ds]['accepted_single_span_rule'] = single[ds]['accepted']
        entry = {
            'extraction_method': model_name(method, info), 'threshold': st['threshold'], 'threshold_curve': st['curve'],
            'threshold_rule': st['threshold_rule'], 'confidence_profile': st['confidence_profile'],
            'metrics': sc['by_dataset'], 'hallucination': hall,
            'calibration': calibration_for(method, raw, chunks_by_id, onto, gold_map, ids) if is_llm(method) else None,
            'runtime': runtime(raw, ids), 'error_analysis': error_analysis(raw, validated, gold_map, ids),
            'triplet_f1_reported': triplet_scored(method),
        }
        if 'hybrid_stats' in st:
            entry.update(hybrid_stats=st['hybrid_stats'], components=st['components'], component_thresholds=st['thresholds'])
        if is_llm(method) and triplet_scored(method):
            # vocabulary diagnostic: pair F1 if ontology checks were skipped (grounding only)
            g_only = validate_all(method, raw, chunks_by_id, onto, st['threshold'], grounding_only=True)
            g_sc = E.score(predictions(g_only), references, onto, exclude_chunks=exclude)
            entry['vocabulary_diagnostic'] = {ds: {'pair_f1_full_validation': sc['by_dataset'][ds]['endpoint']['f1'],
                                                   'pair_f1_grounding_only': m['endpoint']['f1'],
                                                   'pair_tp_full_validation': sc['by_dataset'][ds]['endpoint']['tp'],
                                                   'pair_tp_grounding_only': m['endpoint']['tp'],
                                                   'triplet_relaxed_tp': sc['by_dataset'][ds]['relaxed']['tp'],
                                                   'gold': m['gold_triplets']}
                                              for ds, m in g_sc['by_dataset'].items()}
        report['methods'][method] = entry
    # statistics per dataset, identical draws for all methods; families fixed in the scoring protocol
    stats = {}
    comparisons = F.comparisons()
    for ds in C.DATASETS:
        for mode, family in (('relaxed', 'triplet_relaxed'), ('strict', 'triplet_relaxed'), ('endpoint', 'pair')):
            members = {m: s for m, s in scores.items() if mode == 'endpoint' or triplet_scored(m)}
            res = E.bootstrap(members, ds, mode) if members else None
            if not res:
                continue
            summary, group_f1 = res
            pairs = [(a, b) for a, b in comparisons[family] if a in members and b in members]
            summary['paired_tests_holm'] = E.paired_tests(group_f1, pairs)
            stats.setdefault(ds, {})[mode] = summary
    report['statistics'] = stats
    report['scoring_protocol'] = F.SCORING_PROTOCOL
    report['scoring_protocol_amendments'] = F.PROTOCOL_AMENDMENTS
    report['evaluator_sha256'] = {f: C.sha256_file(C.ROOT / f) for f in F.SCORING_PROTOCOL['evaluator_files']}
    name = 'phase2_test.json' if split == 'test' else 'phase2_development.json'
    C.write_json(C.REPORTS / name, report)
    print_summary(report)
    return report


def hybrid_methods():
    return ['hybrid+' + m for m in ALL_METHODS if is_llm(m) and triplet_scored(m)]


def print_summary(report):
    print(f"\n== {report['split']}  scored chunks={report['scored_chunks']}  not run={report['not_run']}")
    for method, r in report['methods'].items():
        for ds, m in r['metrics'].items():
            h = r['hallucination'].get(ds, {})
            ci = report['statistics'].get(ds, {}).get('relaxed', {}).get('methods', {}).get(method, {}).get('ci95')
            print(f"{method:17s} {ds:10s} t={thr(r)} relaxedF1={m['relaxed']['f1']:.3f} {ci} strictF1={m['strict']['f1']:.3f} "
                  f"P={m['relaxed']['precision']:.3f} R={m['relaxed']['recall']:.3f} obsR={m['observable_only_recall']} "
                  f"endpointF1={m['endpoint']['f1']:.3f} entF1={m['entity_relaxed']['f1']:.3f} "
                  f"unsup_before={h.get('unsupported_rate_before')} FRR={h.get('false_rejection_rate')} jsonfail={h.get('json_failed_chunks')}")


def do_freeze(method, reason=None):
    dev = json.loads((C.REPORTS / 'phase2_development.json').read_text(encoding='utf-8'))
    r = dev['methods'][method]
    settings = {'threshold': r['threshold'], 'extraction_method': r['extraction_method'],
                'threshold_rule': r.get('threshold_rule'), 'confidence_profile': r.get('confidence_profile'),
                'selected_on': F.SCORING_PROTOCOL['threshold_selection']}
    if method.startswith('hybrid+'):
        for comp in r['components']:
            if comp not in F.load()['methods']:
                sys.exit(f'Freeze component {comp} first')
        settings.update(components=r['components'], component_thresholds=r['component_thresholds'])
    elif method != 'baseline':
        info = L.server_info()
        model, mode = method.split('-')
        settings.update(model=info['models'][model], ollama_version=info['ollama_version'], options=L.OPTIONS, mode=mode)
    else:
        settings.update(baseline_spacy.model_info())
    entry = F.freeze(method, settings, supersede_reason=reason)
    print(json.dumps(entry, indent=1))


def frozen_validated(method, chunks, chunks_by_id, onto, info):
    entry = F.check_frozen(method)
    if method.startswith('hybrid+'):
        parts = {c: frozen_validated(c, chunks, chunks_by_id, onto, info) for c in entry['components']}
        llm = entry['components'][1]
        merged, _ = HY.merge(parts['baseline'][1], parts[llm][1])
        return entry, merged
    raw = raw_for(method, chunks, onto, info)
    if raw is None:
        sys.exit(f'Missing cached responses for {method}; run scripts/run_phase2_llm.py --frozen first')
    return entry, validate_all(method, raw, chunks_by_id, onto, entry['threshold'])


def do_handoff(method, name, rejected_name=None):
    onto = O.load()
    info = L.server_info()
    chunks = C.load_chunks('all')
    chunks_by_id = {c['chunk_id']: c for c in chunks}
    entry, validated = frozen_validated(method, chunks, chunks_by_id, onto, info)
    label = entry['extraction_method']
    accepted, rejected = [], []
    for cid in sorted(validated):
        acc, rej = validated[cid]
        ch = chunks_by_id[cid]
        cov = H.coverage_policies(acc)
        for a in acc:
            rec = H.build_record(a, ch, method, label, policy_for_coverage=cov)
            if 'hybrid_source' in a:
                rec['extraction']['hybrid_source'] = a['hybrid_source']
            accepted.append(rec)
        rejected += [H.rejected_record(rj, ch, method, label) for rj in rej]
    work = C.OUT / method
    C.write_jsonl(work / 'triplets_validated.jsonl', accepted)
    C.write_jsonl(work / 'rejected_triplets.jsonl', rejected)
    HANDOFF_DIR.mkdir(parents=True, exist_ok=True)
    shutil.copy(work / 'triplets_validated.jsonl', HANDOFF_DIR / f'{name}.jsonl')
    shutil.copy(work / 'rejected_triplets.jsonl', HANDOFF_DIR / f'{rejected_name or name + "_rejected"}.jsonl')
    write_handoff_manifest()
    by = collections.Counter((r['dataset'], r['split']) for r in accepted)
    print(f'{name}: {len(accepted)} accepted, {len(rejected)} rejected, chunks with triplets='
          f"{len({r['provenance']['chunk_id'] for r in accepted})}/70, by dataset/split={dict(by)}")


def write_handoff_manifest():
    files = sorted(p for p in HANDOFF_DIR.glob('*.jsonl'))
    manifest = {'created': time.strftime('%Y-%m-%dT%H:%M:%S%z'), 'contract_version': H.CONTRACT_VERSION,
                'freeze_sha256': C.sha256_file(F.FREEZE), 'phase1_zip_sha256': '205706b415c057070a4edf75cf1662d615acf0b05ea61b8872839b9b0bc0e6b7',
                'files': {p.name: {'sha256': C.sha256_file(p), 'records': sum(1 for _ in open(p, encoding='utf-8'))} for p in files}}
    C.write_json(HANDOFF_DIR / 'MANIFEST.json', manifest)
    (HANDOFF_DIR / 'SHA256SUMS').write_text(''.join(f"{v['sha256']}  {k}\n" for k, v in manifest['files'].items()), encoding='utf-8')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--split', choices=['development', 'test'])
    ap.add_argument('--frozen', action='store_true')
    ap.add_argument('--freeze', metavar='METHOD')
    ap.add_argument('--handoff', metavar='METHOD')
    ap.add_argument('--name')
    ap.add_argument('--rejected-name')
    ap.add_argument('--supersede-reason', help='re-freeze an already frozen method (old entry is kept as superseded)')
    ap.add_argument('--methods', help='comma list (default: all)')
    args = ap.parse_args()
    if args.methods:
        ALL_METHODS[:] = args.methods.split(',')
    if args.freeze:
        return do_freeze(args.freeze, args.supersede_reason)
    if args.handoff:
        return do_handoff(args.handoff, args.name or f'triplets_{args.handoff}', args.rejected_name)
    if args.split == 'test' and not args.frozen:
        sys.exit('The test split is sealed: use --split test --frozen')
    if args.split:
        return evaluate_split(args.split, args.frozen)
    ap.print_help()


if __name__ == '__main__':
    main()
