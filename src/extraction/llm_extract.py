"""LLM triplet extraction through a local Ollama server.

* temperature 0, fixed seed, JSON-schema structured output, fixed context size
* every raw response is cached under data/processed/extraction/raw/<model>/<mode>/
  keyed by the SHA-256 of the exact request, so re-runs and crashes resume
* one repair retry on unparseable JSON; failures are counted, never hidden
* only the Phase 1 chunk ``text`` is ever sent; few-shot examples come from
  development chunks (parser text + development reference triplets)
"""
import json
import time
import urllib.request
from pathlib import Path

from .common import CONFIG, OUT, sha256_text

OLLAMA = 'http://127.0.0.1:11434'
MODELS = {'qwen': 'qwen2.5:7b-instruct', 'mistral': 'mistral:7b-instruct'}
OPTIONS = {'temperature': 0, 'seed': 42, 'num_ctx': 12288, 'num_predict': 4096, 'top_k': 1}
PROMPTS = CONFIG / 'prompts'
SCHEMA = {
    'type': 'object',
    'properties': {'triplets': {'type': 'array', 'items': {
        'type': 'object',
        'properties': {k: {'type': 'string'} for k in
                       ('subject', 'subject_type', 'predicate', 'field', 'object', 'object_type', 'evidence')}
        | {'confidence': {'type': 'number'}},
        'required': ['subject', 'subject_type', 'predicate', 'field', 'object', 'object_type', 'evidence', 'confidence'],
    }}},
    'required': ['triplets'],
}
# v2 schema: evidence is a list of 1-3 strings (multi-span amendment). v1 modes keep SCHEMA so their cache keys are unchanged.
SCHEMA_V2 = json.loads(json.dumps(SCHEMA))
SCHEMA_V2['properties']['triplets']['items']['properties']['evidence'] = {'type': 'array', 'items': {'type': 'string'}, 'minItems': 1, 'maxItems': 3}
SCHEMAS = {'ontologyv2': SCHEMA_V2}


def schema_for(mode):
    return SCHEMAS.get(mode, SCHEMA)


def _post(path, payload, timeout=900):
    req = urllib.request.Request(OLLAMA + path, data=json.dumps(payload).encode(), headers={'Content-Type': 'application/json'})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read())


def _get(path):
    with urllib.request.urlopen(OLLAMA + path, timeout=30) as resp:
        return json.loads(resp.read())


def server_info():
    tags = {m['name']: m for m in _get('/api/tags')['models']}
    info = {'ollama_version': _get('/api/version')['version'], 'models': {}}
    for short, name in MODELS.items():
        if name in tags:
            m = tags[name]
            info['models'][short] = {'name': name, 'digest': m['digest'], 'size': m['size'],
                                     'quantization': m.get('details', {}).get('quantization_level'),
                                     'parameter_size': m.get('details', {}).get('parameter_size'),
                                     'family': m.get('details', {}).get('family')}
    return info


# mode -> (system prompt, few-shot file or None, uses ontology)
# ontology    = prompt v1 + 3 development few-shot examples
# ontozero    = prompt v1, zero examples (few-shot ablation)
# ontologyv2  = prompt v2 (single verbatim evidence line, graded confidence) + examples without confidences
# open        = no ontology, no examples
MODE_SPEC = {
    'ontology': ('ontology_v1.txt', 'fewshot_v1.json', True),
    'ontozero': ('ontology_v1.txt', None, True),
    'ontologyv2': ('ontology_v2.txt', 'fewshot_v2.json', True),
    'open': ('open_v1.txt', None, False),
}
MODES = tuple(MODE_SPEC)


def prompt_files(mode):
    system, fewshot, uses_ontology = MODE_SPEC[mode]
    files = {'system': PROMPTS / system, 'repair': PROMPTS / ('repair_v2.txt' if mode == 'ontologyv2' else 'repair_v1.txt')}
    if uses_ontology:
        files['ontology'] = CONFIG / 'ontology_insurance.json'
    if fewshot:
        files['fewshot'] = PROMPTS / fewshot
    return files


def _ontology_block(ontologies, dataset):
    onto = ontologies['form'] if dataset == 'funsd' else ontologies['insurance']
    lines = ['ENTITY TYPES: ' + ', '.join(onto['types'])]
    lines.append('PREDICATES:')
    for name, spec in onto['predicates'].items():
        extra = f" field must be \"{spec['field']}\"" if 'field' in spec else (f" field must be \"{spec['field_family']}\"" if 'field_family' in spec else '')
        lines.append(f"- {name}: {spec['description']} (subject: {'/'.join(spec['domain'])}){extra}")
    if onto['field_vocabulary'] == 'closed':
        lines.append('ALLOWED has_field FIELD NAMES (field -> object type). <row>/<agency>/<year> are placeholders for the printed label:')
        for field, spec in onto['fields'].items():
            if spec['predicate'] == 'has_field':
                lines.append(f"- {field} -> {'/'.join(spec['range'])}")
    else:
        lines.append('has_field FIELD NAMES: the printed form label in snake_case (e.g. "Date:" -> date, "Prepared by" -> prepared_by). Examples: '
                     + ', '.join(onto['fields']))
    return '\n'.join(lines)


def build_messages(mode, chunk, ontologies):
    files = prompt_files(mode)
    system = files['system'].read_text(encoding='utf-8')
    messages = []
    if MODE_SPEC[mode][2]:
        system = system.replace('{ONTOLOGY}', _ontology_block(ontologies, chunk['dataset']))
        messages.append({'role': 'system', 'content': system})
        fewshot = json.loads(files['fewshot'].read_text(encoding='utf-8')) if 'fewshot' in files else {'examples': []}
        for ex in fewshot['examples']:
            if (ex['dataset'] == 'funsd') != (chunk['dataset'] == 'funsd'):
                continue
            messages.append({'role': 'user', 'content': 'DOCUMENT TEXT:\n' + ex['text']})
            messages.append({'role': 'assistant', 'content': json.dumps({'triplets': ex['triplets']}, ensure_ascii=False)})
    else:
        messages.append({'role': 'system', 'content': system})
    messages.append({'role': 'user', 'content': 'DOCUMENT TEXT:\n' + chunk['text']})
    return messages


def _cache_path(model_short, mode, key):
    return OUT / 'raw' / model_short / mode / f'{key}.json'


def _chat(model, messages, schema=SCHEMA):
    payload = {'model': model, 'messages': messages, 'format': schema, 'options': OPTIONS, 'stream': False, 'keep_alive': '30m'}
    started = time.time()
    resp = _post('/api/chat', payload)
    return payload, resp, time.time() - started


def _parse(content):
    try:
        obj = json.loads(content)
    except (json.JSONDecodeError, TypeError):
        return None
    if isinstance(obj, dict) and isinstance(obj.get('triplets'), list):
        return obj['triplets']
    if isinstance(obj, list):
        return obj
    return None


def extract(chunk, model_short, mode, ontologies, digest, *, cache_only=False):
    """Return dict(triplets, json_failed, repaired, latency_s, prompt_tokens, output_tokens, cached).
    With ``cache_only`` return None instead of calling the model."""
    model = MODELS[model_short]
    messages = build_messages(mode, chunk, ontologies)
    schema = schema_for(mode)
    key = sha256_text(json.dumps({'digest': digest, 'messages': messages, 'options': OPTIONS, 'schema': schema}, sort_keys=True))
    path = _cache_path(model_short, mode, key)
    if path.exists():
        record = json.loads(path.read_text(encoding='utf-8'))
        record['cached'] = True
        return record
    if cache_only:
        return None
    payload, resp, latency = _chat(model, messages, schema)
    content = resp.get('message', {}).get('content', '')
    triplets = _parse(content)
    attempts = [{'content': content, 'latency_s': round(latency, 2), 'prompt_tokens': resp.get('prompt_eval_count'),
                 'output_tokens': resp.get('eval_count'), 'done_reason': resp.get('done_reason')}]
    repaired = False
    if triplets is None:
        repair = prompt_files(mode)['repair'].read_text(encoding='utf-8')
        messages2 = messages + [{'role': 'assistant', 'content': content}, {'role': 'user', 'content': repair}]
        _, resp2, latency2 = _chat(model, messages2, schema)
        content2 = resp2.get('message', {}).get('content', '')
        triplets = _parse(content2)
        repaired = triplets is not None
        attempts.append({'content': content2, 'latency_s': round(latency2, 2), 'prompt_tokens': resp2.get('prompt_eval_count'),
                         'output_tokens': resp2.get('eval_count'), 'done_reason': resp2.get('done_reason')})
    record = {
        'chunk_id': chunk['chunk_id'], 'model': model, 'model_digest': digest, 'mode': mode, 'options': OPTIONS,
        'request_sha256': key, 'attempts': attempts, 'triplets': triplets or [], 'json_failed': triplets is None,
        'repaired': repaired, 'latency_s': round(sum(a['latency_s'] for a in attempts), 2),
        'prompt_tokens': sum(a['prompt_tokens'] or 0 for a in attempts),
        'output_tokens': sum(a['output_tokens'] or 0 for a in attempts),
        'created': time.strftime('%Y-%m-%dT%H:%M:%S%z'),
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = Path(str(path) + '.tmp')
    tmp.write_text(json.dumps(record, ensure_ascii=False, indent=1), encoding='utf-8')
    tmp.replace(path)
    record['cached'] = False
    return record
