"""Precomputed Monte Carlo menu (D20): the paper's pathway Monte Carlo, method unchanged (miletus/mc.py), for
  * every single lever at moderate, ambitious and tl,
  * the Avoid, Switch and Improve strategies (S1, S2, S3) at the same levels,
  * the Moderate and Ambitious Pathways and TL,
each with the levers reaching full strength by 2030, 2035 (adopted) and 2045; and the exact Shapley split (deterministic,
miletus.contributions.shapley) of every multi-lever run of the menu.

The paper already has the Monte Carlo of the Pathways and TL by 2035 (pathways/montecarlo_*.csv) and their Shapley
split (pathways/shapley.csv): those are recomputed here only to check the method (exactly on an AVX-512 CPU, else to
1e-12 relative, D18) and are served from the paper's files. Every other run is labelled "computed by Miletus with the
paper's method", with the CPU it ran on.

Runs on GitHub Actions (.github/workflows/mc-menu.yml), one job per part:
  python scripts/build_mc_menu.py --part by2030|by2035|by2045 --out DIR     Monte Carlo of the menu runs with that ramp
  python scripts/build_mc_menu.py --part shapley --out DIR                   Shapley split of the multi-lever runs
  python scripts/build_mc_menu.py --merge DIR                                writes precomputed/nz/data/pathways/
                                                                             miletus_mc_*.csv, miletus_shapley_menu.csv,
                                                                             miletus_mc_menu.json, MANIFEST rows
Per part it writes summary_<part>.csv, annual_<part>.csv / shapley_<part>.csv and meta_<part>.json.
"""
import argparse
import hashlib
import json
import os
import platform
import sys
import time

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, REPO)

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from miletus import contributions as C  # noqa: E402
from miletus import cpu  # noqa: E402
from miletus import mc  # noqa: E402
from miletus.config import LEVERS, RunConfig  # noqa: E402

RAMPS = ('by2030', 'by2035', 'by2045')
LEVELS = ('moderate', 'ambitious', 'tl')
STRATEGIES = ('S1', 'S2', 'S3')
PAPER_MC = {'pathway_moderate', 'pathway_ambitious', 'TL'}            # in pathways/montecarlo_*.csv (paper)
PAPER_SHAPLEY = {'pathway_moderate', 'pathway_ambitious', 'TL'}       # in shapley_presets.csv (paper's shapley.csv)
DEST = os.path.join(REPO, 'precomputed', 'nz', 'data', 'pathways')
MANIFEST = os.path.join(REPO, 'precomputed', 'nz', 'MANIFEST.csv')
FILES = ('miletus_mc_summary.csv', 'miletus_mc_annual.csv', 'miletus_shapley_menu.csv', 'miletus_mc_menu.json')
WRITTEN_BY = 'build_mc_menu'
TOL = 1e-12
SOURCE = 'computed by Miletus with the paper\'s method'


def menu():
    """[(name, RunConfig)] of every menu run, in a fixed order."""
    out = []
    for ramp in RAMPS:
        for L in LEVERS:
            for lv in LEVELS:
                out.append(RunConfig(levers={L: lv}, ramp=ramp))
        for S in STRATEGIES:
            for lv in LEVELS:
                out.append(RunConfig(preset=S, preset_level=lv, ramp=ramp))
        for lv in LEVELS:
            out.append(RunConfig(preset='pathway', preset_level=lv, ramp=ramp))
    named = [(mc.mc_name(c), c) for c in out]
    names = [n for n, _ in named]
    if len(set(names)) != len(names):
        raise SystemExit('build_mc_menu: duplicate run names')
    return named


def machine():
    return dict(cpu_avx512=bool(cpu.reference_capable()), cpu=cpu.report() if hasattr(cpu, 'report') else '',
                python=platform.python_version(), numpy=np.__version__, platform=platform.platform())


def rel_diff(a, b):
    a, b = np.asarray(a, float), np.asarray(b, float)
    with np.errstate(divide='ignore', invalid='ignore'):
        d = np.where(b == 0, np.abs(a - b), np.abs(a / b - 1))
    return float(np.nanmax(d)) if d.size else 0.0


def check_against_paper(summ, ann, avx):
    """The paper's runs of this part against pathways/montecarlo_summary.csv and montecarlo_annual.csv."""
    S = pd.read_csv(os.path.join(DEST, 'montecarlo_summary.csv'), float_precision='round_trip')
    A = pd.read_csv(os.path.join(DEST, 'montecarlo_annual.csv'), float_precision='round_trip')
    out = {}
    cols = ['mean', 'p5', 'p25', 'p50', 'p75', 'p95', 'probability_LoE_at_most_1']
    for r in sorted(set(summ['run']) & PAPER_MC):
        g = summ[summ['run'] == r].reset_index(drop=True)
        w = S[(S['run'] == r) & S['quantity'].isin(mc.QUANTITIES)].reset_index(drop=True)
        ga, wa = ann[ann['run'] == r].reset_index(drop=True), A[A['run'] == r].reset_index(drop=True)
        exact = all(np.array_equal(g[c].to_numpy(float), w[c].to_numpy(float), equal_nan=True) for c in cols) \
            and ga.equals(wa)
        d = max(max(rel_diff(g[c], w[c]) for c in cols), rel_diff(ga.iloc[:, 2:], wa.iloc[:, 2:]))
        out[r] = dict(identical=exact, max_rel_diff=d)
        if avx and not exact:
            raise SystemExit(f'STOP: {r}: not identical to the paper on an AVX-512 CPU (max rel diff {d:.2e})')
        if d > TOL:
            raise SystemExit(f'STOP: {r}: differs from the paper by {d:.2e} relative (> {TOL})')
    return out


def part_mc(ramp, outdir):
    t = time.perf_counter()
    runs = [(n, c) for n, c in menu() if c.ramp == ramp]
    print(f'part {ramp}: {len(runs)} runs x {mc.n_draws()} draws', flush=True)
    res = mc.simulate({n: (c.lever_levels(), c.ramp_name()) for n, c in runs},
                      progress=lambda j, n: print(f'  {j:,}/{n:,} draws ({time.perf_counter() - t:.0f} s)',
                                                  flush=True) if j % 500 == 0 else None)
    import naming as N
    summ = N.columns(pd.DataFrame([r for n, _ in runs for r in mc.summary_rows(n, res[n])]))
    ann = N.columns(pd.DataFrame([r for n, _ in runs for r in mc.annual_rows(n, res[n])]))
    m = machine()
    paper = check_against_paper(summ, ann, m['cpu_avx512'])
    summ.to_csv(os.path.join(outdir, f'summary_{ramp}.csv'), index=False)
    ann.to_csv(os.path.join(outdir, f'annual_{ramp}.csv'), index=False)
    meta = dict(part=ramp, runs=[n for n, _ in runs], n_draws=mc.n_draws(), seconds=time.perf_counter() - t,
                paper_check=paper, **m)
    json.dump(meta, open(os.path.join(outdir, f'meta_{ramp}.json'), 'w'), indent=1)
    print(json.dumps({k: v for k, v in meta.items() if k != 'runs'}, indent=1))


def part_shapley(outdir):
    t = time.perf_counter()
    multi = [(n, c) for n, c in menu() if len(C.active_levers(c)) > 1]
    rows, check = [], {}
    pre = pd.read_csv(os.path.join(DEST, 'shapley_presets.csv'), float_precision='round_trip')
    avx = cpu.reference_capable()
    for n, c in multi:
        df = C.shapley(c).assign(game=n)[['game', 'metric', 'player', 'name', 'reduction', 'share_of_total']]
        if n in PAPER_SHAPLEY:
            game = {'pathway_moderate': 'levers_moderate', 'pathway_ambitious': 'levers_ambitious',
                    'TL': 'levers_tl'}[n]
            w = pre[pre['game'] == game].reset_index(drop=True)
            exact = all(np.array_equal(df[k].to_numpy(float), w[k].to_numpy(float)) for k in
                        ('reduction', 'share_of_total'))
            d = max(rel_diff(df[k], w[k]) for k in ('reduction', 'share_of_total'))
            check[n] = dict(identical=exact, max_rel_diff=d)
            if (avx and not exact) or d > TOL:
                raise SystemExit(f'STOP: Shapley {n} differs from the paper ({d:.2e})')
            continue
        rows.append(df)
        print(f'  {n}: {C.shapley_run_count(c)} runs ({time.perf_counter() - t:.0f} s)', flush=True)
    pd.concat(rows, ignore_index=True).to_csv(os.path.join(outdir, 'shapley_shapley.csv'), index=False)
    meta = dict(part='shapley', runs=[n for n, _ in multi if n not in PAPER_SHAPLEY], seconds=time.perf_counter() - t,
                paper_check=check, **machine())
    json.dump(meta, open(os.path.join(outdir, 'meta_shapley.json'), 'w'), indent=1)
    print(json.dumps({k: v for k, v in meta.items() if k != 'runs'}, indent=1))


def sha(path):
    with open(path, 'rb') as f:
        return hashlib.sha256(f.read()).hexdigest()


def merge(indir):
    metas = {p: json.load(open(os.path.join(indir, f'meta_{p}.json'))) for p in RAMPS + ('shapley',)}
    summ = pd.concat([pd.read_csv(os.path.join(indir, f'summary_{p}.csv'), float_precision='round_trip')
                      for p in RAMPS], ignore_index=True)
    ann = pd.concat([pd.read_csv(os.path.join(indir, f'annual_{p}.csv'), float_precision='round_trip')
                     for p in RAMPS], ignore_index=True)
    shap = pd.read_csv(os.path.join(indir, 'shapley_shapley.csv'), float_precision='round_trip')
    summ = summ[~summ['run'].isin(PAPER_MC)]                          # served from the paper's files
    ann = ann[~ann['run'].isin(PAPER_MC)]
    names = [n for n, _ in menu()]
    if set(summ['run']) != set(names) - PAPER_MC:
        raise SystemExit('merge: the parts do not cover the menu')
    os.makedirs(DEST, exist_ok=True)
    summ.to_csv(os.path.join(DEST, FILES[0]), index=False, lineterminator='\n')
    ann.to_csv(os.path.join(DEST, FILES[1]), index=False, lineterminator='\n')
    shap.to_csv(os.path.join(DEST, FILES[2]), index=False, lineterminator='\n')
    runs = {}
    for n, c in menu():
        p = metas[c.ramp]
        runs[n] = dict(source='paper' if n in PAPER_MC else SOURCE, ramp=c.ramp, levers=c.lever_levels(),
                       cpu_avx512=p['cpu_avx512'], part=c.ramp)
    info = dict(method='paper pathway Monte Carlo (pathways_mc.py), unchanged; miletus/mc.py; D20',
                n_draws=metas['by2035']['n_draws'], tolerance_for_other_cpus=TOL,
                parts={p: {k: v for k, v in m.items() if k != 'runs'} for p, m in metas.items()},
                runs=runs, shapley_runs=metas['shapley']['runs'])
    with open(os.path.join(DEST, FILES[3]), 'w') as f:
        json.dump(info, f, indent=1)
        f.write('\n')
    import csv
    with open(MANIFEST, newline='') as f:
        text = f.read()
    eol = '\r\n' if '\r\n' in text else '\n'                       # keep the manifest's own line endings
    rows = [r for r in csv.DictReader(text.splitlines()) if r['file'] not in {f'data/pathways/{x}' for x in FILES}]
    rows += [dict(file=f'data/pathways/{x}', sha256=sha(os.path.join(DEST, x)), written_by=WRITTEN_BY) for x in FILES]
    with open(MANIFEST, 'w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=['file', 'sha256', 'written_by'], lineterminator=eol)
        w.writeheader()
        w.writerows(rows)
    total = sum(os.path.getsize(os.path.join(DEST, x)) for x in FILES)
    cpu_s = sum(m['seconds'] for m in metas.values())
    print(f'merged: {summ["run"].nunique()} Miletus Monte Carlo runs, {shap["game"].nunique()} Shapley splits; '
          f'{total / 1e6:.2f} MB; compute {cpu_s / 60:.1f} job-minutes')


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--part', choices=RAMPS + ('shapley',))
    ap.add_argument('--out')
    ap.add_argument('--merge')
    ap.add_argument('--list', action='store_true')
    a = ap.parse_args(argv)
    if a.list:
        for n, c in menu():
            print(n, c.ramp, c.lever_levels())
        return 0
    if a.merge:
        merge(a.merge)
        return 0
    os.makedirs(a.out, exist_ok=True)
    if a.part == 'shapley':
        part_shapley(a.out)
    else:
        part_mc(a.part, a.out)
    return 0


if __name__ == '__main__':
    sys.exit(main())
