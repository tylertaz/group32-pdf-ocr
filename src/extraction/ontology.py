"""Minimal Phase 2 ontologies: one for insurance (Strata + MassMutual), one for forms (FUNSD).

The field vocabulary is derived from *development* references only. Coverage rows,
rating agencies and dividend-illustration years are parameterised families, so
the vocabulary can express an unseen row label without listing it. Test-only
field names are never read (see ``vocabulary_ceiling`` in the evaluator).
"""
import collections
import json
import re

from .common import CONFIG, snake

INSURANCE_TYPES = {
    'Document': 'Anchor for a page without a claim/policy identifier (proposal page, heading).',
    'Policy': 'Insurance policy identified by a printed policy number.',
    'Claim': 'Claim identified by a printed claim number.',
    'Person': 'Named natural person (insured, adjuster, agent, driver, recipient).',
    'Insurer': 'Insurance carrier named on the document.',
    'Organization': 'Other named organisation (agency, employer).',
    'Product': 'Named insurance product.',
    'Coverage': 'A coverage row / benefit named on a schedule or proposal.',
    'Money': 'Amount with or without printed currency.',
    'Date': 'Date exactly as printed (day/month order is not resolved).',
    'Vehicle': 'Vehicle description.',
    'Identifier': 'Other printed identifier (phone, email, registration, endorsement code).',
    'TextValue': 'Short stated value (status, cause, address, term).',
    'Number': 'Bare count or quantity.',
}
FORM_TYPES = {k: INSURANCE_TYPES[k] for k in
              ('Document', 'Person', 'Organization', 'Product', 'Money', 'Date', 'Identifier', 'TextValue', 'Number')}
FORM_TYPES['Document'] = 'The form, anchored by its printed title.'
FORM_TYPES['Organization'] = 'Named organisation on the form.'

INSURANCE_PREDICATES = {
    'has_field': {'domain': ['Claim', 'Policy', 'Document'], 'range': '*',
                  'description': 'The stated field value belongs to the subject record; `field` names the role.'},
    'under_policy': {'domain': ['Claim'], 'range': ['Policy'], 'field': 'policy_number',
                     'description': 'A claim explicitly identifies its policy number.'},
    'provides_coverage': {'domain': ['Policy'], 'range': ['Coverage'], 'field_family': 'coverage:<row>',
                          'description': 'A schedule/declarations page lists this coverage row.'},
    'limit': {'domain': ['Coverage'], 'range': ['Money'], 'field_family': 'limit:<row>',
              'description': 'The limit printed on this coverage row.'},
    'deductible': {'domain': ['Coverage'], 'range': ['Money'], 'field_family': 'coverage_deductible:<row>',
                   'description': 'The deductible printed on this coverage row.'},
}
FORM_PREDICATES = {
    'has_field': {'domain': ['Document'], 'range': '*',
                  'description': 'A filled form field; `field` is the snake_case printed label.'},
}
# Families: prefix -> regex for the parameter.
FAMILIES = {
    'coverage:': r'.+', 'limit:': r'.+', 'coverage_deductible:': r'.+', 'rating:': r'.+',
}
FAMILY_PATTERNS = [r'^dividend_paid_\d{4}_for_purchase_\d{4}$']
_PREDICATE_FOR_FAMILY = {'coverage:': 'provides_coverage', 'limit:': 'limit', 'coverage_deductible:': 'deductible'}


def family_of(field):
    for prefix in FAMILIES:
        if field.startswith(prefix):
            return prefix + '<row>' if prefix != 'rating:' else 'rating:<agency>'
    for pattern in FAMILY_PATTERNS:
        if re.match(pattern, field):
            return 'dividend_paid_<year>_for_purchase_<year>'
    return None


def build(dev_references):
    """Build both ontologies from development references only."""
    if any(r['split'] != 'development' for r in dev_references):
        raise ValueError('Ontology must be built from development references only')
    stats = {'insurance': collections.defaultdict(lambda: {'range': collections.Counter(), 'domain': collections.Counter(), 'predicate': collections.Counter(), 'count': 0}),
             'form': collections.defaultdict(lambda: {'range': collections.Counter(), 'domain': collections.Counter(), 'predicate': collections.Counter(), 'count': 0})}
    for ref in dev_references:
        name = 'form' if ref['dataset'] == 'funsd' else 'insurance'
        entities = {e['entity_id']: e for e in ref['entities']}
        for rel in ref['relations']:
            field = rel.get('field')
            key = family_of(field) or field
            entry = stats[name][key]
            entry['range'][entities[rel['object']]['type']] += 1
            entry['domain'][entities[rel['subject']]['type']] += 1
            entry['predicate'][rel['predicate']] += 1
            entry['count'] += 1

    def finish(table):
        return {field: {'range': sorted(e['range']), 'domain': sorted(e['domain']),
                        'predicate': e['predicate'].most_common(1)[0][0], 'dev_count': e['count']}
                for field, e in sorted(table.items())}

    insurance = {
        'name': 'group32-insurance', 'version': 1, 'datasets': ['strata', 'massmutual'],
        'types': INSURANCE_TYPES, 'predicates': INSURANCE_PREDICATES,
        'fields': finish(stats['insurance']), 'field_vocabulary': 'closed',
        'families': sorted({family_of(f) for f in stats['insurance'] if family_of(f)} | {f for f in stats['insurance'] if '<' in f}),
        'source': 'development references only (extraction_development.jsonl)',
    }
    form = {
        'name': 'group32-form', 'version': 1, 'datasets': ['funsd'],
        'types': FORM_TYPES, 'predicates': FORM_PREDICATES,
        'fields': finish(stats['form']), 'field_vocabulary': 'open_snake_case_label',
        'source': 'development references only; open vocabulary = snake_case of the printed label',
    }
    return {'insurance': insurance, 'form': form}


def save(ontologies, path=None):
    path = path or CONFIG / 'ontology_insurance.json'
    path.write_text(json.dumps(ontologies, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
    return path


def load(path=None):
    path = path or CONFIG / 'ontology_insurance.json'
    return json.loads(path.read_text(encoding='utf-8'))


def for_dataset(ontologies, dataset):
    return ontologies['form'] if dataset == 'funsd' else ontologies['insurance']


_SNAKE = re.compile(r'^[a-z0-9]+(?:_[a-z0-9]+)*$')


def field_allowed(ontology, predicate, field):
    """Is (predicate, field) expressible in this ontology?"""
    if predicate not in ontology['predicates']:
        return False
    spec = ontology['predicates'][predicate]
    if 'field' in spec:
        return field == spec['field']
    if 'field_family' in spec:
        prefix = spec['field_family'].split('<')[0]
        return bool(field) and field.startswith(prefix) and len(field) > len(prefix)
    if not field:
        return False
    if ontology['field_vocabulary'] == 'open_snake_case_label':
        return bool(_SNAKE.match(field))
    if field in ontology['fields']:
        return ontology['fields'][field]['predicate'] == predicate
    family = family_of(field)
    return family is not None and family in ontology['fields'] and ontology['fields'][family]['predicate'] == predicate


def range_for(ontology, field):
    entry = ontology['fields'].get(field) or ontology['fields'].get(family_of(field) or '')
    return entry['range'] if entry else None


def field_row(field):
    """'limit:Building' -> 'Building'."""
    return field.split(':', 1)[1] if field and ':' in field else None


def label_to_field(label):
    return snake(label)
