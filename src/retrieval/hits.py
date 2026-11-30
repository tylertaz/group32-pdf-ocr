'''
Common hit result structure for Phase 4 retrieval.
'''

def make_hit(chunk, score, rank, method, **extra):
    '''
    Create a hit dict with required and extra fields.
    Required: chunk_id, score (float), rank (1-based int), method, document_id, group_id, page, dataset, split, synthetic, text.
    Extra keyword arguments are added as extra keys.
    '''
    hit = {
        'chunk_id': chunk['chunk_id'],
        'score': float(score),
        'rank': int(rank),
        'method': method,
        'document_id': chunk['document_id'],
        'group_id': chunk['group_id'],
        'page': chunk['page'],
        'dataset': chunk['dataset'],
        'split': chunk['split'],
        'synthetic': chunk['synthetic'],
        'text': chunk['text'],
    }
    hit.update(extra)
    return hit


def sort_hits(hits):
    '''
    Sort hits by score descending, then chunk_id ascending, then re-assign ranks 1..n (stable sort, no deduplication).
    '''
    hits_sorted = sorted(hits, key=lambda h: (-h['score'], h['chunk_id']))
    for i, h in enumerate(hits_sorted, 1):
        h['rank'] = i
    return hits_sorted
