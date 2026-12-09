"""Rebuild precomputed/nz from the NZ pack with the paper steps (offline; about 8 minutes).

Runs, from miletus/core and in the paper's run_all.py order, in a temporary output tree:
  Building_factors -> data/factors/*                  (the derived carbon factors)
  projection       -> data/baseline/*                 (needed by the next steps; not kept)
  MonteCarlo       -> data/montecarlo/*               (Reference Monte Carlo, full profile: 5,000 draws, fixed seed)
  boundaries       -> data/aesa/*                     (AESA budgets: the AR and AtP series, their Monte Carlo)
  pathways_mc      -> data/pathways/montecarlo_*      (pathway Monte Carlo: the Reference, the Moderate and Ambitious
                      data/montecarlo/carbon_factors_REF.csv   Pathways and TL on the same 5,000 draws)
then checks every kept file against the paper:
  * the paper lock (tests/fixtures/paper_v5.0.0/regression_lock.json: deterministic and full-profile MC files,
    the paper's digest rule), and
  * the SHA-256 of the files the paper published (tests/fixtures/paper_v5.0.0/published_sha256.csv, byte for byte),
and only if both pass copies them into precomputed/nz/data and writes precomputed/nz/MANIFEST.csv (keeping the rows
of other builds, e.g. scripts/build_shapley_nz.py).

Usage: python scripts/build_precomputed_nz.py [--check-only]
  --check-only  rebuild and compare with the committed precomputed/nz files byte for byte; change nothing.
"""
import argparse
import csv
import hashlib
import json
import os
import shutil
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import paper_lock  # noqa: E402

REPO = paper_lock.REPO
DEST = os.path.join(REPO, 'precomputed', 'nz')
PUBLISHED = os.path.join(REPO, 'tests', 'fixtures', 'paper_v5.0.0', 'published_sha256.csv')
STEPS = ('Building_factors', 'projection', 'MonteCarlo', 'boundaries', 'pathways_mc')
# kept: (folder, file-name prefix, step that writes it)
KEEP = (('factors', '', 'Building_factors'), ('montecarlo', '', 'MonteCarlo'), ('aesa', '', 'boundaries'),
        ('pathways', 'montecarlo_', 'pathways_mc'))
WRITTEN_BY_OTHER = {'montecarlo/carbon_factors_REF.csv': 'pathways_mc'}


def sha(p):
    with open(p, 'rb') as f:
        return hashlib.sha256(f.read()).hexdigest()


def kept_files(data):
    out = []
    for sub, prefix, step in KEEP:
        for f in sorted(os.listdir(os.path.join(data, sub))):
            if f.startswith(prefix):
                rel = f'{sub}/{f}'
                out.append((rel, WRITTEN_BY_OTHER.get(rel, step)))
    return out


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--check-only', action='store_true')
    a = ap.parse_args(argv)
    lock = json.load(open(paper_lock.LOCK))
    locked = dict(lock['deterministic'], **lock['montecarlo']['full'])
    published = {r['file']: r['sha256'] for r in csv.DictReader(open(PUBLISHED))}
    tmp = tempfile.mkdtemp(prefix='miletus_pre_')
    try:
        for name in STEPS:
            print(f'step {name}: {paper_lock.run_step(name, tmp):.1f} s', flush=True)
        data = os.path.join(tmp, 'data')
        files = kept_files(data)
        bad = 0
        for rel, _ in files:
            p = os.path.join(data, rel)
            if rel in locked:
                ok = paper_lock.digest(p) == locked[rel]
                bad += not ok
                print(f"  {'MATCH' if ok else 'DIFFERENT':9s} paper lock       {rel}")
            if rel in published:
                ok = sha(p) == published[rel]
                bad += not ok
                print(f"  {'MATCH' if ok else 'DIFFERENT':9s} paper published  {rel}")
            else:
                print(f'  (not published by the paper)  {rel}')
        missing = sorted(set(published) - {r for r, _ in files})
        if missing:
            print(f'  published by the paper but not rebuilt: {missing}')
        if bad or missing:
            raise SystemExit(f'{bad} file(s) differ from the paper, {len(missing)} missing: precomputed/nz NOT changed')
        rows = [dict(file=f'data/{rel}', sha256=sha(os.path.join(data, rel)), written_by=step) for rel, step in files]
        if a.check_only:
            diff = [r['file'] for r in rows
                    if not os.path.exists(os.path.join(DEST, r['file'])) or sha(os.path.join(DEST, r['file'])) != r['sha256']]
            print('committed precomputed/nz identical to the rebuild' if not diff else f'DIFFERENT: {diff}')
            return 1 if diff else 0
        for sub, prefix, _ in KEEP:
            d = os.path.join(DEST, 'data', sub)
            os.makedirs(d, exist_ok=True)
            for f in os.listdir(d):
                if f.startswith(prefix):
                    os.remove(os.path.join(d, f))
            for f in os.listdir(os.path.join(data, sub)):
                if f.startswith(prefix):
                    shutil.copy2(os.path.join(data, sub, f), os.path.join(d, f))
        mpath = os.path.join(DEST, 'MANIFEST.csv')
        # rows written by other builds (scripts/build_shapley_nz.py) are kept as they are
        others = []
        if os.path.exists(mpath):
            with open(mpath, newline='') as fh:
                others = [r for r in csv.DictReader(fh) if r['written_by'] not in STEPS]
        with open(mpath, 'w', newline='') as fh:
            w = csv.DictWriter(fh, fieldnames=['file', 'sha256', 'written_by'])
            w.writeheader()
            w.writerows(rows + others)
        print(f'precomputed/nz rebuilt: {len(rows)} files')
        return 0
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == '__main__':
    sys.exit(main())
