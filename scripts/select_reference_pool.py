"""Extend the 20-page pilot with 10 clean/scan pairs from distinct claims.

The extension is development reference data, not a held-out test set. Template
families overlap the pilot, so no out-of-template generalization is claimed.
"""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main():
    output = ROOT/'data/selection/reference_pool.json'
    if output.exists():
        print(f'Using frozen reference pool: {output}')
        return
    pilot = json.loads((ROOT/'data/selection/pilot.json').read_text())['documents']
    manifest = json.loads((ROOT/'data/reference/strata/manifest.json').read_text())['documents']
    by_id = {d['doc_id']: d for d in manifest}
    used_claims = {'C-1047'}
    extension = []
    for kind, count in [('fnol_scanned', 3), ('settlement_letter_scanned', 3),
                        ('denial_letter_scanned', 2), ('accident_statement_scanned', 2)]:
        chosen = 0
        for scan in sorted((d for d in manifest if d['doc_type'] == kind), key=lambda d: d['doc_id']):
            clean = by_id.get(scan.get('scanned_of'))
            claim = next((x for x in scan.get('entity_ids', []) if x.startswith('C-')), None)
            if not clean or claim in used_claims:
                continue
            if not all((ROOT/'data/raw/strata'/d['path']).is_file() for d in [clean, scan]):
                continue
            for d in [clean, scan]:
                path = ROOT/'data/raw/strata'/d['path']
                extension.append(dict(document_id=d['doc_id'], dataset='strata',
                                      path=path.relative_to(ROOT).as_posix(), sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                                      document_type=d['doc_type'], synthetic=True, split='development', group_id=claim))
            used_claims.add(claim)
            chosen += 1
            if chosen == count:
                break
        if chosen != count:
            raise SystemExit(f'Insufficient local pairs for {kind}')
    output.write_text(json.dumps({'purpose': '40-page development reference pool; not held-out evaluation',
                                 'documents': pilot+extension}, indent=2)+'\n')
    (output.parent/'reference_extension.json').write_text(json.dumps({'purpose': 'additional development reference pairs',
                                                                   'documents': extension}, indent=2)+'\n')
    print(f'Frozen {len(extension)} additional one-page documents; total reference pool 40 pages.')


if __name__ == '__main__':
    main()
