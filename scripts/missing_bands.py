"""The most-run lever combinations that have no exact uncertainty band, from the anonymous run_combo counts (D36).

  python scripts/missing_bands.py EXPORT.csv [--top 50] [--write]

EXPORT.csv: a GoatCounter export (Settings > Export, CSV) of the Miletus site. Every run in the app sends one event
with the path run_combo/<settings code> (miletus/menu_ext.py code(): the ramp and the lever levels only). The script
counts the codes, keeps those whose run has no exact band (the paper's, the first menu D20, the extended menu D36),
and prints the top ones. With --write it adds them to precomputed/nz/data/pathways/menu_ext/requested.txt (existing
lines kept); compute them with the extended-menu workflow, groups = requested (README, "Bands for the combinations
people run").
"""
import argparse
import collections
import csv
import os
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, REPO)

from miletus import menu_ext as E  # noqa: E402
from miletus.run import run  # noqa: E402

PREFIX = 'run_combo/'


def counts(path):
    """{settings code: number of runs} from a GoatCounter CSV export (the column whose name ends in 'Path')."""
    with open(path, newline='', encoding='utf-8') as f:
        rows = csv.reader(f)
        head = next(rows)
        col = next(i for i, h in enumerate(head) if h.lstrip('0123456789').lower() == 'path')
        c = collections.Counter()
        for r in rows:
            p = r[col].lstrip('/')
            if p.startswith(PREFIX):
                c[p[len(PREFIX):]] += 1
    return c


def missing(c):
    """[(code, count)] of codes without an exact band, most counted first; codes that are not valid are skipped."""
    out = []
    for k, n in c.most_common():
        try:
            cfg = E.parse(k)
        except ValueError:
            continue
        if run(cfg).uncertainty is None:
            out.append((k, n))
    return out


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('export')
    ap.add_argument('--top', type=int, default=50)
    ap.add_argument('--write', action='store_true')
    a = ap.parse_args(argv)
    top = missing(counts(a.export))[:a.top]
    for k, n in top:
        print(f'{n:6d}  {k}')
    if a.write:
        p = os.path.join(REPO, 'precomputed', 'nz', 'data', 'pathways', 'menu_ext', E.REQUESTED)
        have = set(E.requested_codes())
        new = [k for k, _ in top if k not in have]
        os.makedirs(os.path.dirname(p), exist_ok=True)
        first = not os.path.exists(p) or os.path.getsize(p) == 0
        with open(p, 'a', encoding='utf-8') as f:
            if first:
                f.write('# Settings codes to compute (scripts/missing_bands.py); groups = requested\n')
            f.writelines(k + '\n' for k in new)
        print(f'{len(new)} codes added to {os.path.relpath(p, REPO)}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
