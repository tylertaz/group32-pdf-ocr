"""Build config/ontology_insurance.json and config/prompts/fewshot_v1.json from DEVELOPMENT data only.

Few-shot examples use the parser text of three development chunks and the
development reference triplets whose values are observable in that parser text;
evidence is the parser-text line that contains the value. These chunks are
excluded from development scoring for every method (FEWSHOT_CHUNKS).
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.extraction import common as C, ontology as O  # noqa: E402
from src.extraction.align import gold_by_chunk  # noqa: E402
from src.extraction.validator import locate  # noqa: E402

FEWSHOT_CHUNKS = ['DOC-C-1047-FNOL:p1:c1', 'DOC-COM-0000012-SCHEDULE:p1:c1', 'DOC-C-1005-SETTLEMENT:p1:c1']
CONFIDENCE = 0.95  # example confidence shown to the model (development choice, documented)


def evidence_line(text, value):
    hit = locate(value, text)
    if not hit:
        return None
    start = text.rfind('\n', 0, hit[0]) + 1
    end = text.find('\n', hit[1])
    return text[start:end if end >= 0 else len(text)]


def main():
    dev = C.load_references('development')
    onto = O.build(dev)
    O.save(onto)
    chunks = {c['chunk_id']: c for c in C.load_chunks('development')}
    gold = gold_by_chunk(dev)
    examples = []
    for cid in FEWSHOT_CHUNKS:
        chunk, entry = chunks[cid], gold[cid]
        triplets = []
        for g in entry['triplets']:
            if not g['observable']:
                continue
            ev = evidence_line(chunk['text'], g['object'])
            if ev is None or locate(g['subject'], chunk['text']) is None:
                continue
            triplets.append({k: g[k] for k in ('subject', 'subject_type', 'predicate', 'field', 'object', 'object_type')}
                            | {'evidence': ev, 'confidence': CONFIDENCE})
        examples.append({'chunk_id': cid, 'dataset': chunk['dataset'], 'split': chunk['split'], 'text': chunk['text'], 'triplets': triplets})
    out = {'version': 1, 'source': 'development chunks only', 'fewshot_chunks': FEWSHOT_CHUNKS, 'examples': examples}
    (C.CONFIG / 'prompts' / 'fewshot_v1.json').write_text(json.dumps(out, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
    # v2: same examples without the constant example confidence (v1 runs showed models copy it).
    # Evidence becomes a one-element list (v2 allows 1-3 verbatim spans; amendment 2026-11-25).
    v2 = {**out, 'version': 2, 'examples': [{**e, 'triplets': [{**{k: v for k, v in t.items() if k != 'confidence'}, 'evidence': [t['evidence']]}
                                                               for t in e['triplets']]} for e in examples]}
    (C.CONFIG / 'prompts' / 'fewshot_v2.json').write_text(json.dumps(v2, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
    print('ontology fields:', len(onto['insurance']['fields']), '+', len(onto['form']['fields']),
          '| few-shot triplets:', [len(e['triplets']) for e in examples])


if __name__ == '__main__':
    main()
