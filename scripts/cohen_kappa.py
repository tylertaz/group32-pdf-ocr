"""Cohen's kappa between two independently filled annotation sheets.

    python scripts/cohen_kappa.py reports/audit/double_annotation_20pct_annotator1.csv \
                                  reports/audit/double_annotation_20pct_annotator2.csv

Prints 'pending' until both sheets have labels on the same items. Never reports a
kappa computed from fewer than all items labelled by both annotators without saying so.
"""
import collections
import csv
import json
import sys

VALID = ('supported', 'inferable', 'unsupported')


def kappa(a, b):
    n = len(a)
    po = sum(x == y for x, y in zip(a, b)) / n
    ca, cb = collections.Counter(a), collections.Counter(b)
    pe = sum(ca[k] * cb[k] for k in set(ca) | set(cb)) / (n * n)
    return 1.0 if pe == 1 else (po - pe) / (1 - pe), po


def load(path):
    return {r['item_id']: r['label'].strip().lower() for r in csv.DictReader(open(path, encoding='utf-8'))}


def main():
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    a, b = load(sys.argv[1]), load(sys.argv[2])
    both = sorted(k for k in a if a[k] and b.get(k))
    if not both:
        print(json.dumps({'status': 'pending', 'items': len(a), 'labelled_by_both': 0}))
        return
    for k in both:
        if a[k] not in VALID or b[k] not in VALID:
            sys.exit(f'Invalid label on item {k}; use one of {VALID}')
    k, po = kappa([a[i] for i in both], [b[i] for i in both])
    print(json.dumps({'status': 'complete' if len(both) == len(a) else 'partial', 'items': len(a),
                      'labelled_by_both': len(both), 'observed_agreement': round(po, 4), 'cohen_kappa': round(k, 4)}, indent=1))


if __name__ == '__main__':
    main()
