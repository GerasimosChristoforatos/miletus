"""Lever contributions of one configuration, computed only with run() (no model code here).

Three views, as in the paper (pathways.py):
* single-lever effects: each active lever alone, at its level, against the same configuration with no levers;
* the sequential waterfall: no levers -> + L1 -> ... -> + L10 in PAS 2080 order (pathways.waterfall), every active
  lever at its level, each step credited with what remains after the levers before it (order-dependent);
* the exact Shapley split (pathways.shapley, exact rational arithmetic): order-free; 2^n runs for n active levers,
  so the app runs it on request (D7), except for the Moderate and Ambitious Pathways and TL, precomputed offline
  (scripts/build_shapley_nz.py, byte-identical to the paper's shapley.csv) and read by precomputed_shapley().
With the Moderate, Ambitious or TL configuration the waterfall equals the paper's waterfall.csv /
waterfall_tl_from_reference.csv and the Shapley values equal shapley.csv (tests/test_contributions.py).
"""
from __future__ import annotations

import functools

import pandas as pd

import miletus.core  # noqa: F401
import layout
import levers as LV
import naming as N
import pathways as PW

from miletus import window as W
from miletus.config import RunConfig
from miletus.flags import mc_band_run
from miletus.run import run, run_label

METRICS = ('carbon_kt', 'LoE_AR', 'LoE_AtP', 'floor_area_Mm2')
SHAPLEY_METRICS = PW.SHAPLEY_METRICS          # ('carbon_kt', 'LoE_AR', 'LoE_AtP'), as the paper


def active_levers(cfg: RunConfig) -> dict:
    """{lever: level} of the active levers, in PAS 2080 order (L1 ... L10)."""
    lv = cfg.lever_levels()
    return {L: lv[L] for L in LV.LEVERS if L in lv}


def with_levers(cfg: RunConfig, levels: dict) -> RunConfig:
    """The same configuration with exactly these levers (no preset)."""
    d = cfg.model_dump()
    d.pop('preset_level', None)
    d.update(preset='none', levers=dict(levels))
    return RunConfig(**d)


def _values(cfg, levels, end=None):
    """carbon, LoE AR and AtP, floor area of cfg with these levers: the published 2026-2050 metrics, or over the
    reporting window 2026-end (window.results: the window's years only, D41)."""
    r = run(with_levers(cfg, levels))
    m = r.metrics if end in (None, 2050) else W.results(r, end)
    return {k: float(m[k]) for k in METRICS}


def single_lever(cfg: RunConfig, end=None) -> pd.DataFrame:
    """One row per active lever: the reduction it gives alone (no-lever value minus single-lever value), over
    2026-2050 or the window 2026-end."""
    base = _values(cfg, {}, end)
    rows = []
    for L, lev in active_levers(cfg).items():
        v = _values(cfg, {L: lev}, end)
        rows.append(dict(lever=L, name=N.LEVERS[L], level=lev,
                         **{f'reduction_{k}': base[k] - v[k] for k in METRICS}, **{k: v[k] for k in METRICS}))
    return pd.DataFrame(rows)


def waterfall(cfg: RunConfig, end=None) -> pd.DataFrame:
    """Sequential steps: step 0 = no levers, then + each active lever in PAS 2080 order. reduction_* is the step's
    change (previous minus this step), so the reductions add up to no-lever minus all-lever values. Over 2026-2050 or
    the window 2026-end."""
    acc, rows, prev = {}, [], None
    steps = [('none', 'No levers', {})]
    for L, lev in active_levers(cfg).items():
        acc[L] = lev
        steps.append((L, f'+ {L} {N.LEVERS[L]}', dict(acc)))
    for i, (sid, label, levels) in enumerate(steps):
        v = _values(cfg, levels, end)
        rows.append(dict(step=i, step_id=sid, label=label, levels=LV.label(levels), **{k: v[k] for k in METRICS},
                         **{f'reduction_{k}': (0.0 if prev is None else prev[k] - v[k]) for k in METRICS}))
        prev = v
    return pd.DataFrame(rows)


def shapley(cfg: RunConfig, metrics=SHAPLEY_METRICS, end=None) -> pd.DataFrame:
    """Exact Shapley split of the reduction (no levers minus all active levers) among the active levers, with the
    paper's function (pathways.shapley, exact rational arithmetic); every subset is a run (2^n runs). Over 2026-2050
    or the window 2026-end (the same function on the window's values)."""
    act = active_levers(cfg)
    players = tuple(act)
    vals = {m: {} for m in metrics}
    for S in PW.subsets(players):
        v = _values(cfg, {L: act[L] for L in players if L in S}, end)
        for m in metrics:
            vals[m][S] = v[m]
    rows = []
    for m in metrics:
        r_, _ = PW.shapley_rows(vals[m], players, 'custom', m, dict(LV.LEVER_NAMES))
        rows += r_
    return pd.DataFrame(rows)


def shapley_run_count(cfg: RunConfig) -> int:
    return 2 ** len(active_levers(cfg))


# ---------------------------------------------------------------- precomputed Shapley split (offline) ----
SHAPLEY_PRESETS = 'pathways/shapley_presets.csv'     # scripts/build_shapley_nz.py
SHAPLEY_PRESET_GAMES = {'pathway-moderate': 'levers_moderate', 'pathway-ambitious': 'levers_ambitious',
                        'TL': 'levers_tl'}


@functools.lru_cache(maxsize=1)
def _shapley_presets():
    return pd.read_csv(layout.data(SHAPLEY_PRESETS), float_precision='round_trip')


def precomputed_shapley(cfg: RunConfig):
    """The precomputed exact Shapley split of cfg (columns as shapley()), or None if there is none: cfg must be the
    Moderate or Ambitious Pathway or TL with every other option at its default, the same rule as the precomputed
    Monte Carlo band (flags.mc_band_run). The budget view does not enter: the split covers carbon, LoE AR and AtP."""
    game = SHAPLEY_PRESET_GAMES.get(mc_band_run(cfg, run_label(cfg)[0]))
    if game is None:
        return None
    df = _shapley_presets()
    df = df[df['game'] == game].reset_index(drop=True)
    if df.empty:
        raise RuntimeError(f'precomputed_shapley: no rows for {game!r} in {SHAPLEY_PRESETS}.')
    return df


SHAPLEY_MENU = 'pathways/miletus_shapley_menu.csv'   # scripts/build_mc_menu.py (D20); absent until the menu is built


@functools.lru_cache(maxsize=1)
def _shapley_menu():
    import os
    p = layout.data(SHAPLEY_MENU)
    return pd.read_csv(p, float_precision='round_trip') if os.path.exists(p) else None


def menu_shapley(cfg: RunConfig):
    """The exact Shapley split of a multi-lever menu run (a strategy, a Pathway or TL by 2030, 2035 or 2045), computed
    offline by Miletus (contributions.shapley, D20), or None. Only with every option other than the levers, the ramp
    and the budget view at its default (the split was computed so). precomputed_shapley() gives the paper's own."""
    d = RunConfig()
    if not (cfg.replacement == d.replacement and cfg.completion_rate == d.completion_rate
            and cfg.completion_lag_months == d.completion_lag_months and cfg.multipliers_are_default()
            and cfg.decarbonisation and cfg.absorption_is_default()):
        return None
    df = _shapley_menu()
    if df is None:
        return None
    game = run_label(cfg)[0].replace('-', '_')
    df = df[df['game'] == game].reset_index(drop=True)
    if df.empty:                                    # the extended menu (D36)
        from miletus import menu_ext
        ext = menu_ext.shapley(cfg)
        return None if ext is None else ext.assign(game=game)[['game', 'metric', 'player', 'name', 'reduction',
                                                                'share_of_total']]
    return df
