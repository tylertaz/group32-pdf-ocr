"""Validate Phase 2 triplet records and resolve them into graph rows.

Nothing here talks to Neo4j. `build_plan` turns raw records into a `LoadPlan`
of deterministic rows (documents, entities, facts, evidence) plus a list of
flagged records, so the same plan can be written to more than one graph schema
and the identity rules can be tested without a database.

The record format is the *proposed* contract in docs/phase3_input_contract.md.
"""
import hashlib
import json
import re
import unicodedata
from dataclasses import dataclass, field

CONTRACT_VERSION = '0.1-proposed'

# Object types treated as literal values when a record does not say `kind`.
# Taken from the Phase 1 starter schema (config/reference_schema.json).
DEFAULT_VALUE_TYPES = frozenset({'Money', 'Date', 'Number', 'TextValue'})

REQUIRED_PROVENANCE = ('document_id', 'page', 'supporting_text')
DOCUMENT_FIELDS = ('dataset', 'split', 'group_id', 'synthetic', 'source_sha256', 'source_path')

_NAME = re.compile(r'^[A-Za-z][A-Za-z0-9_]*$')
# Masked content: XXX-XX-1234, ***, ###, block characters, "[REDACTED]".
_MASK = re.compile(r'[Xx]{3,}|\*{2,}|#{3,}|[█■]+|redacted', re.I)


def norm(text):
    """Key normalization only: NFKC, collapsed whitespace, case-folded.

    Punctuation, hyphens and leading zeros are kept. The printed form is
    always stored separately, so nothing is lost by folding case in a key.
    """
    return ' '.join(unicodedata.normalize('NFKC', str(text)).split()).casefold()


def _digest(*parts):
    joined = '\x1f'.join('' if p is None else str(p) for p in parts)
    return hashlib.sha256(joined.encode('utf-8')).hexdigest()[:20]


def is_masked(text):
    return bool(text) and bool(_MASK.search(str(text)))


def _blank(value):
    return value is None or (isinstance(value, str) and not value.strip())


@dataclass
class LoadPlan:
    documents: dict = field(default_factory=dict)   # document_id -> row
    entities: dict = field(default_factory=dict)    # key -> row
    facts: dict = field(default_factory=dict)       # key -> row
    evidence: dict = field(default_factory=dict)    # key -> row
    flagged: list = field(default_factory=list)     # [{record_index, triplet_id, reasons}]
    records_seen: int = 0
    records_accepted: int = 0

    def summary(self):
        reasons = {}
        for item in self.flagged:
            for reason in item['reasons']:
                code = reason.split(':')[0]
                reasons[code] = reasons.get(code, 0) + 1
        basis = {}
        for entity in self.entities.values():
            basis[entity['identity_basis']] = basis.get(entity['identity_basis'], 0) + 1
        return dict(records_seen=self.records_seen, records_accepted=self.records_accepted,
                    records_flagged=len(self.flagged), flagged_by_reason=reasons,
                    documents=len(self.documents), entities=len(self.entities),
                    entities_by_identity_basis=basis, facts=len(self.facts),
                    evidence=len(self.evidence))


def _endpoint_problems(role, endpoint):
    if not isinstance(endpoint, dict):
        return [f'missing_{role}']
    problems = []
    if not _NAME.match(str(endpoint.get('type', ''))):
        problems.append(f'invalid_{role}_type')
    if _blank(endpoint.get('text')):
        problems.append(f'missing_{role}_text')
    if endpoint.get('kind') not in (None, 'entity', 'value'):
        problems.append(f'invalid_{role}_kind')
    ident = endpoint.get('identifier')
    if ident is not None and (not isinstance(ident, dict) or _blank(ident.get('scheme'))
                              or _blank(ident.get('value'))):
        problems.append(f'invalid_{role}_identifier')
    return problems


def validate(record):
    """Return reason codes; an empty list means the record can be loaded."""
    if not isinstance(record, dict):
        return ['not_an_object']
    reasons = _endpoint_problems('subject', record.get('subject'))
    reasons += _endpoint_problems('object', record.get('object'))
    if not _NAME.match(str(record.get('predicate', ''))):
        reasons.append('invalid_predicate')

    prov = record.get('provenance')
    prov = prov if isinstance(prov, dict) else {}
    missing = [name for name in REQUIRED_PROVENANCE if _blank(prov.get(name))]
    if missing:
        reasons.append('missing_provenance:' + ','.join(missing))
    page = prov.get('page')
    if not _blank(page) and (isinstance(page, bool) or not isinstance(page, int) or page < 1):
        reasons.append('invalid_page')

    extraction = record.get('extraction')
    if extraction is not None and not isinstance(extraction, dict):
        reasons.append('invalid_extraction')
    elif extraction and extraction.get('confidence') is not None:
        confidence = extraction['confidence']
        if isinstance(confidence, bool) or not isinstance(confidence, (int, float)) \
                or not 0 <= confidence <= 1:
            reasons.append('invalid_confidence')

    subject = record.get('subject')
    if isinstance(subject, dict) and _is_value(subject):
        reasons.append('subject_is_value')
    return reasons


def _is_value(endpoint):
    kind = endpoint.get('kind')
    if kind:
        return kind == 'value'
    return endpoint.get('type') in DEFAULT_VALUE_TYPES and not endpoint.get('identifier')


def _mention_scope(prov, endpoint, role):
    """Identify one mention: used when an entity must not merge with anything."""
    return _digest(prov['document_id'], prov['page'], prov.get('chunk_id'), prov.get('start'),
                   prov.get('end'), norm(prov['supporting_text']), role, norm(endpoint['text']))


def resolve_entity(endpoint, prov, role, value_scope=None):
    """Choose a merge key and say on what basis it was chosen.

    identifier      explicit printed identifier -> merges across documents
    value           literal, scoped to its subject + predicate + field
    document_local  no identifier -> merges only inside one document
    ambiguous       extractor flagged it -> one node per mention
    redacted        masked content -> one node per mention, never merged
    """
    kind, text = endpoint['type'], endpoint['text']
    ident = endpoint.get('identifier') or {}
    redacted = bool(endpoint.get('redacted')) or is_masked(text) or is_masked(ident.get('value'))
    if redacted:
        basis, key = 'redacted', f"{kind}|redacted|{_mention_scope(prov, endpoint, role)}"
    elif endpoint.get('ambiguous'):
        basis, key = 'ambiguous', f"{kind}|ambiguous|{_mention_scope(prov, endpoint, role)}"
    elif _is_value(endpoint):
        value = endpoint.get('normalized', text)
        basis, key = 'value', f"{kind}|value|{_digest(*value_scope)}|{norm(value)}"
    elif ident:
        basis = 'identifier'
        key = f"{kind}|id|{norm(ident['scheme'])}|{norm(ident['value'])}"
    else:
        basis, key = 'document_local', f"{kind}|doc|{prov['document_id']}|{norm(text)}"
    return dict(key=key, type=kind, name=text, identity_basis=basis,
                identifier_scheme=ident.get('scheme') if basis == 'identifier' else None,
                identifier_value=ident.get('value') if basis == 'identifier' else None,
                normalized=endpoint.get('normalized'), surface_forms=[text])


def build_plan(records):
    plan = LoadPlan()
    for index, record in enumerate(records):
        plan.records_seen += 1
        reasons = validate(record)
        if reasons:
            plan.flagged.append(dict(
                record_index=index,
                triplet_id=record.get('triplet_id') if isinstance(record, dict) else None,
                reasons=reasons))
            continue
        plan.records_accepted += 1
        prov = record['provenance']
        extraction = record.get('extraction') or {}
        predicate, qualifier = record['predicate'], record.get('field')
        fact_scope = record.get('fact_scope')

        document = plan.documents.setdefault(prov['document_id'], dict(document_id=prov['document_id']))
        for name in DOCUMENT_FIELDS:
            if prov.get(name) is not None:
                document.setdefault(name, prov[name])

        subject = resolve_entity(record['subject'], prov, 'subject')
        obj = resolve_entity(record['object'], prov, 'object',
                             value_scope=(subject['key'], predicate, qualifier))
        for entity in (subject, obj):
            known = plan.entities.setdefault(entity['key'], entity)
            known['surface_forms'] = sorted(set(known['surface_forms']) | set(entity['surface_forms']))

        fact_key = 'f_' + _digest(subject['key'], predicate, qualifier, fact_scope, obj['key'])
        plan.facts.setdefault(fact_key, dict(
            key=fact_key, subject_key=subject['key'], object_key=obj['key'], predicate=predicate,
            field=qualifier, fact_scope=fact_scope))

        method = extraction.get('method')
        evidence_key = 'ev_' + _digest(fact_key, prov['document_id'], prov['page'], prov.get('chunk_id'),
                                       prov.get('start'), prov.get('end'),
                                       norm(prov['supporting_text']), method)
        plan.evidence[evidence_key] = dict(
            key=evidence_key, fact_key=fact_key, document_id=prov['document_id'], page=prov['page'],
            chunk_id=prov.get('chunk_id'), supporting_text=prov['supporting_text'],
            start=prov.get('start'), end=prov.get('end'), evidence_match=prov.get('evidence_match'),
            parse_method=prov.get('parse_method'),
            method=method, model=extraction.get('model'), confidence=extraction.get('confidence'),
            triplet_id=record.get('triplet_id'))
    return plan


def read_jsonl(path):
    """Yield one record per non-empty line; unparsable lines become flaggable values."""
    with open(path, encoding='utf-8') as handle:
        for line in handle:
            if not line.strip():
                continue
            try:
                yield json.loads(line)
            except json.JSONDecodeError:
                yield None
