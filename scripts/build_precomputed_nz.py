"""Rebuild precomputed/nz from the NZ pack with the paper steps (offline; about 4 minutes).

Runs, from miletus/core and in the paper's run_all.py order, in a temporary output tree:
  Building_factors -> data/factors/*          (the derived carbon factors)
  projection       -> data/baseline/*         (needed by the next steps; not kept)
  MonteCarlo       -> data/montecarlo/*       (Reference Monte Carlo, full profile: 5,000 draws, fixed seed)
  boundaries       -> data/aesa/*             (AESA budgets: the AR and AtP series, their Monte Carlo)
then checks every produced file that the paper lock covers against the paper's SHA-256
(tests/fixtures/paper_v5.0.0/regression_lock.json; deterministic and full-profile Monte Carlo files),
and only then copies data/factors, data/montecarlo and data/aesa into precomputed/nz/data and writes
precomputed/nz/MANIFEST.csv (file, SHA-256, step that wrote it).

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
STEPS = (('Building_factors', 'factors'), ('projection', None), ('MonteCarlo', 'montecarlo'), ('boundaries', 'aesa'))


def sha(p):
    with open(p, 'rb') as f:
        return hashlib.sha256(f.read()).hexdigest()


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--check-only', action='store_true')
    a = ap.parse_args(argv)
    lock = json.load(open(paper_lock.LOCK))
    locked = dict(lock['deterministic'], **lock['montecarlo']['full'])
    tmp = tempfile.mkdtemp(prefix='miletus_pre_')
    try:
        for name, _ in STEPS:
            print(f'step {name}: {paper_lock.run_step(name, tmp):.1f} s', flush=True)
        data = os.path.join(tmp, 'data')
        bad = 0
        for rel, h in sorted(locked.items()):
            p = os.path.join(data, rel)
            if os.path.exists(p) and rel.split('/')[0] in ('factors', 'montecarlo', 'aesa'):
                ok = paper_lock.digest(p) == h
                bad += not ok
                print(f"  {'MATCH' if ok else 'DIFFERENT':9s} paper lock  {rel}")
        if bad:
            raise SystemExit(f'{bad} file(s) differ from the paper lock: precomputed/nz NOT changed')
        rows = []
        for _, sub in STEPS:
            if sub is None:
                continue
            for f in sorted(os.listdir(os.path.join(data, sub))):
                rows.append(dict(file=f'data/{sub}/{f}', sha256=sha(os.path.join(data, sub, f)),
                                 written_by=[n for n, s in STEPS if s == sub][0]))
        if a.check_only:
            diff = [r['file'] for r in rows
                    if not os.path.exists(os.path.join(DEST, r['file'])) or sha(os.path.join(DEST, r['file'])) != r['sha256']]
            print('committed precomputed/nz identical to the rebuild' if not diff else f'DIFFERENT: {diff}')
            return 1 if diff else 0
        for _, sub in STEPS:
            if sub:
                shutil.rmtree(os.path.join(DEST, 'data', sub), ignore_errors=True)
                shutil.copytree(os.path.join(data, sub), os.path.join(DEST, 'data', sub))
        with open(os.path.join(DEST, 'MANIFEST.csv'), 'w', newline='') as fh:
            w = csv.DictWriter(fh, fieldnames=['file', 'sha256', 'written_by'])
            w.writeheader()
            w.writerows(rows)
        print(f'precomputed/nz rebuilt: {len(rows)} files')
        return 0
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == '__main__':
    sys.exit(main())
