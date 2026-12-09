"""Lever contributions of one configuration, computed only with run() (no model code here).

Three views, as in the paper (pathways.py):
* single-lever effects: each active lever alone, at its level, against the same configuration with no levers;
* the sequential waterfall: no levers -> + L1 -> ... -> + L10 in PAS 2080 order (pathways.waterfall), every active
  lever at its level, each step credited with what remains after the levers before it (order-dependent);
* the exact Shapley split (pathways.shapley, exact rational arithmetic): order-free; 2^n runs for n active levers,
  so the app runs it on request (D7).
With the Moderate, Ambitious or TL configuration the waterfall equals the paper's waterfall.csv /
waterfall_tl_from_reference.csv and the Shapley values equal shapley.csv (tests/test_contributions.py).
"""
from __future__ import annotations

import pandas as pd

import miletus.core  # noqa: F401
import levers as LV
import naming as N
import pathways as PW

from miletus.config import RunConfig
from miletus.run import run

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


def _values(cfg, levels):
    m = run(with_levers(cfg, levels)).metrics
    return {k: float(m[k]) for k in METRICS}


def single_lever(cfg: RunConfig) -> pd.DataFrame:
    """One row per active lever: the reduction it gives alone (no-lever value minus single-lever value)."""
    base = _values(cfg, {})
    rows = []
    for L, lev in active_levers(cfg).items():
        v = _values(cfg, {L: lev})
        rows.append(dict(lever=L, name=N.LEVERS[L], level=lev,
                         **{f'reduction_{k}': base[k] - v[k] for k in METRICS}, **{k: v[k] for k in METRICS}))
    return pd.DataFrame(rows)


def waterfall(cfg: RunConfig) -> pd.DataFrame:
    """Sequential steps: step 0 = no levers, then + each active lever in PAS 2080 order. reduction_* is the step's
    change (previous minus this step), so the reductions add up to no-lever minus all-lever values."""
    acc, rows, prev = {}, [], None
    steps = [('none', 'No levers', {})]
    for L, lev in active_levers(cfg).items():
        acc[L] = lev
        steps.append((L, f'+ {L} {N.LEVERS[L]}', dict(acc)))
    for i, (sid, label, levels) in enumerate(steps):
        v = _values(cfg, levels)
        rows.append(dict(step=i, step_id=sid, label=label, levels=LV.label(levels), **{k: v[k] for k in METRICS},
                         **{f'reduction_{k}': (0.0 if prev is None else prev[k] - v[k]) for k in METRICS}))
        prev = v
    return pd.DataFrame(rows)


def shapley(cfg: RunConfig, metrics=SHAPLEY_METRICS) -> pd.DataFrame:
    """Exact Shapley split of the reduction (no levers minus all active levers) among the active levers, with the
    paper's function (pathways.shapley, exact rational arithmetic); every subset is a run (2^n runs)."""
    act = active_levers(cfg)
    players = tuple(act)
    vals = {m: {} for m in metrics}
    for S in PW.subsets(players):
        v = _values(cfg, {L: act[L] for L in players if L in S})
        for m in metrics:
            vals[m][S] = v[m]
    rows = []
    for m in metrics:
        r_, _ = PW.shapley_rows(vals[m], players, 'custom', m, dict(LV.LEVER_NAMES))
        rows += r_
    return pd.DataFrame(rows)


def shapley_run_count(cfg: RunConfig) -> int:
    return 2 ** len(active_levers(cfg))
