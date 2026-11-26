"""Grounding / hallucination validator.

A raw triplet is accepted only if every check passes. All failing checks are
recorded (``reasons``, in check order); ``reason`` is the first. Offsets of the
evidence are always recomputed from the chunk text, never taken from the model.

Check order:
 1 invalid_json              record is not a JSON object with the required string/number fields
 2 type_not_in_ontology      subject_type / object_type not an ontology type
 3 predicate_not_in_ontology predicate not in ontology
 4 field_not_in_vocabulary   field not expressible for that predicate (closed vocab + families)
 5 low_confidence            confidence < threshold (or not a number in [0,1])
 6 evidence_not_found        any evidence span not found in the chunk (exact, then NFKC/whitespace-normalised).
                             Evidence is a string or (amendment 2026-11-25) a list of 1-3 strings, each located
                             independently; offsets are recomputed for every span
 7 subject_not_in_chunk      subject surface string absent from chunk
 8 object_not_in_chunk       object surface string absent from chunk
 9 placeholder_or_masked     masked / redacted / template placeholder value
10 duplicate                 same (subject, predicate, field, object) already accepted for this chunk

``grounding_only=True`` skips checks 2-4 (used for open-ended extraction so its
grounding can be compared; ontology conformance is then reported separately).
"""
import re
import unicodedata

from . import ontology as ont
from .common import norm_relaxed, norm_ws

REQUIRED = ('subject', 'subject_type', 'predicate', 'object', 'object_type', 'evidence')
REASONS = ('invalid_json', 'type_not_in_ontology', 'predicate_not_in_ontology', 'field_not_in_vocabulary',
           'low_confidence', 'evidence_not_found', 'subject_not_in_chunk', 'object_not_in_chunk',
           'placeholder_or_masked', 'duplicate')
GROUNDING_REASONS = ('evidence_not_found', 'subject_not_in_chunk', 'object_not_in_chunk')
MASK = re.compile(r'(?:X{3,}|\*{3,}|#{3,}|\[REDACTED\]|\[MASKED\]|<[^>]{1,30}>|_{4,}|\bREDACTED\b|\bN/?A\b$)', re.I)


def _normalised_with_map(text):
    """NFKC + whitespace-collapse ``text``; return (normalised, index_map) where
    index_map[i] is the original index of normalised char i."""
    out, index = [], []
    prev_space = True
    for i, ch in enumerate(text):
        for n in unicodedata.normalize('NFKC', ch):
            if n.isspace():
                if prev_space:
                    continue
                out.append(' ')
                index.append(i)
                prev_space = True
            else:
                out.append(n)
                index.append(i)
                prev_space = False
    while out and out[-1] == ' ':
        out.pop()
        index.pop()
    return ''.join(out), index


def locate(needle, text):
    """Find ``needle`` in ``text``. Returns (start, end, mode) with exact original
    offsets, mode in {'exact', 'normalized'}; or None."""
    if not needle or not needle.strip():
        return None
    pos = text.find(needle)
    if pos >= 0:
        return pos, pos + len(needle), 'exact'
    norm_text, index = _normalised_with_map(text)
    norm_needle = norm_ws(needle)
    if not norm_needle:
        return None
    pos = norm_text.find(norm_needle)
    if pos < 0:
        return None
    start = index[pos]
    end = index[pos + len(norm_needle) - 1] + 1
    return start, end, 'normalized'


def surface_in(value, text):
    """Surface string present in text: exact / whitespace-normalised / case-insensitive."""
    hit = locate(value, text)
    if hit:
        return hit[2]
    if norm_ws(value).casefold() in norm_ws(text).casefold():
        return 'casefold'
    return None


def _plain(text):
    text = unicodedata.normalize('NFKC', text or '').casefold()
    return ' '.join(''.join(ch if ch.isalnum() else ' ' for ch in text).split())


def contains(haystack, needle):
    """Does the evidence span contain the value (case/space/punctuation-insensitive)?"""
    n = _plain(needle)
    return bool(n) and f' {n} ' in f' {_plain(haystack)} '


def _is_number(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def triplet_key(t):
    return (norm_relaxed(t.get('subject', '')), t.get('predicate'), t.get('field') or '', norm_relaxed(t.get('object', '')))


MAX_SPANS = 3


def _evidence_spans(evidence, multi_span):
    """Normalise ``evidence`` to a list of strings, or None if malformed.
    multi_span=True (amendment 2026-11-25): a list of 1-3 strings, each located independently.
    multi_span=False (original rule): exactly one string (a one-element list is accepted as that string)."""
    if isinstance(evidence, str):
        return [evidence] if evidence.strip() else None
    if isinstance(evidence, list) and 1 <= len(evidence) <= MAX_SPANS and all(isinstance(e, str) and e.strip() for e in evidence):
        return evidence if (multi_span or len(evidence) == 1) else 'too_many'
    return None


def validate_chunk(raw_triplets, chunk, ontologies, threshold, *, grounding_only=False, json_failed=False, multi_span=True):
    """Validate all raw triplets of one chunk. Returns (accepted, rejected)."""
    text = chunk['text']
    onto = ont.for_dataset(ontologies, chunk['dataset'])
    accepted, rejected, seen = [], [], set()
    if json_failed:
        rejected.append({'raw': None, 'reasons': ['invalid_json'], 'reason': 'invalid_json'})
        return accepted, rejected
    for raw in raw_triplets:
        reasons, info = [], {}
        spans = _evidence_spans(raw.get('evidence'), multi_span) if isinstance(raw, dict) else None
        if not isinstance(raw, dict) or spans is None \
                or any(not isinstance(raw.get(k), str) or not raw.get(k).strip() for k in REQUIRED if k != 'evidence') \
                or not (raw.get('field') is None or isinstance(raw.get('field'), str)):
            rejected.append({'raw': raw, 'reasons': ['invalid_json'], 'reason': 'invalid_json'})
            continue
        if not grounding_only:
            if raw['subject_type'] not in onto['types'] or raw['object_type'] not in onto['types']:
                reasons.append('type_not_in_ontology')
            if raw['predicate'] not in onto['predicates']:
                reasons.append('predicate_not_in_ontology')
            elif not ont.field_allowed(onto, raw['predicate'], raw.get('field')):
                reasons.append('field_not_in_vocabulary')
        conf = raw.get('confidence')
        if not _is_number(conf) or not 0 <= conf <= 1 or conf < threshold:
            reasons.append('low_confidence')
        hits = [locate(e, text) for e in spans] if spans != 'too_many' else [None]
        if any(h is None for h in hits):
            reasons.append('evidence_not_found')
        else:
            found = [{'start': h[0], 'end': h[1], 'match': h[2], 'text': text[h[0]:h[1]]} for h in hits]
            primary = next((f for f in found if contains(f['text'], raw['object'])), found[0])
            info.update(start=primary['start'], end=primary['end'], evidence_match=primary['match'],
                        evidence_text=primary['text'], spans=found,
                        evidence_match_any_normalized=any(f['match'] == 'normalized' for f in found))
        subject_mode = surface_in(raw['subject'], text)
        object_mode = surface_in(raw['object'], text)
        if not subject_mode:
            reasons.append('subject_not_in_chunk')
        if not object_mode:
            reasons.append('object_not_in_chunk')
        info.update(subject_match=subject_mode, object_match=object_mode)
        if MASK.search(raw['object']) or MASK.search(raw['subject']):
            reasons.append('placeholder_or_masked')
        key = triplet_key(raw)
        if not reasons and key in seen:
            reasons.append('duplicate')
        if reasons:
            rejected.append({'raw': raw, 'reasons': reasons, 'reason': reasons[0], **info})
        else:
            seen.add(key)
            accepted.append({'raw': raw, **info,
                             'object_in_evidence': any(contains(f['text'], raw['object']) for f in info['spans'])})
    return accepted, rejected
