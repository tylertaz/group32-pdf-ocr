"""Hybrid method (amendment 2026-11-25): baseline ∪ validated LLM.

All validated baseline triplets are kept. A validated LLM triplet is added only when
its (subject, predicate, field) slot - compared with the same relaxed normalisation
as scoring, Document anchors treated as one page anchor - has no baseline triplet on
that chunk. No new model calls: both inputs are cached/validated outputs.
"""
from .align import relaxed_key


def slot(raw):
    return relaxed_key({**raw, 'field': raw.get('field')})[:3]


def merge(base_validated, llm_validated):
    """Inputs: {chunk_id: (accepted, rejected)}. Returns the merged dict and per-chunk stats."""
    merged, stats = {}, {'from_baseline': 0, 'from_llm': 0, 'llm_skipped_slot_filled': 0}
    for cid in sorted(set(base_validated) | set(llm_validated)):
        b_acc, b_rej = base_validated.get(cid, ([], []))
        l_acc, l_rej = llm_validated.get(cid, ([], []))
        filled = {slot(a['raw']) for a in b_acc}
        added = []
        for a in l_acc:
            if slot(a['raw']) in filled:
                stats['llm_skipped_slot_filled'] += 1
            else:
                added.append({**a, 'hybrid_source': 'llm'})
        stats['from_baseline'] += len(b_acc)
        stats['from_llm'] += len(added)
        merged[cid] = ([{**a, 'hybrid_source': 'baseline'} for a in b_acc] + added, b_rej + l_rej)
    return merged, stats
