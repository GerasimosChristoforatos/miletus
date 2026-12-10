"""Validation of the approximate uncertainty bands (D35: method, validation set and decision rule fixed before this ran).

  python scripts/validate_approx_bands.py --exact DIR      the full 5,000-draw Monte Carlo (miletus/mc.py, the paper's
                                                           method) of the 30 validation runs: 20 random multi-lever
                                                           combinations (seed 35) and 10 custom slider values
  python scripts/validate_approx_bands.py --evaluate DIR   leave-one-out over every exact band, and the approximation of
                                                           the 30 runs against their exact bands; writes
                                                           precomputed/nz/validation/ (errors.csv, approx_validation.json,
                                                           exact_summary.csv, exact_annual.csv, VALIDATION.md)

Runs on GitHub Actions (.github/workflows/approx-bands.yml). Error of one edge = |approx - exact| / (exact p95 - exact
p5), for the p5 and p95 edges of carbon 2026-2050 (cumulative) and annual carbon in 2030 and 2050 (annual); floor area
and LoE are reported with the same metric. A sub-case is shown only if its median error <= 5 % and maximum <= 15 %, for
cumulative and annual separately (D35).
"""
import argparse
import hashlib
import json
import os
import platform
import shutil
import sys
import time

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, REPO)

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from miletus import approx_band as AB  # noqa: E402
from miletus import cpu  # noqa: E402
from miletus.config import LEVERS, RunConfig, TowardTL  # noqa: E402

SEED = 35
MEDIAN_MAX, MAX_MAX = 0.05, 0.15
DEST = os.path.join(REPO, 'precomputed', 'nz', 'validation')
CUSTOM = (('L1', 0.25), ('L2', 0.5), ('L3', 0.75), ('L4', 0.25), ('L5', 0.5), ('L6', 0.75), ('L7', 0.25),
          ('L8', 0.5), ('L9', 0.75), ('L10', 0.25))
LOO_POOL = {'multi_2_4': ('S2', 'S3'), 'multi_5_10': ('S1', 'pathway', 'TL')}


def random_runs():
    """[(name, cfg)]: 10 draws with 2-4 active levers and 10 with 5-10 (seed 35); a draw equal to an exact band or to
    an earlier draw is drawn again."""
    rng = np.random.default_rng(SEED)
    taken = {(tuple(sorted(AB.levels10(c).items())), AB.ramp_of(c)) for _, c, _, _ in AB.candidates()}
    out = []
    for lo, hi in ((2, 4), (5, 10)):
        k = 0
        while k < 10:
            n = int(rng.integers(lo, hi + 1))
            ls = sorted(rng.choice(np.array(LEVERS), size=n, replace=False), key=LEVERS.index)
            lv = {str(L): str(rng.choice(np.array(AB.LEVELS))) for L in ls}
            ramp = str(rng.choice(np.array(AB.RAMPS)))
            c = RunConfig(levers=lv, ramp=ramp)
            key = (tuple(sorted(AB.levels10(c).items())), ramp)
            if key in taken:
                continue
            taken.add(key)
            k += 1
            out.append((f'random_{len(out) + 1:02d}', c))
    return out


def custom_runs():
    out = []
    for L, s in CUSTOM:
        lev = s if L in AB.SLIDER_UPPER else TowardTL(tl_share=s)
        out.append((f'custom_{L}_{s:g}', RunConfig(levers={L: lev})))
    return out


def runs():
    return random_runs() + custom_runs()


def describe(c):
    lv = AB.levels10(c)
    parts = [f'{L}:{v if isinstance(v, str) else (("λ" if v[0] == "lambda" else "s") + "=" + format(v[1], "g"))}'
             for L, v in lv.items() if v != 'reference']
    return '+'.join(parts) + f' ({AB.ramp_of(c)})'


def machine():
    return dict(cpu_avx512=bool(cpu.reference_capable()), python=platform.python_version(), numpy=np.__version__,
                platform=platform.platform())


def exact(outdir):
    from miletus import mc
    import naming as N
    os.makedirs(outdir, exist_ok=True)
    t = time.perf_counter()
    rs = runs()
    print(f'{len(rs)} runs x {mc.n_draws()} draws', flush=True)
    res = mc.simulate({n: (c.lever_levels(), c.ramp_name()) for n, c in rs},
                      progress=lambda j, n: print(f'  {j:,}/{n:,} draws ({time.perf_counter() - t:.0f} s)',
                                                  flush=True) if j % 500 == 0 else None)
    summ = N.columns(pd.DataFrame([r for n, _ in rs for r in mc.summary_rows(n, res[n])]))
    ann = N.columns(pd.DataFrame([r for n, _ in rs for r in mc.annual_rows(n, res[n])]))
    summ.to_csv(os.path.join(outdir, 'exact_summary.csv'), index=False, lineterminator='\n')
    ann.to_csv(os.path.join(outdir, 'exact_annual.csv'), index=False, lineterminator='\n')
    meta = dict(n_draws=mc.n_draws(), seconds=time.perf_counter() - t, seed=SEED,
                runs={n: dict(settings=describe(c), config=c.model_dump(mode='json', exclude_defaults=True))
                      for n, c in rs}, **machine())
    with open(os.path.join(outdir, 'exact_meta.json'), 'w') as f:
        json.dump(meta, f, indent=1)
        f.write('\n')
    print(f'done in {meta["seconds"]:.0f} s')


def _band_from(summ, ann, name):
    rows = summ[summ['run'] == name]
    band = {r['quantity']: {k: float(r[k]) for k in AB.STATS} for _, r in rows.iterrows()}
    return band, ann[ann['run'] == name].drop(columns='run').reset_index(drop=True)


def _stats(e):
    return dict(n=int(len(e)), median=float(np.median(e)), max=float(np.max(e)))


def evaluate(indir):
    from miletus.run import run
    summ = pd.read_csv(os.path.join(indir, 'exact_summary.csv'), float_precision='round_trip')
    ann = pd.read_csv(os.path.join(indir, 'exact_annual.csv'), float_precision='round_trip')
    meta = json.load(open(os.path.join(indir, 'exact_meta.json')))
    rows = []

    def add(name, group, cfg, D, sub, exact_s, exact_a, exclude=()):
        out = AB.approximate(cfg, D, exclude=exclude, sub=sub)
        if out is None:
            raise SystemExit(f'evaluate: no approximation for {name} ({sub})')
        for r in AB.errors_of(out, exact_s, exact_a):
            rows.append(dict(run=name, group=group, subcase=sub, settings=describe(cfg),
                             source='+'.join(out[2]['sources']), **r))

    # leave-one-out over every exact band (no new Monte Carlo)
    for n, c, b, a in AB.candidates():
        lv = AB.levels10(c)
        act = [L for L in LEVERS if lv[L] != 'reference']
        if not act:
            continue
        if len(act) == 1:
            sub, group = 'multi_2_4', 'loo_single'          # the named-level method, for information
        else:
            sub = 'multi_2_4' if len(act) <= 4 else 'multi_5_10'
            group = 'loo_multi'
        add(n, group, c, AB._det_candidate(n), sub, b, a, exclude={n})
    # the 30 new runs, exact by the full Monte Carlo
    rs = dict(runs())
    if set(rs) != set(meta['runs']):
        raise SystemExit('evaluate: the exact runs do not match the validation set (seed or code changed)')
    for n, c in rs.items():
        sub = AB.subcase(c)
        b, a = _band_from(summ, ann, n)
        add(n, 'random' if n.startswith('random') else 'custom', c, AB.deterministic(run(c)), sub, b, a)
    E = pd.DataFrame(rows)

    def pool(sub):
        if sub == 'custom_single':
            return E[E['group'] == 'custom']
        loo = E[(E['group'] == 'loo_multi') & E['run'].str.split('_').str[0].isin(LOO_POOL[sub])]
        if (loo['subcase'] != sub).any():
            raise SystemExit(f'evaluate: leave-one-out pool of {sub} holds another sub-case')
        return pd.concat([E[(E['group'] == 'random') & (E['subcase'] == sub)], loo])

    measures = ('cumulative', 'annual', 'floor_area_Mm2', 'LoE_AR', 'LoE_AtP')
    out = {}
    for sub in AB.SUBCASES:
        P = pool(sub)
        st = {m: _stats(P[P['measure'] == m]['error'].to_numpy()) for m in measures}
        ok = {m: st[m]['median'] <= MEDIAN_MAX and st[m]['max'] <= MAX_MAX for m in measures}
        shown = ok['cumulative'] and ok['annual']
        out[sub] = dict(
            label=AB.SUBCASE_TEXT[sub], runs=sorted(P['run'].unique().tolist()), stats=st, passes=ok, shown=shown,
            quantities_shown=dict(carbon_kt=shown, floor_area_Mm2=shown and ok['floor_area_Mm2'],
                                  LoE_AR=shown and ok['LoE_AR'], LoE_AtP=shown and ok['LoE_AtP']),
            legend_median_pct=round(100 * max(st['cumulative']['median'], st['annual']['median']), 1),
            legend_max_pct=round(100 * max(st['cumulative']['max'], st['annual']['max']), 1))
    info = {}
    for g in ('loo_single', 'loo_multi', 'random', 'custom'):
        G = E[E['group'] == g]
        info[g] = {m: _stats(G[G['measure'] == m]['error'].to_numpy()) for m in measures if (G['measure'] == m).any()}
    with open(os.path.join(REPO, 'miletus', 'approx_band.py'), 'rb') as f:
        method_sha = hashlib.sha256(f.read()).hexdigest()
    result = dict(decision='D35', rule=dict(median_max=MEDIAN_MAX, max_max=MAX_MAX),
                  metric='|approx - exact| / (exact p95 - exact p5); edges p5 and p95; cumulative = carbon 2026-2050, '
                         'annual = annual carbon 2030 and 2050',
                  method_sha256=method_sha, exact_runs=dict(n_draws=meta['n_draws'], seconds=meta['seconds'],
                                                            seed=meta['seed'], cpu_avx512=meta['cpu_avx512'],
                                                            python=meta['python'], numpy=meta['numpy']),
                  subcases=out, groups=info, any_shown=any(v['shown'] for v in out.values()))
    os.makedirs(DEST, exist_ok=True)
    E.to_csv(os.path.join(DEST, 'errors.csv'), index=False, lineterminator='\n', float_format='%.10g')
    for f in ('exact_summary.csv', 'exact_annual.csv', 'exact_meta.json'):
        shutil.copy(os.path.join(indir, f), os.path.join(DEST, f))
    with open(os.path.join(DEST, 'approx_validation.json'), 'w') as f:
        json.dump(result, f, indent=1)
        f.write('\n')
    with open(os.path.join(DEST, 'VALIDATION.md'), 'w') as f:
        f.write(markdown(result))
    print(markdown(result))


def markdown(v):
    pct = lambda x: f'{100 * x:.1f} %'
    lines = ['# Validation of the approximate uncertainty bands (D35)', '',
             'Written by scripts/validate_approx_bands.py on GitHub Actions. Error = |approx − exact| / exact band '
             'width (p95 − p5), at the 5th and 95th percentile edges. Cumulative: carbon 2026–2050. Annual: annual '
             'carbon in 2030 and 2050. Rule (fixed before validation): median ≤ 5 % and max ≤ 15 %, for cumulative and '
             'annual.', '',
             f'Exact runs: the full Monte Carlo ({v["exact_runs"]["n_draws"]:,} draws), seed {v["exact_runs"]["seed"]},'
             f' {v["exact_runs"]["seconds"] / 60:.1f} min, AVX-512 CPU: {v["exact_runs"]["cpu_avx512"]}.', '',
             '| Sub-case | Runs | Cumulative median | Cumulative max | Annual median | Annual max | Shown |',
             '|---|---|---|---|---|---|---|']
    for k, s in v['subcases'].items():
        st = s['stats']
        lines.append(f'| {s["label"]} | {len(s["runs"])} | {pct(st["cumulative"]["median"])} | '
                     f'{pct(st["cumulative"]["max"])} | {pct(st["annual"]["median"])} | {pct(st["annual"]["max"])} | '
                     f'{"yes" if s["shown"] else "no (disabled)"} |')
    lines += ['', 'Other quantities (median / max), shown only where they pass the same rule:', '',
              '| Sub-case | Floor area | LoE AR | LoE AtP |', '|---|---|---|---|']
    for k, s in v['subcases'].items():
        st = s['stats']
        cell = lambda m: f'{pct(st[m]["median"])} / {pct(st[m]["max"])}' + ('' if s['quantities_shown'][
            {'floor_area_Mm2': 'floor_area_Mm2', 'LoE_AR': 'LoE_AR', 'LoE_AtP': 'LoE_AtP'}[m]] else ' (not shown)')
        lines.append(f'| {s["label"]} | {cell("floor_area_Mm2")} | {cell("LoE_AR")} | {cell("LoE_AtP")} |')
    lines += ['', 'By group (cumulative median / max; annual median / max):', '',
              '| Group | Cumulative | Annual |', '|---|---|---|']
    names = {'loo_single': 'Leave-one-out, single levers (information)', 'loo_multi': 'Leave-one-out, multi-lever',
             'random': 'Random multi-lever (20)', 'custom': 'Custom slider values (10)'}
    for g, st in v['groups'].items():
        lines.append(f'| {names[g]} | {pct(st["cumulative"]["median"])} / {pct(st["cumulative"]["max"])} | '
                     f'{pct(st["annual"]["median"])} / {pct(st["annual"]["max"])} |')
    return '\n'.join(lines) + '\n'


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument('--exact')
    g.add_argument('--evaluate')
    g.add_argument('--list', action='store_true')
    a = ap.parse_args()
    if a.list:
        for n, c in runs():
            print(n, describe(c), AB.subcase(c))
    elif a.exact:
        exact(a.exact)
    else:
        evaluate(a.evaluate)
