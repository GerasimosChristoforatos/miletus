"""Result flags: what the app must tell the user about a run, collected in one place (RunResult.flags).

* ar_budget_changed   D3: the AR budget differs from the default (completion rate, completion lag or carbon-factor
                      level changed), with the old and new values and the reasons;
* outside_paper_range every option set outside the range the paper tested, with that range (decision R1);
* mc_band_available   whether a precomputed Monte Carlo band exists for this exact run (D7: Monte Carlo is offline);
* miletus_option_used whether an option the paper does not have is on (e.g. the constant replacement rate, D15).
"""
from __future__ import annotations

import functools
import os

import numpy as np
import pandas as pd

import miletus.core  # noqa: F401
import _paths

from miletus.config import NAMED_RAMPS, TYPOLOGIES, RunConfig

# the ranges the paper tested (sensitivity/reference_carbon.csv, the one-at-a-time rows; pathways/runs.csv)
PAPER_COMPLETION_RATE = (0.93, 0.96)
PAPER_COMPLETION_LAG = (0, 19)
PAPER_RAMP_END = (2030, 2045)
PAPER_ABSORPTION_END = (2030, 2045)       # by 2030 / by 2035 / by 2045, plus never (Sensitivity.py)
# runs with a precomputed Monte Carlo band (precomputed/<pack>/data): the Reference (montecarlo/summary_REF.csv)
# and the pathway Monte Carlo (pathways/montecarlo_summary.csv: the Moderate and Ambitious Pathways and TL)
MC_BAND_RUNS = ('REF', 'pathway-moderate', 'pathway-ambitious', 'TL')
# overbuild absorption timings the paper evaluated besides its rule (by 2035): sensitivity/reference_carbon.csv rows
# of Sensitivity.py, on the Reference without levers (D23)
PUBLISHED_ABSORPTION = {'by2030': 'Overbuild absorbed by 2030', 'by2045': 'Overbuild absorbed by 2045',
                        'never': 'Overbuild never absorbed'}


@functools.lru_cache(maxsize=1)
def paper_multiplier_span():
    """{typology: (low, high)}: the carbon-factor levels the paper tested, as multipliers of the adopted factors:
    the lowest and highest single case study (the widest of its factor rows; the jackknife rows lie inside),
    factors_typology.csv emb_building_min / max over embodied_materials (Sensitivity.carbon_with). The paper scales
    every stage of a typology together."""
    tf = pd.read_csv(os.path.join(_paths.OUTPUT_ROOT, 'data', 'factors', 'factors_typology.csv'),
                     float_precision='round_trip').set_index('Typology')
    k = {c: tf[c] / tf['embodied_materials'] for c in ('emb_building_min', 'emb_building_max', 'emb_jackknife_min',
                                                       'emb_jackknife_max')}
    return {t: (float(min(v[t] for v in k.values())), float(max(v[t] for v in k.values()))) for t in TYPOLOGIES}


@functools.lru_cache(maxsize=1)
def paper_replacement_span():
    """(min, max) net replacement rate (fraction per year, 2026-2050) over the paper's four paths Low, Reference, High
    and Very High (projection rate_path of each variant)."""
    from miletus import run as MR
    import pathways as PW
    vals = []
    for v in ('LOW', 'REF', 'HIGH', 'VHIGH'):
        B = MR._state(MR._key(dict(PW.SCENARIOS[v][1])))
        vals.append(np.asarray(B['rate_path'], float)[1:])
    a = np.concatenate(vals)
    return float(a.min()), float(a.max())


def outside_paper_range(cfg: RunConfig):
    """[{option, value, tested}] for every option set outside the range the paper tested (empty: none)."""
    out = []
    lo, hi = PAPER_COMPLETION_RATE
    if not lo <= cfg.completion_rate <= hi:
        out.append(dict(option='completion_rate', value=cfg.completion_rate, tested=f'{lo:g}-{hi:g}'))
    lo, hi = PAPER_COMPLETION_LAG
    if not lo <= cfg.completion_lag_months <= hi:
        out.append(dict(option='completion_lag_months', value=cfg.completion_lag_months,
                        tested=f'{lo}-{hi} months'))
    if isinstance(cfg.ramp, int) and not PAPER_RAMP_END[0] <= cfg.ramp <= PAPER_RAMP_END[1]:
        out.append(dict(option='ramp', value=cfg.ramp,
                        tested=f'full strength by {PAPER_RAMP_END[0]}-{PAPER_RAMP_END[1]} (by2030, by2035, by2045)'))
    e = cfg.absorption_end()
    if e is not None and not PAPER_ABSORPTION_END[0] <= e <= PAPER_ABSORPTION_END[1]:
        out.append(dict(option='overbuild_absorption', value=e,
                        tested=f'absorbed by {PAPER_ABSORPTION_END[0]}-{PAPER_ABSORPTION_END[1]} (by2030, by2035, '
                               'by2045) or never'))
    span = paper_multiplier_span()
    for t, m in cfg.factor_multipliers.items():
        lo, hi = span[t]
        for stage, k in (('A1-A3', m.a1_a3), ('A4-A5', m.a4_a5), ('B2,B4', m.b2_b4)):
            if not lo - 1e-12 <= k <= hi + 1e-12:
                out.append(dict(option=f'factor_multipliers.{t}.{stage}', value=k,
                                tested=f'{lo:.3f}-{hi:.3f} (lowest to highest case study, all stages together)'))
    if cfg.replacement == 'CONST':
        lo, hi = paper_replacement_span()
        x = cfg.constant_rate()
        if not lo <= x <= hi:
            out.append(dict(option='constant_rate_pct', value=float(cfg.constant_rate_pct),
                            tested=f'{100 * lo:.4f}-{100 * hi:.4f} % per year (the paper\'s Low to Very High paths)'))
    return out


def miletus_options(cfg: RunConfig):
    """[text] of the options on in this run that the paper does not have (empty: none)."""
    out = []
    if cfg.replacement == 'CONST':
        out.append('constant net replacement rate (D15)')
    if isinstance(cfg.ramp, int) and f'by{cfg.ramp}' not in NAMED_RAMPS:
        out.append(f'adoption end year {cfg.ramp} (the paper\'s rule for every window, D13)')
    for t, m in cfg.factor_multipliers.items():
        if not (m.a1_a3 == m.a4_a5 == m.b2_b4):
            out.append(f'stage-specific carbon-factor multipliers for {t} (the paper scales all stages together, D8)')
    if not cfg.decarbonisation and cfg.lever_levels():
        out.append('decarbonisation off combined with levers (the paper ran frozen technology without levers, S1-1)')
    if cfg.budget == 'user':
        out.append('a user-defined carbon budget' + (' (a total, spread evenly)' if cfg.user_budget_total_kt is not None
                                               else ' (by year, from a file)'))
    an = cfg.absorption_name()
    if an is not None and an not in ('by2030', 'by2045', 'never'):
        out.append(f'overbuild absorbed {an[:2]} {an[2:]} (the model\'s logistic rule with another end year, D23)')
    return out


def mc_band_run(cfg: RunConfig, run_label: str):
    """The name of the precomputed Monte Carlo band of this run, or None: the run must be one of MC_BAND_RUNS with
    every other option at its default (the band was computed on the paper's Reference inputs)."""
    d = RunConfig()
    other_default = (cfg.replacement == d.replacement and cfg.completion_rate == d.completion_rate
                     and cfg.completion_lag_months == d.completion_lag_months and cfg.ramp_name() is None
                     and cfg.multipliers_are_default() and cfg.decarbonisation and cfg.absorption_is_default())
    return run_label if other_default and run_label in MC_BAND_RUNS else None


def flags(cfg: RunConfig, run_label: str, ar_budget: dict, ar_reasons):
    outside = outside_paper_range(cfg)
    extra = miletus_options(cfg)
    band = mc_band_run(cfg, run_label)
    return dict(
        ar_budget_changed=bool(ar_reasons),
        ar_budget=dict(ar_budget, reasons=list(ar_reasons)),
        outside_paper_range=outside,
        mc_band_available=band is not None,
        mc_band_run=band,
        miletus_option_used=bool(extra),
        miletus_options=extra,
    )


@functools.lru_cache(maxsize=1)
def published_runs():
    """{(run, scenario)} of the published reference analysis: the named runs of pathways.compute, enumerated with the
    core's own names (tests/test_setting_flag.py checks them against the paper's pathways/runs.csv). The four
    sensitivity rows that need parameters Miletus does not expose (TL-reoccupation-fast, TL-L1-by-age, the TL L10
    variants) are not reachable and not listed."""
    import levers as LV
    import pathways as PW
    ref = PW.REFERENCE
    out = {(ref, ref)}
    for s in ('moderate', 'ambitious', 'tl'):
        out |= {(PW.run_name(L, s), ref) for L in LV.LEVERS}
    for s in LV.SETTINGS:
        out |= {(PW.run_name(P, s), ref) for P in tuple(LV.STRATEGIES) + (LV.PATHWAY,)}
    out |= {('TL', ref), (LV.TL_INSTANT_LABEL, ref)}
    for rs in LV.ADOPTION_SENSITIVITIES:
        out |= {(PW.run_name(LV.PATHWAY, s, rs['name']), ref) for s in LV.SETTINGS}
    for scen in PW.SCENARIOS:                        # the scenarios pathways.compute runs by default
        if scen != ref:
            out |= {(scen, scen), ('TL', scen)} | {(PW.run_name(LV.PATHWAY, s), scen) for s in LV.SETTINGS}
    return out


def setting(cfg: RunConfig, run_label: str):
    """('validated', []) if the run is one of the published runs with every other option at its default (its numbers
    are the published ones; tests/test_defaults_equal_paper.py, tests/test_app_content.py), else ('exploratory',
    [reasons]): a custom lever level (between the named levels, or a Reference-to-TL share, D21), an option outside
    the tested range, a Miletus option, or a combination of settings the published analysis does not contain."""
    d = RunConfig()
    why = []
    custom = sorted(L for L, x in cfg.lever_levels().items() if not isinstance(x, str))
    if custom:
        why.append('custom lever setting between the named levels (' + ', '.join(custom) + ')')
    why += [f'{o["option"]} outside the tested range ({o["tested"]})' for o in outside_paper_range(cfg)]
    why += [f'Miletus option: {x}' for x in miletus_options(cfg)]
    other_default = (cfg.completion_rate == d.completion_rate and cfg.completion_lag_months == d.completion_lag_months
                     and cfg.multipliers_are_default() and cfg.decarbonisation and cfg.replacement != 'CONST')
    if cfg.absorption_is_default():
        published = (run_label, cfg.replacement) in published_runs()
    else:   # D23: the paper evaluated the other absorption timings on the Reference only (sensitivity rows)
        published = (cfg.absorption_name() in PUBLISHED_ABSORPTION and cfg.replacement == 'REF'
                     and not cfg.lever_levels())
    if not why and not (published and other_default):
        why.append('a combination of settings not in the published analysis')
    return ('validated', []) if not why else ('exploratory', why)

