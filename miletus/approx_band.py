"""Approximate uncertainty bands by relative-band transfer (D35).

A run without an exact band (the paper's Monte Carlo or the Miletus menu, D20) takes the relative band of the nearest
exact band: Q_p(t) = D(t) x Q_p,ref(t) / D_ref(t), with D the run's deterministic result and D_ref the deterministic
result of the run that has the exact band, both from run.run with the same inputs. One custom slider value (one lever,
the others at Reference) interpolates the relative band linearly between the exact bands of the slider's two ends.

The method, the validation set and the decision rule were fixed in docs/DECISIONS.md D35 before validation. The app
shows an approximation only for a sub-case that passed (precomputed/nz/validation/approx_validation.json, written by
scripts/validate_approx_bands.py from the full 5,000-draw Monte Carlo); without that file nothing is approximated.
"""
from __future__ import annotations

import functools
import json
import math
import os

import pandas as pd

import miletus.core  # noqa: F401  (puts the paper's modules on the path)
import levers as LV
from miletus.config import LEVERS, RunConfig

LEVELS = ('moderate', 'ambitious', 'tl')
RAMPS = ('by2030', 'by2035', 'by2045')
QUANTITIES = ('carbon_kt', 'floor_area_Mm2', 'LoE_AR', 'LoE_AtP')
STATS = ('mean', 'p5', 'p25', 'p50', 'p75', 'p95')
ANNUAL_COLS = tuple(f'carbon_kt_{s}' for s in ('p5', 'p25', 'p50', 'p75', 'p95', 'mean'))
PAPER = {'REF': RunConfig(), 'pathway_moderate': RunConfig(preset='pathway', preset_level='moderate'),
         'pathway_ambitious': RunConfig(preset='pathway', preset_level='ambitious'),
         'TL': RunConfig(preset='pathway', preset_level='tl')}
SUBCASES = ('multi_2_4', 'multi_5_10', 'custom_single')
SUBCASE_TEXT = {'multi_2_4': 'named levels, 2–4 levers', 'multi_5_10': 'named levels, 5–10 levers',
                'custom_single': 'one custom slider value'}
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
VALIDATION = os.path.join(REPO, 'precomputed', 'nz', 'validation', 'approx_validation.json')
SLIDER_UPPER = {'L2': 'ambitious'}           # L2's slider is the paper's lambda (Reference -> Ambitious); others to TL


def ramp_of(cfg: RunConfig):
    return cfg.ramp if isinstance(cfg.ramp, str) else f'by{cfg.ramp}'


def levels10(cfg: RunConfig):
    """{lever: 'reference' | 'moderate' | 'ambitious' | 'tl' | ('blend', s) | ('lambda', x)} for all ten levers."""
    lv = cfg.lever_levels()
    out = {}
    for L in LEVERS:
        x = lv.get(L, 'reference')
        if isinstance(x, LV.Blend):
            x = ('blend', x.s)
        elif isinstance(x, float):
            x = ('lambda', x)
        out[L] = x
    return out


def group_of(levels):
    """The strategy group of a candidate: the levers of its strategy (single lever or strategy), all ten (a Pathway
    or TL), none (the Reference)."""
    act = [L for L in LEVERS if levels[L] != 'reference']
    if not act:
        return ()
    for S, ls in LV.STRATEGIES.items():
        if set(act) <= set(ls):
            return tuple(ls)
    return tuple(LEVERS)


# ---------------------------------------------------------------- exact bands (candidates) ----
def _menu_configs():
    out = []
    for ramp in RAMPS:
        for L in LEVERS:
            for lv in LEVELS:
                out.append(RunConfig(levers={L: lv}, ramp=ramp))
        for S in LV.STRATEGIES:
            for lv in LEVELS:
                out.append(RunConfig(preset=S, preset_level=lv, ramp=ramp))
        for lv in LEVELS:
            out.append(RunConfig(preset='pathway', preset_level=lv, ramp=ramp))
    return out


@functools.lru_cache(maxsize=1)
def candidates():
    """[(name, cfg, summary band, annual band)] of every exact band usable as a reference, in a fixed order: the
    paper's four, then the menu's runs that the paper does not have."""
    from miletus import mc
    from miletus import run as RUN
    out = [(n, c, RUN.mc_band(n), RUN.mc_band_annual(n)) for n, c in PAPER.items()]
    S, A = RUN._menu()
    if S is None:
        return tuple(out)
    for c in _menu_configs():
        n = mc.mc_name(c)
        if n in PAPER:
            continue
        rows = S[S['run'] == n]
        if rows.empty:
            continue
        band = {r['quantity']: {k: (None if pd.isna(r[k]) else float(r[k])) for k in STATS}
                for _, r in rows.iterrows()}
        out.append((n, c, band, A[A['run'] == n].drop(columns='run').reset_index(drop=True)))
    return tuple(out)


# ---------------------------------------------------------------- deterministic results ----
def deterministic(r):
    """D of a run result: annual carbon by year (DataFrame year, carbon_kt) and the summary quantities."""
    m = r.metrics
    return dict(annual=r.annual[['year', 'carbon_kt']].reset_index(drop=True),
                **{q: float(m[q]) for q in QUANTITIES})


@functools.lru_cache(maxsize=None)
def _det_candidate(name):
    from miletus import run as RUN
    cfg = next(c for n, c, _, _ in candidates() if n == name)
    return deterministic(RUN.run(cfg))


def relative_band(name):
    """R = Q_ref / D_ref of a candidate: {quantity: {stat: ratio}}, and the annual ratios (year, carbon_kt_*), or None
    if any D_ref <= 0."""
    _, _, band, annual = next(x for x in candidates() if x[0] == name)
    d = _det_candidate(name)
    if any(d[q] <= 0 for q in QUANTITIES) or (d['annual']['carbon_kt'] <= 0).any():
        return None
    summ = {q: {s: band[q][s] / d[q] for s in STATS} for q in QUANTITIES}
    a = annual.merge(d['annual'], on='year', how='inner', validate='one_to_one')
    if len(a) != len(annual):
        raise RuntimeError(f'approx_band: the years of {name} do not match its deterministic run')
    ann = pd.DataFrame({'year': a['year'], **{c: a[c] / a['carbon_kt'] for c in ANNUAL_COLS}})
    return summ, ann


# ---------------------------------------------------------------- nearest band ----
def nearest(levels, ramp, D_cum, exclude=()):
    """The name of the nearest candidate (D35): the most levers at the same level, among candidates with the run's
    ramp (the Reference for any ramp); ties: the strategy group holding most of the run's active levers, then the
    Reference, then the closest deterministic carbon 2026-2050 (|ln D/D_ref|), then the fixed order."""
    active = {L for L in LEVERS if levels[L] != 'reference'}
    best, best_key = None, None
    for i, (n, c, _, _) in enumerate(candidates()):
        if n in exclude:
            continue
        cl = levels10(c)
        is_ref = not any(v != 'reference' for v in cl.values())
        if not is_ref and ramp_of(c) != ramp:
            continue
        match = sum(cl[L] == levels[L] for L in LEVERS)
        in_group = len(active & set(group_of(cl)))
        closeness = abs(math.log(D_cum / _det_candidate(n)['carbon_kt']))
        key = (-match, -in_group, 0 if is_ref else 1, closeness, i)
        if best_key is None or key < best_key:
            best, best_key = n, key
    return best


def subcase(cfg: RunConfig):
    """'multi_2_4' | 'multi_5_10' | 'custom_single', or None (no approximation for this kind of run, D35)."""
    lv = levels10(cfg)
    active = [L for L in LEVERS if lv[L] != 'reference']
    custom = [L for L in active if isinstance(lv[L], tuple)]
    if custom:
        if len(active) != 1:
            return None
        L = custom[0]
        kind = lv[L][0]
        if (kind == 'lambda') != (L in SLIDER_UPPER):      # L2: lambda only; other levers: the Reference-TL share
            return None
        return 'custom_single'
    if len(active) < 2:
        return None
    return 'multi_2_4' if len(active) <= 4 else 'multi_5_10'


def applies(cfg: RunConfig):
    """True if the run's set-up is the one the exact bands were computed with (D35: as run.menu_band)."""
    d = RunConfig()
    return (cfg.replacement == d.replacement and cfg.completion_rate == d.completion_rate
            and cfg.completion_lag_months == d.completion_lag_months and cfg.multipliers_are_default()
            and cfg.decarbonisation and cfg.absorption_is_default() and ramp_of(cfg) in RAMPS)


def _scale(D, R):
    summ = {q: {**{s: D[q] * R[0][q][s] for s in STATS}, 'probability_LoE_at_most_1': None} for q in QUANTITIES}
    a = R[1].merge(D['annual'], on='year', how='inner', validate='one_to_one')
    ann = pd.DataFrame({'year': a['year'], **{c: a['carbon_kt'] * a[c] for c in ANNUAL_COLS}})
    return summ, ann


def _mix(R0, R1, s):
    summ = {q: {k: (1 - s) * R0[0][q][k] + s * R1[0][q][k] for k in STATS} for q in QUANTITIES}
    a = R0[1].merge(R1[1], on='year', suffixes=('_0', '_1'), validate='one_to_one')
    ann = pd.DataFrame({'year': a['year'], **{c: (1 - s) * a[c + '_0'] + s * a[c + '_1'] for c in ANNUAL_COLS}})
    return summ, ann


def approximate(cfg: RunConfig, D, exclude=(), sub=None):
    """(summary band, annual band, info) by relative-band transfer, or None. D: deterministic(run result of cfg).
    info: dict(sources=[candidate names], subcase, weights). Used by the app (through band()) and the validation;
    does not look at the validation gate."""
    if not applies(cfg):
        return None
    sub = subcase(cfg) if sub is None else sub
    if sub is None:
        return None
    lv, ramp = levels10(cfg), ramp_of(cfg)
    if sub == 'custom_single':
        L = next(k for k in LEVERS if isinstance(lv[k], tuple))
        s = lv[L][1]
        hi = SLIDER_UPPER.get(L, 'tl')
        from miletus import mc
        lo_n = 'REF'
        hi_n = mc.mc_name(RunConfig(levers={L: hi}, ramp=ramp))
        if lo_n in exclude or hi_n in exclude or not any(n == hi_n for n, *_ in candidates()):
            return None
        R0, R1 = relative_band(lo_n), relative_band(hi_n)
        if R0 is None or R1 is None:
            return None
        summ, ann = _scale(D, _mix(R0, R1, s))
        return summ, ann, dict(sources=[lo_n, hi_n], weights=[1 - s, s], subcase=sub)
    n = nearest(lv, ramp, D['carbon_kt'], exclude)
    if n is None:
        return None
    R = relative_band(n)
    if R is None:
        return None
    summ, ann = _scale(D, R)
    return summ, ann, dict(sources=[n], weights=[1.0], subcase=sub)


# ---------------------------------------------------------------- the validation gate (app) ----
@functools.lru_cache(maxsize=1)
def validation():
    """The validation result (approx_validation.json), or None before validation."""
    if not os.path.exists(VALIDATION):
        return None
    with open(VALIDATION) as f:
        return json.load(f)


def band(cfg: RunConfig, r):
    """The approximate band the app shows for a run without an exact band: (summary, annual, info) or None. Only a
    sub-case that passed the D35 rule; quantities that did not pass in that sub-case are left out of the summary
    (None); info adds the validated median and maximum error (cumulative and annual, % of band width)."""
    v = validation()
    if v is None or r.uncertainty is not None:
        return None
    sub = subcase(cfg)
    if sub is None or not v['subcases'].get(sub, {}).get('shown'):
        return None
    out = approximate(cfg, deterministic(r), sub=sub)
    if out is None:
        return None
    summ, ann, info = out
    vs = v['subcases'][sub]
    summ = {q: (summ[q] if vs['quantities_shown'].get(q) else None) for q in QUANTITIES}
    if summ['carbon_kt'] is None:
        return None
    info = dict(info, median_pct=vs['legend_median_pct'], max_pct=vs['legend_max_pct'])
    return {q: x for q, x in summ.items() if x is not None}, ann, info


def source_text(info):
    """Plain words for run info: which exact band(s) the approximation was scaled from."""
    names = [n.replace('_', '-') for n in info['sources']]
    if len(names) == 2:
        return (f'Approximate: interpolated between the computed bands of {names[0]} and {names[1]} '
                f'(weights {info["weights"][0]:.2f} and {info["weights"][1]:.2f}), scaled to this run.')
    return f'Approximate: scaled from the computed band of {names[0]}.'


def errors_of(approx, exact_summary, exact_annual, years=(2030, 2050)):
    """Rows of the D35 error metric: |approx - exact| / (exact p95 - exact p5) for the p5 and p95 edges of each summary
    quantity ('cumulative' for carbon_kt) and of annual carbon in the given years ('annual')."""
    summ, ann = approx[0], approx[1]
    rows = []
    for q in QUANTITIES:
        e = exact_summary[q]
        w = e['p95'] - e['p5']
        for edge in ('p5', 'p95'):
            rows.append(dict(measure='cumulative' if q == 'carbon_kt' else q, year=2050, edge=edge,
                             exact=e[edge], approx=summ[q][edge], error=abs(summ[q][edge] - e[edge]) / w))
    for y in years:
        e = exact_annual[exact_annual['year'] == y].iloc[0]
        a = ann[ann['year'] == y].iloc[0]
        w = e['carbon_kt_p95'] - e['carbon_kt_p5']
        for edge in ('p5', 'p95'):
            c = f'carbon_kt_{edge}'
            rows.append(dict(measure='annual', year=int(y), edge=edge, exact=float(e[c]), approx=float(a[c]),
                             error=abs(float(a[c]) - float(e[c])) / w))
    return rows


