"""config/phase2_freeze.json: frozen settings per method, checked before any test-chunk run.

Each method entry records its threshold, model name/digest/quantisation, decoding
options, and SHA-256 of every prompt/ontology/code file it depends on, with a
timestamp. ``check_frozen`` recomputes the hashes and refuses on any difference.
"""
import json
import time

from .common import CONFIG, ROOT, sha256_file

FREEZE = CONFIG / 'phase2_freeze.json'
CODE = ['src/extraction/common.py', 'src/extraction/ontology.py', 'src/extraction/validator.py', 'src/extraction/handoff.py']
METHOD_FILES = {
    'baseline': CODE + ['src/extraction/baseline_regex.py', 'src/extraction/baseline_spacy.py', 'config/ontology_insurance.json'],
}
for _model in ('qwen', 'mistral'):
    METHOD_FILES[f'{_model}-ontology'] = CODE + ['src/extraction/llm_extract.py', 'config/prompts/ontology_v1.txt',
                                                 'config/prompts/repair_v1.txt', 'config/prompts/fewshot_v1.json',
                                                 'config/ontology_insurance.json']
    METHOD_FILES[f'{_model}-ontologyv2'] = CODE + ['src/extraction/llm_extract.py', 'config/prompts/ontology_v2.txt',
                                                   'config/prompts/repair_v2.txt', 'config/prompts/fewshot_v2.json',
                                                   'config/ontology_insurance.json']
    METHOD_FILES[f'{_model}-ontozero'] =CODE + ['src/extraction/llm_extract.py', 'config/prompts/ontology_v1.txt',
                                                 'config/prompts/repair_v1.txt', 'config/ontology_insurance.json']
    METHOD_FILES[f'{_model}-open'] = CODE + ['src/extraction/llm_extract.py', 'config/prompts/open_v1.txt',
                                             'config/prompts/repair_v1.txt', 'config/ontology_insurance.json']

# Scoring protocol, fixed before any LLM result was inspected (2026-11-25). Stored in the
# freeze file and checked against the evaluator code hash at test time.
SCORING_PROTOCOL = {
    'defined_at': 'before inspecting LLM development results',
    'triplet_f1': 'Reported for methods whose predicates/fields come from the ontology: baseline, *-ontology, *-ontozero. '
                  'Correct = subject, predicate, field, object match (strict or relaxed) and the evidence span contains the object.',
    'pair_f1': 'Reported for ALL methods (like-for-like with open mode): (subject value, object value) pairs, relaxed text, '
               'predicate and field ignored; evidence must contain the object; Document-anchor subjects match any anchor.',
    'entity_value_f1': 'Reported for ALL methods: normalised entity values from triplet endpoints vs gold entity values, types ignored.',
    'entity_f1_typed': 'Strict/relaxed typed entity F1 reported for ontology-typed methods only.',
    'open_mode_validator': 'Open mode is validated with grounding checks only (JSON, confidence, evidence, subject and object in '
                           'chunk, masks, duplicates); ontology type/predicate/field checks are skipped and its ontology '
                           'conformance is not a requirement.',
    'threshold_selection': 'Per method on development (few-shot chunks excluded): threshold in {0, 0.05, ..., 0.95} '
                           'maximising relaxed triplet micro-F1 (pair micro-F1 for open mode); ties -> lowest threshold.',
    'anchor_rule':'Relaxed matching lets a Document subject match any Document subject on the same chunk; '
                   'the number of matches that depend on this rule is reported.',
    'comparisons': {
        'triplet_relaxed': [['qwen-ontology', 'baseline'], ['mistral-ontology', 'baseline'], ['qwen-ontology', 'mistral-ontology'],
                            ['qwen-ontology', 'qwen-ontozero']],
        'pair': [['qwen-ontology', 'baseline'], ['mistral-ontology', 'baseline'], ['qwen-ontology', 'mistral-ontology'],
                 ['qwen-ontozero', 'qwen-open'], ['qwen-ontology', 'qwen-ontozero'], ['qwen-ontology', 'qwen-open'],
                 ['mistral-ontology', 'mistral-open']],
        'notes': 'qwen-ontozero vs qwen-open = ontology effect; qwen-ontology vs qwen-ontozero = few-shot effect. '
                 'Holm correction within each family (metric x dataset).',
    },
    'evaluator_files': ['src/extraction/align.py', 'src/extraction/evaluate.py', 'scripts/run_phase2.py'],
}


PROTOCOL_AMENDMENTS = [
  {
    'reason': 'Multi-span evidence (2026-11-25): gold relations store evidence as a list of spans, so evidence may be a list of '
              '1-3 strings, each of which must appear verbatim in the chunk (offsets recomputed per span). Applies to every '
              'method including the baseline. The false-rejection rate is reported under the original single-span rule and '
              'the new rule. The v2 prompt/schema allow an evidence list.',
    'adds_comparisons': {},
  },
  {
    'reason': 'Confidence rule (2026-11-25): if more than 80% of an LLM method\'s development confidences share one value, its '
              'threshold is set to 0 (grounding only) and verbalised confidence is reported as having no signal, with the '
              'calibration table as evidence. No further prompt iterations to fix confidence; v2 is the last prompt iteration.',
    'adds_comparisons': {},
  },
  {
    'reason': 'Hybrid method (2026-11-25): hybrid+<llm> = all validated baseline triplets plus validated LLM triplets for '
              '(subject, predicate, field) slots the baseline left empty on that chunk. Built from cached outputs; scored like '
              'every other method. Whatever wins on development after v2 (LLM, baseline or hybrid) is frozen.',
    'adds_methods': ['hybrid+qwen-ontology', 'hybrid+mistral-ontology', 'hybrid+qwen-ontologyv2', 'hybrid+mistral-ontologyv2',
                     'hybrid+qwen-ontozero'],
    'adds_comparisons': {'triplet_relaxed': [['hybrid+qwen-ontologyv2', 'baseline'], ['hybrid+qwen-ontology', 'baseline'],
                                             ['hybrid+mistral-ontologyv2', 'baseline'], ['hybrid+mistral-ontology', 'baseline']],
                         'pair': []},
  },
  {
    'reason': 'Prompt iteration v2 added after inspecting v1 ontology-mode development results (constant 0.95 '
              'confidences copied from few-shot examples; stitched multi-line evidence). Development-only change.',
    'adds_methods': ['qwen-ontologyv2', 'mistral-ontologyv2'],
    'adds_comparisons': {'triplet_relaxed': [['qwen-ontologyv2', 'qwen-ontology'], ['mistral-ontologyv2', 'mistral-ontology']],
                         'pair': [['qwen-ontologyv2', 'qwen-ontology'], ['mistral-ontologyv2', 'mistral-ontology']]},
    'final_comparisons_rule': 'For each model, the ontology-mode prompt version with the higher development relaxed triplet F1 '
                              'is that model\'s frozen ontology method; baseline/model/mode comparisons use it.',
}]


def comparisons():
    """Comparison families: original protocol plus amendments."""
    fam = {k: [list(p) for p in v] for k, v in SCORING_PROTOCOL['comparisons'].items() if k != 'notes'}
    for a in PROTOCOL_AMENDMENTS:
        for k, v in a.get('adds_comparisons', {}).items():
            fam[k] += v
    return fam


def record_amendments():
    data = load()
    have = data.setdefault('scoring_protocol_amendments', [])
    for a in PROTOCOL_AMENDMENTS:
        if not any(x['reason'] == a['reason'] for x in have):
            have.append({**a, 'recorded_at': time.strftime('%Y-%m-%dT%H:%M:%S%z')})
    FREEZE.write_text(json.dumps(data, indent=1, sort_keys=True) + '\n', encoding='utf-8')
    return have


def record_protocol():
    data = load()
    if 'scoring_protocol' not in data:
        data['scoring_protocol'] = {**SCORING_PROTOCOL, 'recorded_at': time.strftime('%Y-%m-%dT%H:%M:%S%z')}
        FREEZE.write_text(json.dumps(data, indent=1, sort_keys=True) + '\n', encoding='utf-8')
    return data['scoring_protocol']


for _m in [m for m in list(METHOD_FILES) if m != 'baseline' and not m.endswith('-open')]:
    METHOD_FILES['hybrid+' + _m] = sorted(set(METHOD_FILES['baseline']) | set(METHOD_FILES[_m]) | {'src/extraction/hybrid.py'})

# Every method also pins the evaluator (incl. the 2026-11-26 two-pass matching fix), so a
# scoring change after freezing makes check_frozen refuse the test run.
for _m in METHOD_FILES:
    METHOD_FILES[_m] = sorted(set(METHOD_FILES[_m]) | set(SCORING_PROTOCOL['evaluator_files']))


def load():
    return json.loads(FREEZE.read_text(encoding='utf-8')) if FREEZE.exists() else {'version': 1, 'methods': {}}


def file_hashes(method):
    return {f: sha256_file(ROOT / f) for f in METHOD_FILES[method]}


def freeze(method, settings, supersede_reason=None):
    data = load()
    if method in data['methods']:
        if not supersede_reason:
            raise RuntimeError(f'{method} is already frozen; pass a supersede reason to record a new version')
        if data.get('test_evaluated_at'):
            raise RuntimeError('Test results exist; frozen settings can no longer be changed')
        old = data['methods'].pop(method)
        data.setdefault('superseded', []).append({'method': method, 'superseded_at': time.strftime('%Y-%m-%dT%H:%M:%S%z'),
                                                  'reason': supersede_reason, 'entry': old})
    data['methods'][method] = {'frozen_at': time.strftime('%Y-%m-%dT%H:%M:%S%z'), 'files_sha256': file_hashes(method), **settings}
    FREEZE.write_text(json.dumps(data, indent=1, sort_keys=True) + '\n', encoding='utf-8')
    return data['methods'][method]


def record_test_evaluated(report_path):
    """Mark the sealed test run as done; after this, freeze() refuses any change."""
    data = load()
    if data.get('test_evaluated_at'):
        return data['test_evaluated_at']
    data['test_evaluated_at'] = time.strftime('%Y-%m-%dT%H:%M:%S%z')
    data['test_report_sha256'] = sha256_file(report_path)
    FREEZE.write_text(json.dumps(data, indent=1, sort_keys=True) + '\n', encoding='utf-8')
    return data['test_evaluated_at']


def check_frozen(method):
    data = load()
    entry = data['methods'].get(method)
    if not entry:
        raise SystemExit(f'{method} is not frozen in {FREEZE.name}; freeze it before running on test chunks')
    now = file_hashes(method)
    changed = [f for f, h in entry['files_sha256'].items() if now.get(f) != h]
    if changed:
        raise SystemExit(f'{method}: frozen files changed since freeze: {changed}')
    return entry
