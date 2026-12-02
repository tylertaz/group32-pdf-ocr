"""Phase 3 handoff records (Tyler's input contract v0.1-proposed, plus Phase 2 extras).

Record = proposal's fact f = (h, r, t, pi, c) with pi = (document, page, span):
subject = h, predicate(+field) = r, object = t, provenance = pi, extraction.confidence = c.
"""
import re

from .common import money_value, norm_ws, sha256_text

CONTRACT_VERSION = '0.1-proposed'
FACT_SCOPE = {'strata': 'document_statement', 'massmutual': 'proposal', 'funsd': 'non_insurance_form_control'}
ID_SCHEMES = {'Claim': ('claim_number', re.compile(r'^C-\d{4}$')),
              'Policy': ('policy_number', re.compile(r'^[A-Z]{2,3}-\d{7}$'))}
VALUE_TYPES = {'Money', 'Date', 'Number', 'TextValue'}
_MONTH_DATE = re.compile(r'^(January|February|March|April|May|June|July|August|September|October|November|December)\s+(\d{1,2}),\s*(\d{4})$')
_MONTHS = {m: i + 1 for i, m in enumerate(['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August',
                                             'September', 'October', 'November', 'December'])}


def _normalized(text, typ):
    if typ == 'Money':
        value = money_value(text)
        if value is not None:
            currency = '€' if '€' in text else '$' if '$' in text else '£' if '£' in text else None
            return f'{currency} {value}' if currency else value
    if typ == 'Date':
        m = _MONTH_DATE.match(norm_ws(text))
        if m:  # unambiguous textual month; numeric d/m order is never guessed
            return f'{int(m.group(3)):04d}-{_MONTHS[m.group(1)]:02d}-{int(m.group(2)):02d}'
    return None


def endpoint(text, typ, *, scope_policy=None):
    out = {'type': typ, 'text': text, 'kind': 'value' if typ in VALUE_TYPES else 'entity'}
    scheme = ID_SCHEMES.get(typ)
    if scheme and scheme[1].match(norm_ws(text)):
        out['identifier'] = {'scheme': scheme[0], 'value': norm_ws(text)}
    norm = _normalized(text, typ)
    if norm:
        out['normalized'] = norm
    if typ == 'Coverage' and scope_policy:
        # Coverage rows have no printed identifier; this names the policy they are listed under.
        out['scope_identifier'] = {'scheme': 'policy_number', 'value': scope_policy}
    return out


def fact_scope(chunk):
    if chunk['dataset'] == 'strata' and re.search(r'\bSPECIMEN\b', chunk['text'], re.I):
        return 'synthetic_specimen'
    return FACT_SCOPE[chunk['dataset']]


def build_record(accepted, chunk, method, model, *, policy_for_coverage=None):
    raw = accepted['raw']
    triplet_id = 'p2-' + sha256_text('|'.join([method, chunk['chunk_id'], raw['subject'], raw['predicate'],
                                                raw.get('field') or '', raw['object'], str(accepted['start'])]))[:16]
    scope = policy_for_coverage.get(raw['subject']) if policy_for_coverage else None
    prov = {
        'document_id': chunk['document_id'], 'page': int(chunk['page']), 'chunk_id': chunk['chunk_id'],
        'supporting_text': accepted['evidence_text'], 'start': accepted['start'], 'end': accepted['end'],
        'evidence_match': accepted['evidence_match'], 'parse_method': chunk['method'],
        'dataset': chunk['dataset'], 'split': chunk['split'], 'group_id': chunk['group_id'],
        'synthetic': chunk['synthetic'], 'source_sha256': chunk['source_sha256'], 'source_path': chunk['source_path'],
    }
    extra = [{'start': s['start'], 'end': s['end'], 'text': s['text']} for s in accepted.get('spans', [])
             if (s['start'], s['end']) != (accepted['start'], accepted['end'])]
    if extra:  # multi-span evidence: supporting_text/start/end is the span holding the object
        prov['additional_spans'] = extra
    return {
        'contract_version': CONTRACT_VERSION, 'triplet_id': triplet_id,
        'subject': endpoint(raw['subject'], raw['subject_type'], scope_policy=scope),
        'predicate': raw['predicate'], 'field': raw.get('field') or None, 'fact_scope': fact_scope(chunk),
        'object': endpoint(raw['object'], raw['object_type'], scope_policy=scope),
        'provenance': prov,
        'extraction': {'method': method, 'model': model, 'confidence': float(raw['confidence'])},
        'validator': 'passed',
        # carried on every Phase 2 record (hard rule)
        'dataset': chunk['dataset'], 'split': chunk['split'], 'group_id': chunk['group_id'], 'synthetic': chunk['synthetic'],
    }


def coverage_policies(accepted):
    """Coverage row -> policy number, from provides_coverage triplets in the same chunk."""
    return {a['raw']['object']: norm_ws(a['raw']['subject']) for a in accepted
            if a['raw']['predicate'] == 'provides_coverage' and ID_SCHEMES['Policy'][1].match(norm_ws(a['raw']['subject']))}


def rejected_record(rej, chunk, method, model):
    return {'contract_version': CONTRACT_VERSION, 'validator': 'rejected', 'reason': rej['reason'], 'reasons': rej['reasons'],
            'raw': rej['raw'], 'chunk_id': chunk['chunk_id'], 'document_id': chunk['document_id'], 'page': int(chunk['page']),
            'extraction': {'method': method, 'model': model},
            'dataset': chunk['dataset'], 'split': chunk['split'], 'group_id': chunk['group_id'], 'synthetic': chunk['synthetic']}
