"""Shared paths, loaders and string normalisation for Phase 2.

Extraction code may only read ``ingestion/`` files. Reference loaders live here so
the evaluator and the dev-only ontology builder can use them, but they refuse the
test split unless the caller passes ``allow_test=True`` (only the frozen evaluator
does that).
"""
import hashlib
import json
import re
import unicodedata
from decimal import Decimal, InvalidOperation
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HANDOFF = ROOT / 'data' / 'handoff' / 'phase1'
CHUNKS = HANDOFF / 'ingestion' / 'chunks.jsonl'
PAGES = HANDOFF / 'ingestion' / 'pages.jsonl'
REFERENCES = {
    'development': HANDOFF / 'evaluation' / 'extraction_development.jsonl',
    'test': HANDOFF / 'evaluation' / 'extraction_test.jsonl',
}
CONFIG = ROOT / 'config'
OUT = ROOT / 'data' / 'processed' / 'extraction'
REPORTS = ROOT / 'reports'
SPLITS = ('development', 'test')
DATASETS = ('strata', 'massmutual', 'funsd')
# Copied from each Phase 1 chunk onto every Phase 2 record.
CARRY = ('dataset', 'split', 'group_id', 'synthetic')


def read_jsonl(path):
    with open(path, encoding='utf-8') as handle:
        return [json.loads(line) for line in handle if line.strip()]


def write_jsonl(path, records):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, 'w', encoding='utf-8') as handle:
        for record in records:
            handle.write(json.dumps(record, ensure_ascii=False, sort_keys=True) + '\n')


def write_json(path, obj):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=1, sort_keys=True) + '\n', encoding='utf-8')


def sha256_file(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def sha256_text(text):
    return hashlib.sha256(text.encode('utf-8')).hexdigest()


def load_chunks(split=None):
    chunks = read_jsonl(CHUNKS)
    return [c for c in chunks if split in (None, 'all', c['split'])]


def load_references(split, *, allow_test=False):
    if split not in SPLITS:
        raise ValueError(f'Unknown split {split!r}')
    if split == 'test' and not allow_test:
        raise PermissionError('Test references are sealed; only the frozen evaluator may read them')
    return read_jsonl(REFERENCES[split])


# ---------------------------------------------------------------- normalisation

_WS = re.compile(r'\s+')
_MONEY = re.compile(r'^\(?\s*(?:[€$£]|EUR|USD|GBP)\s*\(?\s*([0-9][0-9.,\s]*)\)?\s*$|^\(?([0-9][0-9.,]*)\s*(?:[€$£]|EUR|USD)\)?$', re.I)


def norm_ws(text):
    """Unicode NFKC + whitespace collapse. Used for 'strict' comparisons."""
    return _WS.sub(' ', unicodedata.normalize('NFKC', text or '')).strip()


def money_value(text):
    """Return a canonical decimal string for a currency amount, else None."""
    match = _MONEY.match(norm_ws(text))
    if not match:
        return None
    digits = (match.group(1) or match.group(2) or '').replace(' ', '')
    if ',' in digits and '.' in digits and digits.rfind(',') > digits.rfind('.'):
        digits = digits.replace('.', '').replace(',', '.')  # 2.500,00
    else:
        digits = digits.replace(',', '')
    try:
        return format(Decimal(digits).quantize(Decimal('0.01')), 'f')
    except InvalidOperation:
        return None


def norm_relaxed(text):
    """Case, whitespace, punctuation and currency-format insensitive form."""
    value = money_value(text)
    if value is not None:
        return 'money:' + value
    text = unicodedata.normalize('NFKC', text or '').casefold()
    text = ''.join(ch if (ch.isalnum() or ch.isspace()) else ' ' for ch in text)
    return _WS.sub(' ', text).strip()


def snake(label):
    label = unicodedata.normalize('NFKC', label).casefold()
    label = re.sub(r'[^0-9a-z]+', '_', label)
    return label.strip('_')
