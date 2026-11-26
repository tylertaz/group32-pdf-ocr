"""Summarise the filled-in audit sheet: python scripts/score_audit.py [reports/audit/accepted_sample_100.csv]

Prints per-dataset label counts and the supported rate with a Wilson 95% interval.
Prints 'pending' (and exits 0) while the label column is still empty.
"""
import collections
import csv
import json
import math
import sys
from pathlib import Path

VALID = {'supported', 'inferable', 'unsupported'}


def wilson(k, n, z=1.96):
    if not n:
        return None
    p = k / n
    centre = (p + z * z / (2 * n)) / (1 + z * z / n)
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return [round(centre - half, 4), round(centre + half, 4)]


def main():
    path = Path(sys.argv[1] if len(sys.argv) > 1 else 'reports/audit/accepted_sample_100.csv')
    rows = list(csv.DictReader(open(path, encoding='utf-8')))
    labelled = [r for r in rows if r['label'].strip()]
    if not labelled:
        print(json.dumps({'file': str(path), 'status': 'pending', 'rows': len(rows), 'labelled': 0}))
        return
    bad = [r['item_id'] for r in labelled if r['label'].strip().lower() not in VALID]
    if bad:
        sys.exit(f'Invalid labels on items {bad}; use one of {sorted(VALID)}')
    out = {'file': str(path), 'rows': len(rows), 'labelled': len(labelled), 'by_dataset': {}}
    for ds in sorted({r['dataset'] for r in labelled}):
        sub = [r['label'].strip().lower() for r in labelled if r['dataset'] == ds]
        c = collections.Counter(sub)
        out['by_dataset'][ds] = {'n': len(sub), **{k: c[k] for k in sorted(VALID)},
                                 'supported_rate': round(c['supported'] / len(sub), 4),
                                 'supported_rate_wilson95': wilson(c['supported'], len(sub)),
                                 'unsupported_rate': round(c['unsupported'] / len(sub), 4),
                                 'unsupported_rate_wilson95': wilson(c['unsupported'], len(sub))}
    print(json.dumps(out, indent=1))


if __name__ == '__main__':
    main()
