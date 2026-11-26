"""Classical baseline: regex rules + spaCy typing + rule-based relation assembly.

Input is one Phase 1 chunk (parser text only). Output is a list of *raw* triplets in
the same shape the LLM extractors produce, so the same validator and evaluator
apply::

    {subject, subject_type, predicate, field, object, object_type, evidence, confidence, rule}

Patterns were written from development chunks only. ``evidence`` is the verbatim
line/sentence that carries the value; the validator recomputes its offsets.
"""
import re

from . import baseline_spacy
from .common import snake

VERSION = 'regex_spacy/v0'

CLAIM_ID = re.compile(r'\bC-\s?\d{4}\b')
POLICY_ID = re.compile(r'\b[A-Z]{2,3}-\d{7}\b')
MONEY = r'\(?[€$£]\s?\d[\d,]*(?:\.\d{2})?\)?'
DATE = r'(?:\d{1,2}/\d{1,2}/\d{2,4}|(?:January|February|March|April|May|June|July|August|September|October|November|December)\s+\d{1,2},\s*\d{4})'
DATE_RE = re.compile(DATE)
MONEY_RE = re.compile(MONEY)
REGISTRATION = re.compile(r'\b[A-Z]{2}-\d{4}-[A-Z]{2}\b')
EMAIL = re.compile(r'[\w.+-]+@[\w-]+\.[\w.]+')
INSURER_LINE = re.compile(r'^[A-Z][\w&.\- ]*\b(?:Insurance|Assurance|Mutual)\b[\w&.\- ]*(?:SE|AG|plc|Ltd|Inc\.?|Company|Co\.)$')

# Known printed labels (development data). label -> (field, object_type)
CLAIM_LABELS = {
    'Line of business': ('line_of_business', 'TextValue'),
    'Insured': ('insured_person', 'Person'),
    'Named insured': ('insured_person', 'Person'),
    'Assigned adjuster': ('adjuster', 'Person'),
    'Adjuster': ('adjuster', 'Person'),
    'Date of loss': ('loss_date', 'Date'),
    'Date reported': ('reported_date', 'Date'),
    'Cause of loss': ('loss_cause', 'TextValue'),
    'Claim status': ('claim_status', 'TextValue'),
    'Disposition': ('disposition', 'TextValue'),
    'Current reserve': ('reserve_amount', 'Money'),
    'Reserve': ('reserve_amount', 'Money'),
    'Paid to date': ('paid_to_date', 'Money'),
    'Phone': ('phone', 'Identifier'),
    'Email': ('email', 'Identifier'),
    'Mailing address': ('mailing_address', 'TextValue'),
    'Annual premium': ('annual_premium', 'Money'),
    'Deductible (per occurrence)': ('deductible', 'Money'),
    'Deductible': ('deductible', 'Money'),
    'Property repair': ('property_repair', 'Money'),
    'Equipment & fixtures': ('equipment_fixtures', 'Money'),
    'Restoration labor': ('restoration_labor', 'Money'),
    'Gross repair estimate': ('gross_estimate', 'Money'),
    'Less policy deductible': ('estimate_deductible', 'Money'),
    'Net claim payable': ('net_payable', 'Money'),
    # MassMutual proposal labels
    'Presented By': ('presenter', 'Person'),
    'Situs State': ('situs_state', 'TextValue'),
    'Proposed Effective Date': ('proposed_effective_date', 'Date'),
    'Product': ('product', 'Product'),
}
_LABELS_SORTED = sorted(CLAIM_LABELS, key=len, reverse=True)
_TYPE_PATTERNS = {'Money': re.compile(r'^' + MONEY + r'$'), 'Date': re.compile(r'^' + DATE + r'$')}


def _lines(text):
    pos = 0
    for raw in text.split('\n'):
        yield pos, raw
        pos += len(raw) + 1


def _clean_value(value, typ):
    value = value.strip().rstrip('.').strip() if typ != 'TextValue' else value.strip()
    if typ == 'Person':
        value = re.sub(r'\s*\([^)]*\)?\s*$', '', value).strip()  # "(liability)"
    if typ == 'Money':
        m = MONEY_RE.search(value)
        value = m.group(0).strip('()') if m else value
    return value


def _value_type(value):
    for typ, pattern in _TYPE_PATTERNS.items():
        if pattern.match(value):
            return typ
    if EMAIL.fullmatch(value):
        return 'Identifier'
    return baseline_spacy.type_of_value(value) or 'TextValue'


def document_subject(text, dataset):
    """(subject_text, subject_type, evidence_line) for the page."""
    lines = [l for _, l in _lines(text)]
    for line in lines:
        m = re.match(r'^\s*Claim number\s+(C-\s?\d{4})\b', line)
        if m:
            return m.group(1), 'Claim', line
    if dataset == 'strata':
        m = CLAIM_ID.search(text)
        if m:
            line = next(l for l in lines if m.group(0) in l)
            return m.group(0), 'Claim', line
        for line in lines:
            m = re.match(r'^\s*Policy number\s+([A-Z]{2,3}-\d{7})\b', line) or re.search(r'Policy\s+([A-Z]{2,3}-\d{7})\b', line)
            if m:
                return m.group(1), 'Policy', line
    for line in lines:  # document anchor: first line with real words
        cleaned = re.sub(r'^[^A-Za-z]+', '', line).strip()
        if len(re.findall(r'[A-Za-z]', cleaned)) >= 4:
            return cleaned, 'Document', line
    return None


def _t(subject, stype, predicate, field, obj, otype, evidence, confidence, rule):
    return {'subject': subject, 'subject_type': stype, 'predicate': predicate, 'field': field,
            'object': obj, 'object_type': otype, 'evidence': evidence, 'confidence': confidence, 'rule': rule}


def extract(chunk, page=None):
    text, dataset = chunk['text'], chunk['dataset']
    anchor = document_subject(text, dataset)
    if not anchor:
        return []
    subj, stype, _ = anchor
    out = []
    add = out.append
    lines = list(_lines(text))
    is_endorsement = 'Endorsement Schedule' in text
    is_letter = 'Claims Department' in text

    # --- insurer
    for _, line in lines[:6]:
        if INSURER_LINE.match(line.strip()):
            add(_t(subj, stype, 'has_field', 'insurer', line.strip(), 'Insurer', line, 0.9, 'insurer_line'))
            break

    # --- labelled lines "Label value" / "Label: value"
    for _, line in lines:
        stripped = line.strip()
        if stype == 'Claim' and (m := re.match(r'^Policy number\s+([A-Z]{2,3}-\d{7})\b', stripped)):
            add(_t(subj, stype, 'under_policy', 'policy_number', m.group(1), 'Policy', line, 0.95, 'label:policy_number'))
            continue
        if m := re.match(r'^Policy period\s+(' + DATE + r')\s+to\s+(' + DATE + r')', stripped):
            add(_t(subj, stype, 'has_field', 'effective_date', m.group(1), 'Date', line, 0.95, 'label:policy_period'))
            add(_t(subj, stype, 'has_field', 'expiry_date', m.group(2), 'Date', line, 0.95, 'label:policy_period'))
            continue
        if m := re.match(r'^Producing agent\s+(.+?)\s+[—-]\s+(.+)$', stripped):
            add(_t(subj, stype, 'has_field', 'agent', m.group(1), 'Person', line, 0.9, 'label:producing_agent'))
            add(_t(subj, stype, 'has_field', 'agency', m.group(2), 'Organization', line, 0.9, 'label:producing_agent'))
            continue
        if is_endorsement and (m := re.match(r'^Named insured:\s*(.+?)\.', stripped)):
            add(_t(subj, stype, 'has_field', 'named_insured_endorsement', m.group(1), 'Person', line, 0.9, 'label:endorsement_insured'))
            continue
        matched = False
        for label in _LABELS_SORTED:
            m = re.match(r'^' + re.escape(label) + r'\s*:?\s+(\S.*)$', stripped)
            if m:
                field, typ = CLAIM_LABELS[label]
                value = _clean_value(m.group(1), typ)
                if typ == 'Money' and not MONEY_RE.search(m.group(1)):
                    break
                if typ == 'Person' and len(value.split()) < 2:  # "Adjuster Report" heading
                    break
                if value:
                    add(_t(subj, stype, 'has_field', field, value, typ, line, 0.95, 'label:' + field))
                matched = True
                break
        if matched:
            continue
        # Generic "Label: value" on a single line (open fallback, lower confidence).
        if m := re.match(r'^([A-Z][A-Za-z /&\'.]{2,40}):\s+(\S.{0,80})$', stripped):
            label, value = m.group(1).strip(), m.group(2).strip()
            if not re.search(r'[A-Za-z0-9]', value) or label.lower().startswith(('re', 'dear')):
                continue
            typ = _value_type(value)
            add(_t(subj, stype, 'has_field', snake(label), _clean_value(value, typ), typ, line, 0.6, 'generic_label'))

    # --- endorsement codes
    if is_endorsement:
        for _, line in lines:
            if re.fullmatch(r'[A-Z][A-Z0-9_]{3,}', line.strip()) and '_' in line:
                add(_t(subj, stype, 'has_field', 'endorsement_code', line.strip(), 'Identifier', line, 0.85, 'endorsement_code'))

    # --- letters (settlement / denial)
    if is_letter:
        for i, (_, line) in enumerate(lines):
            if DATE_RE.fullmatch(line.strip()):
                add(_t(subj, stype, 'has_field', 'letter_date', line.strip(), 'Date', line, 0.85, 'letter_date'))
                nxt = lines[i + 1][1].strip() if i + 1 < len(lines) else ''
                if nxt and len(nxt.split()) <= 5 and not re.search(r'\d', nxt):
                    add(_t(subj, stype, 'has_field', 'recipient', nxt, 'Person', nxt, 0.8, 'letter_recipient'))
                break
        sentence_rules = [
            (r'Re:\s*(?:Settlement of|Determination on) claim\s+C-\s?\d{4}\s+under policy\s+([A-Z]{2,3}-\d{7})', 'under_policy', 'policy_number', 'Policy', 0.95),
            (r'your\s+\w+\s+claim\s+for\s+the\s+(.+?)\s+loss', 'has_field', 'loss_cause_letter', 'TextValue', 0.85),
            (r'occurred\s+on\s+(' + DATE + r')', 'has_field', 'loss_date', 'Date', 0.85),
            (r'payment\s+of\s+(' + MONEY + r')', 'has_field', 'settlement_amount', 'Money', 0.9),
            (r'net\s+of\s+your\s+(' + MONEY + r')\s+policy\s+deductible', 'has_field', 'settlement_deductible', 'Money', 0.9),
            (r'has\s+been\s+(approved\s+and\s+resolved)', 'has_field', 'settlement_status', 'TextValue', 0.85),
            (r'The\s+basis\s+for\s+this\s+determination\s+is\s+that\s+(.+?)\.', 'has_field', 'denial_reason', 'TextValue', 0.85),
            (r'Sincerely,\s*\n\s*([^\n]+)', 'has_field', 'signing_adjuster', 'Person', 0.85),
        ]
        for pattern, predicate, field, typ, conf in sentence_rules:
            m = re.search(pattern, text)
            if m:
                add(_t(subj, stype, predicate, field, _clean_value(m.group(1), typ), typ, m.group(0), conf, 'letter:' + field))

    # --- motor accident statement
    if 'ACCIDENT STATEMENT' in text.upper():
        m = re.search(r'(' + DATE + r')\s+(.+?)\s+([A-Z][\w\- ]+\s\([A-Za-z ]+\))\s+([A-Z]{2,3}-\d{7})', text)
        if m:
            ev = m.group(0)
            add(_t(subj, stype, 'has_field', 'accident_date', m.group(1), 'Date', ev, 0.85, 'accident_row'))
            add(_t(subj, stype, 'has_field', 'accident_cause', m.group(2), 'TextValue', ev, 0.8, 'accident_row'))
            add(_t(subj, stype, 'has_field', 'accident_location', m.group(3), 'TextValue', ev, 0.8, 'accident_row'))
            add(_t(subj, stype, 'has_field', 'accident_policy', m.group(4), 'Policy', ev, 0.85, 'accident_row'))
            add(_t(subj, stype, 'under_policy', 'policy_number', m.group(4), 'Policy', ev, 0.85, 'accident_row'))
        if m := REGISTRATION.search(text):
            add(_t(subj, stype, 'has_field', 'registration', m.group(0), 'Identifier', m.group(0), 0.85, 'registration'))
        if m := re.search(r'[A-Z][A-Za-z]+(?: [A-Za-z0-9]+){0,3} \(\d{4}, [a-z]+\)', text):
            add(_t(subj, stype, 'has_field', 'vehicle', m.group(0), 'Vehicle', m.group(0), 0.8, 'vehicle'))
        if m := re.search(r'No third party involved\.?', text):
            add(_t(subj, stype, 'has_field', 'third_party', m.group(0), 'TextValue', m.group(0), 0.8, 'third_party'))
        if m := re.search(r'DRIVER\s*\n(?:No third party involved\.?\s*\n)?([A-Z][^\n]+)', text):
            name = m.group(1).replace('No third party involved.', '').strip()
            add(_t(subj, stype, 'has_field', 'driver', name, 'Person', m.group(0), 0.75, 'driver'))

    # --- coverage schedules: rows after a "Coverage ... Limit" header
    if stype == 'Policy':
        in_table, has_deductible_col = False, False
        for _, line in lines:
            stripped = line.strip()
            if re.match(r'^Coverage\s+Limit', stripped):
                in_table, has_deductible_col = True, 'Deductible' in stripped
                continue
            if in_table:
                m = re.match(r'^(.+?)\s+(' + MONEY + r')(?:\s+(' + MONEY + r'))?$', stripped)
                if not m:
                    in_table = False
                    continue
                row = m.group(1)
                add(_t(subj, stype, 'provides_coverage', 'coverage:' + row, row, 'Coverage', line, 0.9, 'schedule_row'))
                add(_t(row, 'Coverage', 'limit', 'limit:' + row, m.group(2), 'Money', line, 0.9, 'schedule_row'))
                if m.group(3) and has_deductible_col:
                    add(_t(row, 'Coverage', 'deductible', 'coverage_deductible:' + row, m.group(3), 'Money', line, 0.9, 'schedule_row'))

    # --- proposal ratings / ratings date
    for _, line in lines:
        if m := re.match(r'^(A\.M\. Best|Fitch Ratings|Moody\'s Investors Service|Standard & Poor\'s)\s+([A-Za-z]{1,3}[+\-0-9]*)$', line.strip()):
            add(_t(subj, stype, 'has_field', 'rating:' + m.group(1), m.group(2), 'TextValue', line, 0.85, 'rating'))
    if m := re.search(r'ratings are as of (' + DATE + r')', text):
        add(_t(subj, stype, 'has_field', 'ratings_date', m.group(1), 'Date', m.group(0), 0.85, 'ratings_date'))
    return out


def entity_mentions(chunk):
    """spaCy + regex entity mentions (used for the entity-level baseline report)."""
    text = chunk['text']
    found = [(s, e, t, typ, 'spacy:' + lab) for s, e, t, typ, lab in baseline_spacy.entities(text)]
    for pattern, typ in ((CLAIM_ID, 'Claim'), (POLICY_ID, 'Policy'), (MONEY_RE, 'Money'), (DATE_RE, 'Date'),
                         (REGISTRATION, 'Identifier'), (EMAIL, 'Identifier')):
        found += [(m.start(), m.end(), m.group(0), typ, 'regex') for m in pattern.finditer(text)]
    return found
