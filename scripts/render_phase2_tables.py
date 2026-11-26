"""Render markdown tables from reports/phase2_<split>.json (so report numbers are never hand-copied).

    python scripts/render_phase2_tables.py development > reports/phase2_development_tables.md
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]



def thr(r):
    if r.get('threshold') is None:
        ct = r.get('component_thresholds') or {}
        return 'hyb(' + '/'.join(f'{v:.2f}' for v in ct.values()) + ')'
    return f"{r['threshold']:.2f}"

def f(x, d=3):
    return '—' if x is None else f'{x:.{d}f}'


def ci(stats, ds, mode, method):
    c = stats.get(ds, {}).get(mode, {}).get('methods', {}).get(method, {}).get('ci95')
    return f'[{c[0]:.3f}, {c[1]:.3f}]' if c else '—'


def main():
    split = sys.argv[1] if len(sys.argv) > 1 else 'development'
    rep = json.loads((ROOT / 'reports' / f'phase2_{split}.json').read_text(encoding='utf-8'))
    st = rep['statistics']
    out = [f"# Phase 2 tables: {split}", '',
           f"Scored chunks: {rep['scored_chunks']}. Excluded from scoring: {len(rep['excluded_from_scoring'])} "
           f"(few-shot chunks, development only). Unreferenced chunks (extracted, not scored): {len(rep['unreferenced_chunks'])}. "
           f"Not run: {rep['not_run'] or 'none'}.", '']
    datasets = sorted({ds for m in rep['methods'].values() for ds in m['metrics']})
    out += ['## Comparison summary', '',
            'Pair F1 = (subject value, object value), relaxed, predicate/field ignored; reported for every method. '
            'Triplet F1 is reported only for methods using the ontology vocabulary (— for open mode). '
            'Open mode is validated with grounding checks only. Unsupported = evidence, subject or object not found in the chunk.', '']
    for ds in datasets:
        out += [f'### {ds}', '',
                '| Method | Thr. | Pair F1 [95% CI] | Triplet F1 relaxed [95% CI] | Triplet F1 strict | Entity-value F1 | Unsupported before → after | False-rejection rate (multi-span / single-span rule) | JSON failures (chunks) | Mean latency (s) | Anchor-dependent matches (triplet / pair) |',
                '| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |']
        for method, r in rep['methods'].items():
            m = r['metrics'].get(ds)
            if not m:
                continue
            h = r['hallucination'].get(ds, {})
            trip = r.get('triplet_f1_reported', True)
            rt = r.get('runtime') or {}
            ad = m.get('anchor_dependent_matches', {})
            out.append(
                f"| {method} | {thr(r)} | {f(m['endpoint']['f1'])} {ci(st, ds, 'endpoint', method)} | "
                + (f"{f(m['relaxed']['f1'])} {ci(st, ds, 'relaxed', method)} | {f(m['strict']['f1'])}" if trip else '— | —')
                + f" | {f(m.get('entity_value', {}).get('f1'))} | {f(h.get('unsupported_rate_before'))} → {f(h.get('unsupported_rate_after'))} | "
                f"{f(h.get('false_rejection_rate'))} / {f(h.get('false_rejection_rate_single_span_rule'))} | "
                f"{h.get('json_failed_chunks', 0)}/{h.get('chunks', 0)} | {rt.get('mean_latency_s', '—')} | "
                f"{ad.get('triplet_relaxed', '—') if trip else '—'} / {ad.get('pair', '—')} |")
        out.append('')
    for ds in datasets:
        groups = st.get(ds, {}).get('relaxed', {}).get('groups')
        out += [f'## {ds} (source groups: {groups})', '',
                '| Method | Thr. | Triplet F1 relaxed [95% CI] | Triplet F1 strict [95% CI] | P (rel.) | R (rel.) | Observable-only R | Endpoint F1 | Entity F1 rel. | Entity F1 strict |',
                '| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |']
        for method, r in rep['methods'].items():
            m = r['metrics'].get(ds)
            if not m:
                continue
            if not r.get('triplet_f1_reported', True):
                out.append(f"| {method} | {thr(r)} | — | — | — | — | {f(m.get('observable_only_pair_recall'))} (pair) | {f(m['endpoint']['f1'])} | — | — |")
                continue
            out.append(f"| {method} | {thr(r)} | {f(m['relaxed']['f1'])} {ci(st, ds, 'relaxed', method)} | "
                       f"{f(m['strict']['f1'])} {ci(st, ds, 'strict', method)} | {f(m['relaxed']['precision'])} | {f(m['relaxed']['recall'])} | "
                       f"{f(m['observable_only_recall'])} | {f(m['endpoint']['f1'])} | {f(m['entity_relaxed']['f1'])} | {f(m['entity_strict']['f1'])} |")
        any_m = next(r['metrics'][ds] for r in rep['methods'].values() if ds in r['metrics'])
        vc = any_m['vocabulary_ceiling']
        out += ['', f"Gold triplets: {any_m['gold_triplets']}; observable in parser output: {any_m['observable_gold']}; "
                f"expressible in the dev vocabulary: {vc['expressible']}/{vc['total']} ({f(vc['share'])}).", '']
        out += ['| Method | Raw triplets | Accepted | Unsupported before | Unsupported after | Accepted, object not in evidence | False-rejection rate | JSON-failed chunks (repaired) | Evidence normalised |',
                '| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |']
        for method, r in rep['methods'].items():
            h = r['hallucination'].get(ds)
            if not h:
                continue
            out.append(f"| {method} | {h['raw_wellformed_triplets']} | {h['accepted']} | {f(h['unsupported_rate_before'])} | "
                       f"{f(h['unsupported_rate_after'])} | {f(h['accepted_object_not_in_evidence_rate'])} | {f(h['false_rejection_rate'])} | "
                       f"{h['json_failed_chunks']} ({h['json_repaired_chunks']}) | {f(h['evidence_normalization_rate'])} |")
        out += ['', '| Method | Rejections (primary reason) |', '| --- | --- |']
        for method, r in rep['methods'].items():
            h = r['hallucination'].get(ds)
            if h:
                out.append(f"| {method} | {', '.join(f'{k}: {v}' for k, v in sorted(h['rejections_primary'].items(), key=lambda kv: -kv[1])) or '—'} |")
        for mode, label in (('relaxed', 'triplet F1 relaxed'), ('endpoint', 'pair F1')):
            tests = st.get(ds, {}).get(mode, {}).get('paired_tests_holm', [])
            if not tests:
                continue
            out += ['', f'| Comparison ({label}) | Mean group ΔF1 | Corpus ΔF1 95% CI | Wilcoxon p | Holm p | Groups |',
                    '| --- | ---: | ---: | ---: | ---: | ---: |']
            for t in tests:
                out.append(f"| {t['a']} vs {t['b']} | {t['mean_group_f1_diff']:+.3f} | [{t['corpus_f1_delta_ci95'][0]:+.3f}, {t['corpus_f1_delta_ci95'][1]:+.3f}] | "
                           f"{t['wilcoxon_p']:.4f} | {t['holm_p']:.4f} | {t['n_groups']} |")
        out.append('')
    out += ['## Confidence profile and threshold rule (LLM methods)', '',
            '| Method | Triplets | Most common confidence | Share at that value | Distinct values | Threshold | Rule applied |',
            '| --- | ---: | ---: | ---: | ---: | ---: | --- |']
    for method, r in rep['methods'].items():
        cp = r.get('confidence_profile')
        if cp:
            out.append(f"| {method} | {cp['n']} | {cp['top_value']} | {f(cp['top_share'])} | {cp['distinct']} | {thr(r)} | {r.get('threshold_rule') or '—'} |")
    out += ['', '## Vocabulary diagnostic (pair F1 with full validation vs grounding-only validation)', '',
            '| Method | Dataset | Pair F1 full | Pair F1 grounding-only | Pair TP full | Pair TP grounding-only | Triplet TP | Gold |',
            '| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |']
    for method, r in rep['methods'].items():
        for ds, d in (r.get('vocabulary_diagnostic') or {}).items():
            out.append(f"| {method} | {ds} | {f(d['pair_f1_full_validation'])} | {f(d['pair_f1_grounding_only'])} | {d['pair_tp_full_validation']} | "
                       f"{d['pair_tp_grounding_only']} | {d['triplet_relaxed_tp']} | {d['gold']} |")
    hy = [(m, r) for m, r in rep['methods'].items() if r.get('hybrid_stats')]
    if hy:
        out += ['', '## Hybrid composition (all chunks of the split)', '', '| Method | From baseline | Added from LLM | LLM skipped (slot filled) |',
                '| --- | ---: | ---: | ---: |']
        out += [f"| {m} | {r['hybrid_stats']['from_baseline']} | {r['hybrid_stats']['from_llm']} | {r['hybrid_stats']['llm_skipped_slot_filled']} |" for m, r in hy]
    out += ['', '## Calibration (LLM self-reported confidence vs relaxed correctness; grounded, in-ontology triplets at threshold 0)', '',
            '| Method | n | ECE |', '| --- | ---: | ---: |']
    for method, r in rep['methods'].items():
        c = r.get('calibration')
        if c:
            out.append(f"| {method} | {c['n']} | {f(c['ece'])} |")
    for method, r in rep['methods'].items():
        c = r.get('calibration')
        if c and c['n']:
            out += ['', f'Reliability table: {method}', '', '| Bin | n | Mean confidence | Accuracy |', '| --- | ---: | ---: | ---: |']
            out += [f"| {b['bin'][0]:.1f}–{b['bin'][1]:.1f} | {b['n']} | {f(b.get('mean_confidence'))} | {f(b.get('accuracy'))} |" for b in c['table'] if b['n']]
    out += ['', '## Runtime', '', '| Method | Mean latency (s) | Total (s) | Mean prompt tokens | Mean output tokens |', '| --- | ---: | ---: | ---: | ---: |']
    for method, r in rep['methods'].items():
        rt = r.get('runtime')
        if rt:
            out.append(f"| {method} | {rt['mean_latency_s']} | {rt['total_latency_s']} | {rt['mean_prompt_tokens']} | {rt['mean_output_tokens']} |")
    if any(r.get('threshold_curve') for r in rep['methods'].values()):
        out += ['', '## Threshold curves (development, relaxed micro-F1 over all scored chunks)', '',
                '| Threshold | ' + ' | '.join(rep['methods']) + ' |', '| ---: | ' + ' | '.join('---:' for _ in rep['methods']) + ' |']
        thresholds = [p['threshold'] for p in next(r['threshold_curve'] for r in rep['methods'].values() if r['threshold_curve'])]
        for i, t in enumerate(thresholds):
            out.append(f'| {t:.2f} | ' + ' | '.join(f(r['threshold_curve'][i]['f1']) if r['threshold_curve'] else '—' for r in rep['methods'].values()) + ' |')
    out += ['', '## Error analysis (counts)', '', '| Bucket | ' + ' | '.join(rep['methods']) + ' |', '| --- | ' + ' | '.join('---:' for _ in rep['methods']) + ' |']
    buckets = sorted({b for r in rep['methods'].values() for b in r['error_analysis']})
    for b in buckets:
        out.append(f'| {b} | ' + ' | '.join(str(r['error_analysis'].get(b, {}).get('count', 0)) for r in rep['methods'].values()) + ' |')
    print('\n'.join(out))


if __name__ == '__main__':
    main()
