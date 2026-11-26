"""Align predictions (parser text) with gold references (corrected text).

Gold offsets index the corrected reference text and predictions index the parser
text, so offsets are never compared. A prediction is matched to the gold record
whose ``linked_input_chunk_ids`` contains its chunk, then by string value:

strict   exact type + NFKC/whitespace-normalised exact text, exact predicate and field
relaxed  case/whitespace/punctuation/currency-insensitive text, exact predicate and
         field (coverage-row parameter normalised the same way). A ``Document``
         subject is the page anchor: any Document-typed subject on the same chunk
         matches it (each chunk has one anchor; FUNSD/MassMutual headings are often
         OCR-damaged or paraphrased in the reference).
endpoint subject + object only (relaxed); used to compare open-ended extraction,
         whose predicates/fields are invented.
"""
import collections

from .common import norm_relaxed, norm_ws

DOCUMENT_ANCHOR = '<document-anchor>'


def gold_by_chunk(references):
    """chunk_id -> {'record': ref, 'triplets': [...], 'entities': [...]}"""
    out = {}
    for ref in references:
        if len(ref['linked_input_chunk_ids']) != 1:
            raise ValueError('Expected exactly one linked input chunk per reference')
        entities = {e['entity_id']: e for e in ref['entities']}
        triplets = []
        for rel in ref['relations']:
            s, o = entities[rel['subject']], entities[rel['object']]
            triplets.append({'subject': s['text'], 'subject_type': s['type'], 'predicate': rel['predicate'],
                             'field': rel.get('field') or '', 'object': o['text'], 'object_type': o['type'],
                             'fact_scope': rel.get('fact_scope'),
                             # A Document anchor matches any anchor under relaxed matching, so only
                             # the object's parser visibility limits recall for anchored triplets.
                             'observable': bool((s['observable_exactly_in_parser_output'] or s['type'] == 'Document')
                                                and o['observable_exactly_in_parser_output'])})
        ents = [{'text': e['text'], 'type': e['type'], 'observable': e['observable_exactly_in_parser_output']}
                for e in ref['entities']]
        out[ref['linked_input_chunk_ids'][0]] = {'record': ref, 'triplets': triplets, 'entities': ents}
    return out


def _field_relaxed(field):
    if field and ':' in field:
        prefix, row = field.split(':', 1)
        return prefix + ':' + norm_relaxed(row)
    return field or ''


def strict_key(t):
    return (norm_ws(t['subject']), t['subject_type'], t['predicate'], t.get('field') or '',
            norm_ws(t['object']), t['object_type'])


def relaxed_key(t):
    subject = DOCUMENT_ANCHOR if t['subject_type'] == 'Document' else norm_relaxed(t['subject'])
    return (subject, t['predicate'], _field_relaxed(t.get('field')), norm_relaxed(t['object']))


def endpoint_key(t):
    subject = DOCUMENT_ANCHOR if t.get('subject_type') == 'Document' else norm_relaxed(t['subject'])
    return (subject, norm_relaxed(t['object']))


def relaxed_noanchor_key(t):
    """Relaxed key without the Document-anchor rule (to count matches that depend on it)."""
    return (norm_relaxed(t['subject']), t['predicate'], _field_relaxed(t.get('field')), norm_relaxed(t['object']))


def pair_noanchor_key(t):
    return (norm_relaxed(t['subject']), norm_relaxed(t['object']))


# 'endpoint' is the pair-level score: (subject value, object value), predicate/field ignored.
KEYS = {'strict': strict_key, 'relaxed': relaxed_key, 'endpoint': endpoint_key,
        'relaxed_noanchor': relaxed_noanchor_key, 'endpoint_noanchor': pair_noanchor_key}


SECOND_PASS = {'relaxed': 'relaxed_noanchor', 'endpoint': 'endpoint_noanchor'}


def match_counts(predicted, gold, mode):
    """Multiset matching. Returns (tp, fp, fn, matched_pred_flags).

    Relaxed and pair (endpoint) matching use two passes: first with the Document-anchor
    key, then, for what is still unmatched, with the exact subject text. A prediction
    whose subject text equals the gold heading therefore matches even if its subject
    type is not Document (fix 2026-11-26: anchor-dependent counts can no longer be negative).
    """
    flags = [False] * len(predicted)
    gold_left = list(range(len(gold)))
    for key in [KEYS[mode]] + ([KEYS[SECOND_PASS[mode]]] if mode in SECOND_PASS else []):
        remaining = collections.defaultdict(list)
        for gi in gold_left:
            remaining[key(gold[gi])].append(gi)
        used = set()
        for pi, p in enumerate(predicted):
            if flags[pi]:
                continue
            bucket = remaining.get(key(p))
            if bucket:
                used.add(bucket.pop())
                flags[pi] = True
        gold_left = [gi for gi in gold_left if gi not in used]
    tp = sum(flags)
    return tp, len(predicted) - tp, len(gold) - tp, flags


def entity_sets(triplets_or_entities, mode, *, from_triplets):
    """mode: strict (type + text), relaxed (type + normalised text), value (normalised text only;
    used for open-ended extraction whose types are invented)."""
    out = set()
    norm = norm_ws if mode == 'strict' else norm_relaxed
    typed = mode != 'value'
    if from_triplets:
        for t in triplets_or_entities:
            out.add((t['subject_type'] if typed else '*', norm(t['subject'])))
            out.add((t['object_type'] if typed else '*', norm(t['object'])))
    else:
        for e in triplets_or_entities:
            out.add((e['type'] if typed else '*', norm(e['text'])))
    return out
