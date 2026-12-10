"""run(config) -> RunResult: one Miletus run on the paper model.

The chain is the paper's own (pathways.py): a projection state (validation.run_boss with the run's projection
settings) -> the run context (pathways.base_context) -> pathways.run with the lever levels and the ramp ->
pathways.metrics / annual_rows. Miletus adds three things, each a decision in docs/DECISIONS.md:

* D4  the lever parameters are resolved once on the paper Reference and held for every run;
* D3  the AR budget follows the paper's shared-parameter rule (boundaries.AR_BASE_RULE): a run that changes the
      completion rate, the completion lag or the level of the carbon factors gets its own AR base, computed with the
      paper's functions (boundaries.window_base, boundaries.base_with_factors, aesa.boundary_ar); every result says
      whether its AR budget differs from the default, with the old and new values;
* D8  carbon-factor multipliers by typology x stage, applied to the run context (see _apply_multipliers).
With every option at its default the chain is exactly the paper's and the result equals pathways/runs.csv.
"""
from __future__ import annotations

import contextlib
import copy
import functools
import os
import io
import time
from dataclasses import dataclass, field

import numpy as np
import pandas as pd

import miletus.core  # noqa: F401  (puts the paper core on sys.path)
import aesa
import boundaries as BD
import levers as LV
import naming as N
import pathways as PW
import validation

from miletus import flags as FL
from miletus import materials as MA
from miletus import window as W
from miletus.config import RunConfig

M6 = 1e6


@dataclass
class RunResult:
    config: RunConfig
    run_label: str                     # the paper's run name where the run is one of the paper's
    metrics: dict                      # pathways.metrics, with the column names of pathways/runs.csv
    annual: pd.DataFrame               # pathways.annual_rows, with the column names of pathways/annual.csv
    budget: str                        # 'AR' or 'AtP' (the view the user asked for)
    loe: float                         # the LoE in that view
    flags: dict = field(default_factory=dict)     # everything the app must tell the user (miletus/flags.py)
    mc_band: dict | None = None        # the paper's precomputed Monte Carlo band of this run (None: the paper has none)
    mc_band_annual: pd.DataFrame | None = None   # the same band by year (year, p5 ... p95, mean of carbon_kt)
    # the Monte Carlo band from any source (D20): 'paper' (= mc_band), 'miletus_precomputed' (the Monte Carlo menu,
    # computed by Miletus with the paper's method), 'on_demand' (set by miletus.mc.band, in the app) or 'none'
    mc_band_source: str = 'none'
    uncertainty: dict | None = None
    uncertainty_annual: pd.DataFrame | None = None
    bands: pd.DataFrame | None = None  # floor area and carbon 2026-2050 by in-scope demand band (pathways/bands.csv)
    bands_annual: pd.DataFrame | None = None   # the same by year (pathways/bands_annual.csv)
    seconds: float = 0.0
    # 'validated' (one of the published runs, every other option at its default) or 'exploratory', with the reasons
    # (miletus/flags.py setting)
    setting: str = 'exploratory'
    setting_reasons: list = field(default_factory=list)
    # annual carbon (kt) by material and soil (miletus/materials.py, D24), or None with the reason (runs with L8)
    materials: pd.DataFrame | None = None
    materials_note: str = ''


# ---------------------------------------------------------------- projection settings and states ----
def projection_settings(cfg: RunConfig, for_ar_base=False):
    """The projection.py settings of the run (only those that differ from the paper's scenario settings).
    for_ar_base: the settings that move the AR base (completion rate and lag) on the Reference scenario."""
    d = RunConfig()
    if for_ar_base:                       # D3: replacement never enters the AR base (boundaries.AR_BASE_RULE)
        s = dict(PW.SCENARIOS['REF'][1])
    elif cfg.replacement == 'CONST':      # D15: the paper's constant-rate code path with the user's rate
        s = dict(REPLACEMENT_VARIANT='CONST', REPLACEMENT_CONST_RATE=cfg.constant_rate())
    else:
        s = dict(PW.SCENARIOS[cfg.replacement][1])
    if cfg.completion_rate != d.completion_rate:
        s['COMPLETION_RATE'] = float(cfg.completion_rate)
    if cfg.completion_lag_months != d.completion_lag_months:
        s['COMPLETION_LAG_MONTHS'] = int(cfg.completion_lag_months)
    if not cfg.decarbonisation and not for_ar_base:
        s.update(PW_FROZEN)
    if not cfg.absorption_is_default() and not for_ar_base:
        # D23: the paper's own setting (Sensitivity.py '2026 overbuild' rows); the AR base is built from past
        # building only (boundaries: 'future building only' for these rows), so it never enters for_ar_base
        s['OVERBUILD_ABSORPTION_END'] = cfg.absorption_end()
    return s


# Sensitivity.FROZEN_CASE: the paper's frozen-technology settings (2025 factors held)
PW_FROZEN = dict(DECARB_MODE='none', DECARB_A45='held')


def _key(settings):
    return tuple(sorted(settings.items()))


@functools.lru_cache(maxsize=16)
def _state(key):
    with contextlib.redirect_stdout(io.StringIO()):
        return validation.run_boss(**dict(key))


@contextlib.contextmanager
def _projection_globals(settings):
    """pathways.base_context reads some projection settings as module globals (validation.projection, reset to the
    defaults after every run_boss): set the run's settings for the duration of the context build."""
    P = validation.projection
    old = {k: getattr(P, k) for k in settings}
    try:
        for k, v in settings.items():
            setattr(P, k, v)
        yield
    finally:
        for k, v in old.items():
            setattr(P, k, v)


@functools.lru_cache(maxsize=1)
def _bounds():
    return PW.boundaries()


@functools.lru_cache(maxsize=16)
def _context(key, scenario):
    settings = dict(key)
    B = _state(key)          # first: run_boss reloads projection.py, which resets its module globals
    with _projection_globals(settings):
        return PW.base_context(B, scenario, _bounds())


@functools.lru_cache(maxsize=1)
def _params():
    """D4: the lever parameters resolved on the paper Reference, held for every run."""
    with contextlib.redirect_stdout(io.StringIO()):
        return PW.resolve_params(_state(_key(dict(PW.SCENARIOS['REF'][1]))))


# ---------------------------------------------------------------- D3: the AR budget ----
@functools.lru_cache(maxsize=1)
def _aesa_reference():
    a = pd.read_csv(PW.FILE_PB_ANNUAL, float_precision='round_trip')
    a = a[a['scenario'] == PW.REFERENCE].set_index('year')
    return a


def ar_series(i_base):
    """B_AR(t) (kg/yr) over pathways.WINDOW for the base impact i_base (kg/yr): aesa.boundary_ar (Horup Eq. 1) with
    the Reference population paths of aesa/annual.csv and the adopted source pair."""
    a = _aesa_reference()
    sp = BD.SOURCE_PAIRS[BD.SOURCE_PAIR]
    t0 = BD.T0
    yrs = list(range(PW.WINDOW[0], PW.WINDOW[1] + 1))
    return np.asarray(aesa.boundary_ar(sp['sos'], i_base, sp['i_glob'], a.loc[yrs, 'P_NZ'].values,
                                       a.loc[yrs, 'P_W'].values, a.loc[t0, 'P_NZ'], a.loc[t0, 'P_W']), float)


@functools.lru_cache(maxsize=16)
def ar_base(key, mult_key):
    """I_sec,base (kg/yr) of a run by the paper's rule: window_base of the projection state with the run's completion
    settings; with factor multipliers, base_with_factors on that state's history at the multiplied factors (the
    paper's one_at_a_time_bases, 'Single case study' rows)."""
    B = _state(key)
    i_base, hist = BD.window_base(B, BD.AR_BASE_WINDOW)
    if mult_key is None:
        return float(i_base)
    typ = list(B['typ_names'])
    mf = pd.read_csv(BD.projection.FILE_FACTORS_MATERIAL)
    a13 = mf[mf['Stage'] == 'A1-A3'].groupby('Typology')['kgCO2e_per_m2'].sum().reindex(typ).values
    a45 = mf[mf['Stage'] == 'A4-A5'].groupby('Typology')['kgCO2e_per_m2'].sum().reindex(typ).values
    up, age = BD.reference_factors(B, typ)
    if not np.allclose(a13 + a45, up, rtol=1e-12, atol=0):
        raise RuntimeError('ar_base: A1-A3 + A4-A5 do not add up to the paper\'s upfront factors.')
    m = dict(mult_key)
    k13 = np.array([m[t][0] for t in typ])
    k45 = np.array([m[t][1] for t in typ])
    kb = np.array([m[t][2] for t in typ])
    return float(BD.base_with_factors(hist, typ, k13 * a13 + k45 * a45, BD.AR_BASE_WINDOW,
                                      None if age is None else age * kb[:, None]))


# ---------------------------------------------------------------- D8: factor multipliers ----
def _mult_key(cfg):
    if cfg.multipliers_are_default():
        return None
    out = []
    for t in ('Detached', 'Townhouses', 'Apartments'):
        m = cfg.factor_multipliers.get(t)
        out.append((t, (1.0, 1.0, 1.0) if m is None else (m.a1_a3, m.a4_a5, m.b2_b4)))
    return tuple(out)


def _apply_multipliers(ctx, mult_key):
    """A copy of the run context with the present-day carbon factors multiplied by typology and stage:
    k13 on the A1-A3 term (a13_2025, its decarbonisation red13, the A1-A3 part of the construction intensity, and the
    L10 class paths), k45 on the A4-A5 term (a45_2025, red45, the A4-A5 part of the intensity), kB on the B2/B4
    events (the in-window event kernels, their A1-A3 parts, and the committed event profiles). Soil is untouched."""
    ctx = dict(ctx)
    m = dict(mult_key)
    fi = dict(ctx['fwd_inputs'])
    for k in ('intensity', 'intensity_upfront'):
        fi[k] = {t: np.asarray(v, float)
                 + (m[t][0] - 1.0) * (float(ctx['a13_2025'][t]) - np.asarray(ctx['red13'][t], float))
                 + (m[t][1] - 1.0) * (float(ctx['a45_2025'][t]) - np.asarray(ctx['red45'][t], float))
                 for t, v in fi[k].items()}
    if fi.get('events') is not None:
        fi['events'] = {t: np.asarray(v, float) * m[t][2] for t, v in fi['events'].items()}
    ctx['fwd_inputs'] = fi
    ctx['a13_2025'] = {t: float(v) * m[t][0] for t, v in ctx['a13_2025'].items()}
    ctx['a45_2025'] = {t: float(v) * m[t][1] for t, v in ctx['a45_2025'].items()}
    ctx['red13'] = {t: np.asarray(v, float) * m[t][0] for t, v in ctx['red13'].items()}
    ctx['red45'] = {t: np.asarray(v, float) * m[t][1] for t, v in ctx['red45'].items()}
    if ctx.get('events') is not None:
        ctx['events'] = fi['events']
    if ctx.get('events_a13') is not None:
        ctx['events_a13'] = {t: np.asarray(v, float) * m[t][2] for t, v in ctx['events_a13'].items()}
    if ctx.get('events_a13_class') is not None:
        ctx['events_a13_class'] = {t: {c: np.asarray(v, float) * m[t][2] for c, v in d.items()}
                                   for t, d in ctx['events_a13_class'].items()}
    if ctx.get('a13_class') is not None:
        ctx['a13_class'] = {t: {c: np.asarray(v, float) * m[t][0] for c, v in d.items()}
                            for t, d in ctx['a13_class'].items()}
    prof = {}
    for t, p in ctx['profile'].items():
        p = p.copy()
        p['kg_per_m2'] = p['kg_per_m2'] * m[t][2]
        prof[t] = p
    ctx['profile'] = prof
    if ctx.get('committed_class'):
        cc = copy.copy(ctx['committed_class'])
        for (t, k), (pc, f) in list(cc.items()):
            pc = pc.copy()
            pc['kg_per_m2'] = pc['kg_per_m2'] * m[t][2]
            cc[(t, k)] = (pc, f)
        ctx['committed_class'] = cc
    return ctx


# ---------------------------------------------------------------- Monte Carlo band (precomputed, D7) ----
MC_SUMMARY = 'pathways/montecarlo_summary.csv'     # pathways_mc.py: the Reference, the Pathways and TL (5,000 draws)


@functools.lru_cache(maxsize=1)
def _mc_summary():
    import layout
    return pd.read_csv(layout.data(MC_SUMMARY), float_precision='round_trip')


def mc_band(run_name):
    """{quantity: {mean, p5, p25, p50, p75, p95, probability_LoE_at_most_1}} of the precomputed pathway Monte Carlo
    for a run with a band (flags.MC_BAND_RUNS), else None."""
    if run_name is None:
        return None
    d = _mc_summary()
    rows = d[d['run'] == run_name.replace('-', '_')]
    if rows.empty:
        raise RuntimeError(f'mc_band: no Monte Carlo summary rows for {run_name!r} in {MC_SUMMARY}.')
    cols = ['mean', 'p5', 'p25', 'p50', 'p75', 'p95', 'probability_LoE_at_most_1']
    return {r['quantity']: {c: (None if pd.isna(r[c]) else float(r[c])) for c in cols} for _, r in rows.iterrows()}


MC_ANNUAL = 'pathways/montecarlo_annual.csv'


@functools.lru_cache(maxsize=1)
def _mc_annual():
    import layout
    return pd.read_csv(layout.data(MC_ANNUAL), float_precision='round_trip')


def mc_band_annual(run_name):
    """Annual carbon (kt/yr) percentiles of the precomputed pathway Monte Carlo for a run with a band, else None."""
    if run_name is None:
        return None
    d = _mc_annual()
    rows = d[d['run'] == run_name.replace('-', '_')].drop(columns='run').reset_index(drop=True)
    if rows.empty:
        raise RuntimeError(f'mc_band_annual: no rows for {run_name!r} in {MC_ANNUAL}.')
    return rows


# ---------------------------------------------------------------- run ----
MENU_SUMMARY = 'pathways/miletus_mc_summary.csv'   # scripts/build_mc_menu.py (D20); absent until the menu is built
MENU_ANNUAL = 'pathways/miletus_mc_annual.csv'


@functools.lru_cache(maxsize=1)
def _menu():
    import layout
    p, q = layout.data(MENU_SUMMARY), layout.data(MENU_ANNUAL)
    if not (os.path.exists(p) and os.path.exists(q)):
        return None, None
    return (pd.read_csv(p, float_precision='round_trip'), pd.read_csv(q, float_precision='round_trip'))


def menu_band(cfg: RunConfig, run_name: str):
    """The Monte Carlo menu band of a run (D20), or (None, None): the run must be in the menu (a single lever, a
    strategy, a Pathway or TL, by 2030, 2035 or 2045) or in the extended menu (D36, miletus/menu_ext.py: lever pairs,
    within-strategy combinations, custom values 0.25/0.5/0.75, by 2035) with every option the draws set at its default
    (the replacement path, the completion rate and lag, the carbon factors, decarbonisation; mc.method_allows)."""
    d = RunConfig()
    default = (cfg.replacement == d.replacement and cfg.completion_rate == d.completion_rate
               and cfg.completion_lag_months == d.completion_lag_months and cfg.multipliers_are_default()
               and cfg.decarbonisation and cfg.absorption_is_default())
    S, A = _menu()
    if not default or S is None:
        return None, None
    key = run_name.replace('-', '_')
    rows = S[S['run'] == key]
    if rows.empty:                                  # the extended menu (D36): index, parts loaded when first needed
        from miletus import menu_ext
        return menu_ext.band(cfg)
    cols = ['mean', 'p5', 'p25', 'p50', 'p75', 'p95', 'probability_LoE_at_most_1']
    band = {r['quantity']: {c: (None if pd.isna(r[c]) else float(r[c])) for c in cols} for _, r in rows.iterrows()}
    return band, A[A['run'] == key].drop(columns='run').reset_index(drop=True)


def run_label(cfg: RunConfig):
    """(run name, setting) as pathways.compute names its published runs, e.g. ('REF', 'reference'),
    ('L4-tl', 'tl'), ('pathway-moderate-by2045', 'moderate'), ('TL', 'tl'); any other configuration:
    ('custom: L2:tl+L5:0.3', 'custom'), with the ramp appended when it is not the adopted one."""
    levels = cfg.lever_levels()
    rn = cfg.ramp_name()
    if not levels:
        return cfg.replacement, 'reference'
    vals = set(levels.values())
    if len(vals) == 1 and isinstance(next(iter(vals)), str):
        s = next(iter(vals))
        if set(levels) == set(LV.LEVERS) and s == 'tl':
            return ('TL' if rn is None else f'TL-{rn}'), 'tl'
        for P in tuple(LV.STRATEGIES) + (LV.PATHWAY,):
            if levels == LV.pathway_levers(P, s):
                return PW.run_name(P, s, rn), s
        if len(levels) == 1:
            return PW.run_name(next(iter(levels)), s, rn), s
    return 'custom: ' + LV.label(levels) + (f' ({rn})' if rn else ''), 'custom'


def run(config: RunConfig | dict | None = None) -> RunResult:
    """One run. `config` a RunConfig, a dict of RunConfig fields, or None (the paper's Reference)."""
    t = time.perf_counter()
    cfg = config if isinstance(config, RunConfig) else RunConfig(**(config or {}))
    settings = projection_settings(cfg)
    key = _key(settings)
    ctx = _context(key, cfg.replacement)
    mk = _mult_key(cfg)
    if mk is not None:
        ctx = _apply_multipliers(ctx, mk)
    # D3: the AR budget
    default_i = ar_base(_key(dict(PW.SCENARIOS['REF'][1])), None)
    reasons = tuple(cfg.ar_recompute_reasons())
    b_ar_default = np.asarray(ctx['b_ar'], float)
    if reasons:
        i_new = ar_base(_key(projection_settings(cfg, for_ar_base=True)), mk)
        ctx = dict(ctx, b_ar=ar_series(i_new))
    else:
        i_new = default_i
    levels = cfg.lever_levels()
    label, setting = run_label(cfg)
    with contextlib.redirect_stdout(io.StringIO()):
        R = PW.run(ctx, _params(), levels, cfg.ramp_name())
        m = PW.metrics(ctx, R, label, setting)
        annual = pd.DataFrame(PW.annual_rows(ctx, R, label))
        bands = pd.DataFrame([b for b in PW.band_rows(ctx, R, label) if b['definition'] == 'in_scope'])
        bands_annual = pd.DataFrame(PW.band_annual_rows(ctx, R, label))
    materials, materials_note = _materials(cfg, key, ctx, R, mk, annual)
    # the paper's published column names (pathways._csv writes every table through naming.columns)
    m = N.columns(pd.DataFrame([m])).iloc[0].to_dict()
    annual = N.columns(annual)
    bands = N.columns(bands.drop(columns='definition'))
    bands_annual = N.columns(bands_annual)
    ar = dict(default_I_sec_base_kg=default_i, I_sec_base_kg=i_new,
              default_B_AR_kt_2026_2050=float(b_ar_default.sum() / M6),
              B_AR_kt_2026_2050=float(np.asarray(ctx['b_ar'], float).sum() / M6))
    fl = FL.flags(cfg, label, ar, reasons)
    kind, why = FL.setting(cfg, label)
    band, band_annual = mc_band(fl['mc_band_run']), mc_band_annual(fl['mc_band_run'])
    source, unc, unc_annual = ('paper', band, band_annual) if band is not None else ('none', None, None)
    if band is None:
        unc, unc_annual = menu_band(cfg, label)
        source = 'none' if unc is None else 'miletus_precomputed'
    r = RunResult(config=cfg, run_label=label, metrics=m, annual=annual, budget=cfg.budget,
                     loe=float(m['LoE_AR' if cfg.budget == 'AR' else 'LoE_AtP']), flags=fl,
                     mc_band=band, mc_band_annual=band_annual, mc_band_source=source, uncertainty=unc,
                     uncertainty_annual=unc_annual, bands=bands, bands_annual=bands_annual,
                     seconds=time.perf_counter() - t, setting=kind, setting_reasons=why, materials=materials,
                     materials_note=materials_note)
    if cfg.budget == 'user' or cfg.window_end != 2050:   # the reported view (miletus/window.py); else the metric
        r.loe = W.view(r)['loe']
    return r


def _materials(cfg, key, ctx, R, mk, annual):
    """(annual carbon by material, '') or (None, reason). D24: without levers and multipliers, the projection's own
    split (flow_annual, as the paper exports it); otherwise materials.split on the run (equal to the projection split
    at no levers to 1e-15, tests/test_materials.py); runs with L8 are not split."""
    years = [int(y) for y in annual['year']]
    if 'L8' in cfg.lever_levels():
        return None, MA.L8_REASON
    if not cfg.lever_levels() and mk is None:
        fa = _state(key)['flow_annual']
        if [int(y) for y in fa.index] != years or set(fa.columns) != set(MA.MATERIALS) | {MA.SOIL}:
            raise RuntimeError('run: the projection material split does not cover the run\'s years.')
        parts = {g: np.r_[0.0, fa[g].to_numpy(float)] for g in fa.columns}
    else:
        parts = MA.split(key, ctx, R, mk)
    return MA.annual_table(parts, years, annual['carbon_kt']), ''
