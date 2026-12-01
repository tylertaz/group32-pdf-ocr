def make_hit(chunk, score, rank, method, **extra):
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
    hits_sorted = sorted(hits, key=lambda h: (-h['score'], h['chunk_id']))
    for i, h in enumerate(hits_sorted, 1):
        h['rank'] = i
    return hits_sorted
