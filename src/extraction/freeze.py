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
    METHOD_FILES[f'{_model}-open'] = CODE + ['src/extraction/llm_extract.py', 'config/prompts/open_v1.txt',
                                             'config/prompts/repair_v1.txt', 'config/ontology_insurance.json']


def load():
    return json.loads(FREEZE.read_text(encoding='utf-8')) if FREEZE.exists() else {'version': 1, 'methods': {}}


def file_hashes(method):
    return {f: sha256_file(ROOT / f) for f in METHOD_FILES[method]}


def freeze(method, settings):
    data = load()
    if method in data['methods']:
        raise RuntimeError(f'{method} is already frozen; record a new version instead of overwriting')
    data['methods'][method] = {'frozen_at': time.strftime('%Y-%m-%dT%H:%M:%S%z'), 'files_sha256': file_hashes(method), **settings}
    FREEZE.write_text(json.dumps(data, indent=1, sort_keys=True) + '\n', encoding='utf-8')
    return data['methods'][method]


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
