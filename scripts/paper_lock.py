"""Byte-level regression lock against the paper's own lock (housing-carbon-pathways-nz tests/regression_lock.json).

Runs the paper pipeline steps from miletus/core, each in a fresh Python process as the paper's
run_all.py does, writing into a temporary output root, then compares the SHA-256 of every
deterministic file the steps produce with the paper lock, using the paper's own digest rule
(JSON canonicalised with the profile-dependent keys removed; every other file byte for byte).

Usage:  python scripts/paper_lock.py [--steps projection,pathways] [--keep DIR]
Exit code 0 only if every produced locked file matches.
"""
import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CORE = os.path.join(REPO, 'miletus', 'core')
LOCK = os.path.join(REPO, 'tests', 'fixtures', 'paper_v5.0.0', 'regression_lock.json')
PRECOMPUTED = os.path.join(REPO, 'precomputed', 'nz')
# the paper's run_all.py order (the steps Miletus needs to reproduce its deterministic inputs and results)
DEFAULT_STEPS = ('Building_factors', 'projection', 'Sensitivity', 'pathways')
PROFILE_KEYS = ('run_mode', 'ci_lo', 'ci_hi', 'bootstrap')     # copied from the paper's tests/regression.py


def _strip(o):
    if isinstance(o, dict):
        return {k: _strip(v) for k, v in o.items() if k not in PROFILE_KEYS}
    if isinstance(o, list):
        return [_strip(v) for v in o]
    return o


def digest(path):
    """The paper's digest rule (tests/regression.py: canonical_json, digest)."""
    if path.endswith('.json'):
        with open(path) as f:
            b = json.dumps(_strip(json.load(f)), sort_keys=True).encode()
    else:
        with open(path, 'rb') as f:
            b = f.read()
    return hashlib.sha256(b).hexdigest()


def run_step(name, out_root):
    env = dict(os.environ, MPLBACKEND='Agg', PYTHONWARNINGS='ignore', PATHWAY_PROFILE='full',
               PATHWAY_SAVE_FIGURES='0', MILETUS_OUTPUT_ROOT=out_root, PYTHONPATH=REPO)
    code = ("import miletus.core, runpy; "
            f"runpy.run_path({os.path.join(CORE, name + '.py')!r}, run_name='__main__')")
    t = time.perf_counter()
    r = subprocess.run([sys.executable, '-c', code], cwd=out_root, env=env, capture_output=True, text=True)
    dt = time.perf_counter() - t
    if r.returncode:
        sys.stderr.write(r.stdout[-3000:] + r.stderr[-3000:])
        raise SystemExit(f'step {name} failed (exit {r.returncode})')
    return dt


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--steps', default=','.join(DEFAULT_STEPS))
    ap.add_argument('--keep', help='keep the output tree in this directory')
    a = ap.parse_args(argv)
    with open(LOCK) as f:
        lock = json.load(f)['deterministic']
    out_root = a.keep or tempfile.mkdtemp(prefix='miletus_lock_')
    if a.keep:
        shutil.rmtree(out_root, ignore_errors=True)
    # start from the precomputed inputs (factors, AESA annual series), as the paper pipeline would have them
    shutil.copytree(PRECOMPUTED, out_root, dirs_exist_ok=True)
    data = os.path.join(out_root, 'data')
    for s in a.steps.split(','):
        print(f'step {s}: {run_step(s, out_root):.1f} s', flush=True)
    ok = bad = 0
    for rel, h in sorted(lock.items()):
        p = os.path.join(data, rel)
        if not os.path.exists(p):
            print(f'  not produced  {rel}')
            continue
        if digest(p) == h:
            ok += 1
            print(f'  MATCH         {rel}')
        else:
            bad += 1
            print(f'  DIFFERENT     {rel}')
    print(f'locked files: {len(lock)}; produced and matching: {ok}; different: {bad}')
    if not a.keep:
        shutil.rmtree(out_root, ignore_errors=True)
    return 1 if bad or ok == 0 else 0


if __name__ == '__main__':
    sys.exit(main())
