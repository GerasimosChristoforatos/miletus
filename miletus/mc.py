"""The paper's pathway Monte Carlo for any lever setting (D20). No model code here: every step is the paper's.

pathways_mc.main (copied unchanged in miletus/core) runs the paper's 5,000 saved Reference draws
(montecarlo/draws_REF.csv: population rank, dwelling-size multiplier, completion rate, carbon-factor bootstrap,
replacement half-life) through MonteCarlo.project and then through the pathway layer (pathways.run) for the Moderate
and Ambitious Pathways and TL. This module calls the same functions, in the same order, for any set of lever
settings and adoption ramps:

  per draw j:  MC.project(su, draw j, full=True)                     the draw's Reference projection
               pathways_mc.draw_context / draw_params               the draw's pathway context and lever parameters
               pathways.run(draw context, draw parameters, levels, ramp)   each requested run
               LoE = run carbon 2026-2050 / the draw's own AR and AtP budgets (aesa/montecarlo_draw_budgets.csv)
  summary:     mean and the 5/25/50/75/95th percentiles (np.percentile) of carbon_kt, floor_area_Mm2, LoE_AR and
               LoE_AtP, P(LoE <= 1), and the same percentiles of annual carbon, as pathways_mc.main writes them.

The paper's check is kept: every draw's Reference carbon must equal the saved AESA draw (1e-9). Committed emissions
after 2050 are not summarised (the paper summarises them for the Reference, the Pathways and TL only).

Which runs it can take, with the method unchanged (method_allows): only lever settings, the adoption ramp and the
budget view may differ from the Reference. The draws themselves set the completion rate, the carbon factors and the
replacement path (the Reference fade with a drawn half-life), and the AR and AtP budget draws were computed with the
default completion lag; a run that sets any of these, or turns decarbonisation off, has no Monte Carlo with the paper's
method.
"""
from __future__ import annotations

import contextlib
import functools
import io
import time

import numpy as np
import pandas as pd

import miletus.core  # noqa: F401
import layout
import MonteCarlo as MC
import naming as N
import pathways as PW
import pathways_mc as PMC

from miletus.config import RunConfig

PCT = PMC.PCT
QUANTITIES = ('carbon_kt', 'floor_area_Mm2', 'LoE_AR', 'LoE_AtP')
WINDOW = PMC.WINDOW
WINDOW_ENDS = (2030, 2035, 2040, 2050)          # the reporting windows 2026-end (RunConfig.window_end)
M6 = PMC.M6
SEC_PER_DRAW_PROJECTION = 0.008       # measured (Step 4, E1): MC.project per draw
SEC_PER_DRAW_RUN = 0.0022             # pathways.run per draw and run
SEC_SETUP = 10.0


def method_allows(cfg: RunConfig):
    """(True, '') if the paper's pathway Monte Carlo can run cfg with its method unchanged, else (False, reason)."""
    d = RunConfig()
    why = []
    if cfg.replacement != d.replacement:
        why.append('the replacement path is set (the draws use the Reference path with a drawn half-life)')
    if cfg.completion_rate != d.completion_rate:
        why.append('the completion rate is set (it is one of the drawn inputs)')
    if cfg.completion_lag_months != d.completion_lag_months:
        why.append('the completion lag is set (the AR and AtP budget draws use the default lag)')
    if not cfg.multipliers_are_default():
        why.append('carbon-factor multipliers are set (the draws bootstrap the carbon factors from the case studies)')
    if not cfg.decarbonisation:
        why.append('decarbonisation is off (the carbon-factor draws include the decarbonisation paths)')
    if not cfg.absorption_is_default():
        why.append('the overbuild absorption is set (the Monte Carlo setup and the saved Reference draws it is '
                   'checked against were built with absorption by 2035)')
    return (not why), '; '.join(why)


def estimated_seconds(n_runs=1, n=None):
    n = n or n_draws()
    return SEC_SETUP + n * (SEC_PER_DRAW_PROJECTION + n_runs * SEC_PER_DRAW_RUN)


@functools.lru_cache(maxsize=1)
def setup():
    """The deterministic pathway context and parameters, the Monte Carlo setup, the carbon-factor bootstrap, the
    saved draws and the AESA draw budgets, as pathways_mc.main builds them (once per process)."""
    with contextlib.redirect_stdout(io.StringIO()):
        ctx, params, _ = PMC.deterministic()
        name, settings = MC.MC_SCENARIOS[0]
        if name != 'REF':
            raise RuntimeError('mc: the first Monte Carlo scenario must be the Reference.')
        su = MC.build_setup(settings)
        a13, red13, a45, k13 = PMC.bootstrap_factors(su)
    draws = pd.read_csv(layout.montecarlo('draws', 'REF'))
    X = draws[[N.identifier(c) for c in MC.PARAMS]].to_numpy(float)
    budgets = pd.read_csv(layout.data('aesa/montecarlo_draw_budgets.csv'))
    if len(X) != n_draws():
        raise RuntimeError('mc: the saved draws changed while being read.')
    if len(budgets) != len(draws):
        raise RuntimeError('mc: the AESA draw budgets do not match the saved draws.')
    return dict(ctx=ctx, params=params, su=su, a13=a13, red13=red13, a45=a45, k13=k13, X=X, budgets=budgets,
                years=np.asarray(ctx['years']))


@functools.lru_cache(maxsize=1)
def n_draws():
    """The number of saved draws, read from the saved draws file that setup() uses (setup itself builds the
    carbon-factor bootstrap, over 1 GB: it is not needed to count the draws)."""
    return len(pd.read_csv(layout.montecarlo('draws', 'REF'), usecols=[0]))


def simulate(runs: dict, progress=None, cancel=None):
    """Per-draw results of each run. runs: {name: (levels, ramp_name)} as pathways.run takes them (levels from
    RunConfig.lever_levels(), ramp from RunConfig.ramp_name()). progress(j, n) is called every 50 draws; cancel() -> True
    stops early (RuntimeError). Returns {name: dict(carbon_kt, floor_area_Mm2, LoE_AR, LoE_AtP: arrays of n,
    annual: n x years array of carbon, kg; windows: {end: dict(carbon_kt, floor_area_Mm2, B_AR_kt, B_AtP_kt: arrays
    of n)} over 2026-end for every reporting window, window_draws())}."""
    S = setup()
    ctx, params, su, X, budgets = S['ctx'], S['params'], S['su'], S['X'], S['budgets']
    n, ny = len(X), len(S['years'])
    out = {r: dict(annual=np.empty((n, ny)), annual_fa=np.empty((n, ny)), **{q: np.empty(n) for q in QUANTITIES})
           for r in runs}
    share_ar, share_atp = {e: np.empty(n) for e in WINDOW_ENDS}, {e: np.empty(n) for e in WINDOW_ENDS}
    pop_ref = np.asarray(ctx['pop'], float)[WINDOW]
    b_ar_ref, b_atp_ref = np.asarray(ctx['b_ar'], float), np.asarray(ctx['b_atp'], float)
    yrs = S['years'][WINDOW]
    b_ar = budgets['B_AR_kt_2026_2050'].to_numpy(float)
    b_atp = budgets['B_AtP_kt_2026_2050'].to_numpy(float)
    c_saved = budgets['carbon_kt_2026_2050'].to_numpy(float)
    for j in range(n):
        if cancel is not None and cancel():
            raise RuntimeError('mc: cancelled')
        o = MC.project(su, dict(zip(MC.PARAMS, X[j])), full=True)
        if abs(float(o['carbon'][WINDOW].sum()) / M6 / c_saved[j] - 1) > 1e-9:
            raise RuntimeError(f'mc: draw {j}: the Reference carbon differs from the AESA Monte Carlo.')
        # the draw's budgets by year differ from the Reference's only by the population path (both AR, Horup Eq. 1,
        # and AtP, Hjalsted Eq. 6, are proportional to P_NZ(t); the draws share P_NZ(2025)) and, for AR, by one number
        # (the draw's I_base): the window shares follow from the draw's population path (window_draws)
        ratio = np.asarray(o['hh'] * o['S'], float)[WINDOW] / pop_ref
        wa, wt = b_ar_ref * ratio, b_atp_ref * ratio
        for e in WINDOW_ENDS:
            m = yrs <= e
            share_ar[e][j] = float(wa[m].sum()) / float(wa.sum())
            share_atp[e][j] = float(wt[m].sum()) / float(wt.sum())
        cd = PMC.draw_context(ctx, su, o['draw'], S['a13'], S['red13'], S['a45'], S['k13'])
        params_d, _ = PMC.draw_params(params, cd, o['draw'])
        for r, (levels, ramp) in runs.items():
            if levels:
                with contextlib.redirect_stdout(io.StringIO()):
                    E = PW.run(cd, params_d, levels, ramp)['E']
                carbon, fa = np.asarray(E['carbon'], float), np.asarray(E['total'], float)
            else:                                          # the Reference: the draw itself, as pathways_mc.main
                carbon, fa = np.asarray(o['carbon'], float), np.asarray(o['gfa'], float)
            c = float(carbon[WINDOW].sum()) / M6
            d = out[r]
            d['annual'][j] = carbon
            d['annual_fa'][j] = fa
            d['carbon_kt'][j] = c
            d['floor_area_Mm2'][j] = float(fa[WINDOW].sum()) / M6
            d['LoE_AR'][j] = c / b_ar[j]
            d['LoE_AtP'][j] = c / b_atp[j]
        if progress is not None and ((j + 1) % 50 == 0 or j + 1 == n):
            progress(j + 1, n)
    for d in out.values():
        d['windows'] = window_draws(d, b_ar, b_atp, share_ar, share_atp, yrs)
    return out


def window_draws(d, b_ar, b_atp, share_ar, share_atp, yrs):
    """{end: dict(carbon_kt, floor_area_Mm2, B_AR_kt, B_AtP_kt)} per draw over 2026-end. 2050: the run's own
    per-draw values and the saved per-draw budgets themselves (aesa/montecarlo_draw_budgets.csv); a shorter window:
    the sums of the draw's annual carbon and floor area, and the saved budget x the draw's share of it in the window."""
    out = {}
    for e in WINDOW_ENDS:
        if e == WINDOW_ENDS[-1]:
            out[e] = dict(carbon_kt=d['carbon_kt'], floor_area_Mm2=d['floor_area_Mm2'], B_AR_kt=b_ar, B_AtP_kt=b_atp)
            continue
        cols = np.flatnonzero(np.r_[False, yrs <= e])          # index 0 of the annual arrays is 2025
        out[e] = dict(carbon_kt=d['annual'][:, cols].sum(axis=1) / M6, floor_area_Mm2=d['annual_fa'][:, cols].sum(axis=1) / M6,
                      B_AR_kt=b_ar * share_ar[e], B_AtP_kt=b_atp * share_atp[e])
    return out


def window_band(windows, end, user_budget_kt=None):
    """{quantity: {mean, p5 ... p95, probability_LoE_at_most_1}} over 2026-end from window_draws, with LoE = the draw's
    carbon / the draw's budget (AR, AtP) and / your fixed budget (LoE_user, when given). For 2050 the AR and AtP rows
    equal summary_rows exactly (the same arrays and operations)."""
    w = windows[end]
    vals = dict(carbon_kt=w['carbon_kt'], floor_area_Mm2=w['floor_area_Mm2'], LoE_AR=w['carbon_kt'] / w['B_AR_kt'],
                LoE_AtP=w['carbon_kt'] / w['B_AtP_kt'])
    if user_budget_kt is not None and user_budget_kt > 0:
        vals['LoE_user'] = w['carbon_kt'] / user_budget_kt
    out = {}
    for q, v in vals.items():
        e = dict(mean=float(v.mean()), **{f'p{p}': float(np.percentile(v, p)) for p in PCT})
        e['probability_LoE_at_most_1'] = float(np.mean(v <= 1.0)) if q.startswith('LoE') else None
        out[q] = e
    return out


def summary_rows(name, d):
    """The summary rows of one run, as pathways_mc.main writes montecarlo_summary.csv (without the committed rows)."""
    rows = []
    for q in QUANTITIES:
        v = d[q]
        e = dict(run=name, quantity=q, mean=float(v.mean()), **{f'p{p}': float(np.percentile(v, p)) for p in PCT})
        if q.startswith('LoE'):
            e['probability_LoE_at_most_1'] = float(np.mean(v <= 1.0))
        rows.append(e)
    return rows


def annual_rows(name, d, years=None):
    """The annual rows of one run, as pathways_mc.main writes montecarlo_annual.csv."""
    years = setup()['years'] if years is None else years
    a = d['annual']
    return [dict(run=name, year=int(y), **{f'carbon_kt_p{p}': float(np.percentile(a[:, i], p) / M6) for p in PCT},
                 carbon_kt_mean=float(a[:, i].mean() / M6))
            for i, y in enumerate(years) if y >= 2026]


def draws_key(cfg: RunConfig):
    """The settings the draws depend on: cfg without the reporting options (budget view, your budget, window), as
    share-link text (the key of an on-demand result: one simulation serves every budget and window)."""
    from miletus.record import settings
    from miletus.share import encode
    d = settings(cfg)
    for k in ('budget', 'user_budget_total_kt', 'user_budget_kt', 'window_end'):
        d.pop(k, None)
    return encode(RunConfig(**d))


def mc_name(cfg: RunConfig):
    """The name a run's band is stored under: the run label (run.run_label) with '-' as '_', as the paper's files."""
    from miletus.run import run_label
    return run_label(cfg)[0].replace('-', '_')


def band(cfg: RunConfig, progress=None, cancel=None, with_windows=False):
    """The full Monte Carlo band of one run (method_allows must hold): (summary DataFrame, annual DataFrame,
    seconds). The summary rows are in the paper's montecarlo_summary.csv layout, the annual rows in its
    montecarlo_annual.csv layout. with_windows: also the per-draw window totals (window_draws), for window_band."""
    ok, why = method_allows(cfg)
    if not ok:
        raise ValueError(f'mc: no Monte Carlo with the paper\'s method for this run: {why}')
    t = time.perf_counter()
    name = mc_name(cfg)
    res = simulate({name: (cfg.lever_levels(), cfg.ramp_name())}, progress=progress, cancel=cancel)[name]
    s = N.columns(pd.DataFrame(summary_rows(name, res)))
    a = N.columns(pd.DataFrame(annual_rows(name, res)))
    if with_windows:
        return s, a, time.perf_counter() - t, res['windows']
    return s, a, time.perf_counter() - t


def as_band(summary: pd.DataFrame):
    """{quantity: {mean, p5 ... p95, probability_LoE_at_most_1}}, as run.mc_band returns it."""
    cols = ['mean', 'p5', 'p25', 'p50', 'p75', 'p95', 'probability_LoE_at_most_1']
    return {r['quantity']: {c: (None if c not in r or pd.isna(r[c]) else float(r[c])) for c in cols}
            for _, r in summary.iterrows()}
