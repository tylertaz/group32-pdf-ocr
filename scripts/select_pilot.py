"""Freeze a development-only pilot from locally available files."""
import argparse
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--overwrite', action='store_true')
    args = parser.parse_args()
    output = ROOT / 'data/selection/pilot.json'
    if output.exists() and not args.overwrite:
        print(f'Using frozen pilot: {output}')
        return
    base = ROOT / 'data/raw/strata'
    manifest = json.loads((ROOT / 'data/reference/strata/manifest.json').read_text())
    available = [d for d in manifest['documents'] if (base / d['path']).is_file()]
    group = None
    selected = []
    # Use manifest identifiers only to curate a connected development group.
    # The parser never reads reference metadata or precomputed facts.
    for policy in sorted((d for d in available if d['doc_type'] == 'policy_declarations'), key=lambda d: d['doc_id']):
        policy_ids = [x for x in policy['entity_ids'] if x.startswith(('COM-', 'MOT-', 'HH-'))]
        if not policy_ids:
            continue
        policy_id = policy_ids[0]
        claim = next((d for d in available if d['doc_type'] == 'fnol' and policy_id in d['entity_ids']), None)
        if not claim:
            continue
        claim_id = next(x for x in claim['entity_ids'] if x.startswith('C-'))
        linked = [d for d in available if d['format'] in {'pdf', 'jpg'}
                  and (d['path'].startswith(f'docs/claim/{claim_id}-')
                       or d['path'].startswith(f'docs/policy/{policy_id}-'))]
        if len(linked) >= 6:
            selected = sorted(linked, key=lambda d: d['path'])[:10]
            group = f'{policy_id}/{claim_id}'
            break
    if not selected:
        raise SystemExit('No connected local Strata policy/claim group yet. Rerun after downloads progress.')
    entries = []

    def add(path, doc_id, dataset, doc_type, synthetic, group_id):
        entries.append(dict(document_id=doc_id, dataset=dataset, path=path.relative_to(ROOT).as_posix(),
                            sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                            document_type=doc_type, synthetic=synthetic, split='development', group_id=group_id))

    for d in selected:
        add(base / d['path'], d['doc_id'], 'strata', d['doc_type'], True, group)
    mass = ROOT / 'data/raw/massmutual/proposal.pdf'
    if not mass.exists():
        raise SystemExit('MassMutual proposal is missing.')
    add(mass, 'massmutual-proposal', 'massmutual', 'group_proposal', False, 'massmutual-proposal')
    forms = sorted((ROOT / 'data/raw/funsd/dataset/training_data/images').glob('*.png'))[:5]
    if len(forms) != 5:
        raise SystemExit('Run inventory.py first to unpack FUNSD.')
    for path in forms:
        add(path, f'funsd-{path.stem}', 'funsd', 'form', False, f'funsd-{path.stem}')
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps({'purpose': 'development pilot; not held-out evaluation',
                                 'documents': entries}, indent=2) + '\n')
    print(f'Frozen {len(entries)} documents in {output}; Strata group {group}')


if __name__ == '__main__':
    main()
