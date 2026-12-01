import math
import numpy as np


def strip_ref(chunk_id):
    return chunk_id[4:] if chunk_id.startswith("REF-") else chunk_id


def twin_key(chunk_id):
    doc, sep, rest = chunk_id.partition(":")
    if doc.endswith("-SCAN"):
        doc = doc[: -len("-SCAN")]
    return doc + sep + rest


def relevance_flags(ranked_ids, gold_ids, twin_aware=False):
    key = twin_key if twin_aware else (lambda x: x)
    gold_keys = {key(strip_ref(g)) for g in gold_ids}
    if not gold_keys:
        raise ValueError("empty gold set: exclude unanswerable questions")
    seen = set()
    flags = []
    for cid in ranked_ids:
        k = key(cid)
        if k in gold_keys and k not in seen:
            seen.add(k)
            flags.append(1)
        else:
            flags.append(0)
    return flags, len(gold_keys)


def recall_at_k(ranked_ids, gold_ids, k, twin_aware=False):
    flags, n_gold = relevance_flags(ranked_ids, gold_ids, twin_aware)
    return sum(flags[:k]) / n_gold


def reciprocal_rank(ranked_ids, gold_ids, twin_aware=False):
    flags, _ = relevance_flags(ranked_ids, gold_ids, twin_aware)
    for i, f in enumerate(flags):
        if f:
            return 1.0 / (i + 1)
    return 0.0


def ndcg_at_k(ranked_ids, gold_ids, k=10, twin_aware=False):
    flags, n_gold = relevance_flags(ranked_ids, gold_ids, twin_aware)
    dcg = sum(f / math.log2(i + 2) for i, f in enumerate(flags[:k]))
    ideal = sum(1.0 / math.log2(i + 2) for i in range(min(n_gold, k)))
    return dcg / ideal


def summarize_latency(ms_values):
    if not ms_values:
        raise ValueError("no latency values")
    arr = np.asarray(ms_values, dtype=float)
    return {
        "mean_ms": float(arr.mean()),
        "p50_ms": float(np.percentile(arr, 50)),
        "p95_ms": float(np.percentile(arr, 95)),
        "max_ms": float(arr.max()),
    }
