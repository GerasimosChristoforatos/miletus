"""Precompute the exact Shapley split of the paper's preset runs (offline; about 70 s), so the app shows it at once.

For the Moderate Pathway, the Ambitious Pathway and TL (every other option at its default), computes the exact
Shapley split of the lever reduction with Miletus (miletus.contributions.shapley: 2^10 = 1,024 runs each, the paper's
pathways.shapley_rows in exact rational arithmetic), writes it in the paper's shapley.csv format (games
levers_moderate, levers_ambitious, levers_tl), and checks it line for line, byte for byte, against the paper's
published pathways/shapley.csv (tests/fixtures/paper_v5.0.0). Only if every line matches is
precomputed/nz/data/pathways/shapley_presets.csv written, and its SHA-256 recorded in precomputed/nz/MANIFEST.csv.

The Reference has no lever on, so it has nothing to split; it is not in the file.

Usage: python scripts/build_shapley_nz.py [--check-only]
  --check-only  recompute and compare with the paper and with the committed file; change nothing.
"""
import argparse
import csv
import hashlib
import io
import os
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, REPO)

from miletus import contributions as C  # noqa: E402
from miletus.config import RunConfig  # noqa: E402

PAPER = os.path.join(REPO, 'tests', 'fixtures', 'paper_v5.0.0', 'pathways', 'shapley.csv')
REL = 'data/pathways/shapley_presets.csv'
OUT = os.path.join(REPO, 'precomputed', 'nz', REL)
MANIFEST = os.path.join(REPO, 'precomputed', 'nz', 'MANIFEST.csv')
WRITTEN_BY = 'build_shapley_nz'
SETTINGS = ('moderate', 'ambitious', 'tl')         # the paper's games levers_<setting>, in its order
COLUMNS = ['game', 'metric', 'player', 'name', 'reduction', 'share_of_total']


def compute():
    """The file's text: header and the rows of the three games, as pandas writes the paper's shapley.csv."""
    import pandas as pd
    parts = []
    for s in SETTINGS:
        df = C.shapley(RunConfig(preset='pathway', preset_level=s))
        df = df.assign(game=f'levers_{s}')[COLUMNS]
        parts.append(df)
    buf = io.StringIO()
    pd.concat(parts, ignore_index=True).to_csv(buf, index=False, lineterminator='\n')
    return buf.getvalue()


def paper_lines():
    with open(PAPER, newline='') as f:
        lines = f.read().replace('\r\n', '\n').split('\n')
    header, rows = lines[0], [x for x in lines[1:] if x]
    keep = {f'levers_{s}' for s in SETTINGS}
    return [header] + [x for x in rows if x.split(',', 1)[0] in keep]


def sha(text):
    return hashlib.sha256(text.encode()).hexdigest()


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--check-only', action='store_true')
    a = ap.parse_args(argv)
    text = compute()
    got, want = text.rstrip('\n').split('\n'), paper_lines()
    diff = [(i, g, w) for i, (g, w) in enumerate(zip(got, want)) if g != w]
    print(f'{len(got) - 1} rows computed, {len(want) - 1} rows in the paper for games '
          f'{", ".join("levers_" + s for s in SETTINGS)}')
    if len(got) != len(want) or diff:
        for i, g, w in diff[:10]:
            print(f'  line {i}: computed {g!r}\n          paper    {w!r}')
        raise SystemExit('DIFFERENT from the paper: precomputed/nz NOT changed')
    print('  MATCH  every line identical to the paper\'s shapley.csv')
    if a.check_only:
        same = os.path.exists(OUT) and open(OUT, newline='').read() == text
        print('committed file identical to the rebuild' if same else f'DIFFERENT: {REL}')
        return 0 if same else 1
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, 'w', newline='') as f:
        f.write(text)
    with open(MANIFEST, newline='') as f:
        rows = [r for r in csv.DictReader(f) if r['file'] != REL]
    rows.append(dict(file=REL, sha256=sha(text), written_by=WRITTEN_BY))
    with open(MANIFEST, 'w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=['file', 'sha256', 'written_by'])
        w.writeheader()
        w.writerows(rows)
    print(f'written {REL} and its MANIFEST row')
    return 0


if __name__ == '__main__':
    sys.exit(main())
