"""App inputs -> RunConfig fields. The only place the app turns what the user set into a run; no model logic.

INPUTS lists every input id of the Model and levers page with the RunConfig field it sets
(tests/test_app.py checks that nothing is left unmapped and that every RunConfig field is reachable).
"""
from __future__ import annotations

from miletus import levers_native as LN
from miletus.config import LEVERS, STAGES, TYPOLOGIES, RunConfig

LEVEL_CHOICES = {'reference': 'Reference', 'moderate': 'Moderate', 'ambitious': 'Ambitious', 'tl': 'TL',
                 'custom': 'Custom'}
REPLACEMENT_CHOICES = {'LOW': 'Low', 'REF': 'Reference', 'HIGH': 'High',
                       'VHIGH': 'Very high (sensitivity, not adopted)',
                       'CONST': 'Constant rate (Miletus option, not in the paper)'}
RAMP_CHOICES = {'by2030': 'By 2030', 'by2035': 'By 2035 (paper default)', 'by2045': 'By 2045',
                'year': 'Another year'}
BUDGET_CHOICES = {'AR': 'Acquired rights (AR)', 'AtP': 'Ability to pay (AtP)'}


def stage_id(stage):
    return stage.replace('-', '').replace(',', '')        # A1-A3 -> A1A3, B2,B4 -> B2B4 (valid input ids)


def mult_id(typology, stage):
    return f'mult_{typology}_{stage_id(stage)}'


# input id -> the RunConfig field it sets
INPUTS = {
    **{f'lv_{L}': 'levers' for L in LEVERS},
    **{f'lam_{L}': 'levers' for L in LEVERS},
    **{f'nat_{L}': 'levers' for L in LN.ONE_NUMBER},
    'replacement': 'replacement',
    'const_rate': 'constant_rate_pct',
    'completion_rate': 'completion_rate',
    'completion_lag_months': 'completion_lag_months',
    'ramp_choice': 'ramp',
    'ramp_year': 'ramp',
    'decarbonisation': 'decarbonisation',
    **{mult_id(t, s): 'factor_multipliers' for t in TYPOLOGIES for s in STAGES},
    'budget': 'budget',
}
# RunConfig fields the app sets through the levers (a preset button sets the lever controls; the run then carries
# the levers explicitly, and run_label recognises the paper's presets from their levels)
VIA_LEVERS = ('preset', 'preset_level')
# the page's other inputs: buttons and helpers that set no RunConfig field themselves
CONTROLS = {
    'run': 'starts a run', 'shapley_go': 'computes the Shapley split of the last run',
    'p_ref': 'preset: sets the lever controls and runs', 'p_mod': 'preset: sets the lever controls and runs',
    'p_amb': 'preset: sets the lever controls and runs', 'p_tl': 'preset: sets the lever controls and runs',
    'p_strategy': 'preset choice', 'p_strategy_go': 'preset: sets the lever controls and runs',
    'p_single': 'preset choice', 'p_single_go': 'preset: sets the lever controls and runs',
    'try_l2': 'Try this: sets the controls and runs', 'try_s3': 'Try this: sets the controls and runs',
    'try_amb': 'Try this: sets the controls and runs', 'try_tl': 'Try this: sets the controls and runs',
    'annual_budget': 'display: budget line on the annual chart', 'bands_what': 'display: demand-band chart measure',
    'share_btn': 'shows the share link', 'save_btn': 'saves the run for comparison',
    'save_name': 'name of a saved run', 'save_ok': 'saves the run for comparison',
    'compare_clear': 'removes the saved runs', 'mc_go': 'starts the full Monte Carlo for the run',
}
# controls the server adds to the page only when they apply (the Shapley button: runs without a precomputed split;
# the save dialog; the remove button once runs are saved; the uncertainty button for runs without a band)
SERVER_RENDERED = ('shapley_go', 'save_name', 'save_ok', 'compare_clear', 'mc_go')


NATIVE_TOL = 0.005        # display units (percentage points): an entry within it of an end is that end exactly


def native_entry(L, value):
    """The λ of a native-unit entry of a one-number lever (None: no entry). Out of range: ValueError, with the
    allowed range; the entry is never replaced by another value."""
    if value is None or (isinstance(value, str) and not value.strip()):
        return None
    scale = LN.ONE_NUMBER[L]['display_scale']
    try:
        v = float(value)
    except (TypeError, ValueError):
        raise ValueError(f'{L}: "{value}" is not a number.')
    return LN.lam_from_native(L, v / scale, tol=NATIVE_TOL / scale)


def config_from_inputs(inp: dict, lam_override: dict | None = None) -> dict:
    """RunConfig keyword arguments from the input values. inp: {input id: value}; lam_override: {lever: lambda}
    exact values set from a link, used while that lever is on Custom. A native-unit entry, where given, sets a Custom
    lever; out of range it raises ValueError (the run is refused, never run with another value)."""
    lam_override = lam_override or {}
    levers = {}
    for L in LEVERS:
        level = inp[f'lv_{L}']
        if level == 'custom':
            nat = native_entry(L, inp.get(f'nat_{L}')) if L in LN.ONE_NUMBER else None
            lam = nat if nat is not None else lam_override.get(L, inp[f'lam_{L}'])
            if lam != 0:
                levers[L] = float(lam)
        elif level != 'reference':
            levers[L] = level
    cfg = dict(levers=levers, replacement=inp['replacement'], completion_rate=float(inp['completion_rate']),
               completion_lag_months=int(inp['completion_lag_months']),
               decarbonisation=bool(inp['decarbonisation']), budget=inp['budget'])
    if inp['replacement'] == 'CONST':
        cfg['constant_rate_pct'] = str(inp['const_rate']).strip()     # as text: kept as the decimal entered (D15)
    cfg['ramp'] = int(inp['ramp_year']) if inp['ramp_choice'] == 'year' else inp['ramp_choice']
    mult = {}
    for t in TYPOLOGIES:
        m = {s: float(inp[mult_id(t, s)]) for s in STAGES}
        if any(v != 1.0 for v in m.values()):
            mult[t] = m
    if mult:
        cfg['factor_multipliers'] = mult
    return cfg


def defaults() -> dict:
    """The input values that give the paper's Reference."""
    d = RunConfig()
    out = {f'lv_{L}': 'reference' for L in LEVERS}
    out.update({f'lam_{L}': 0.5 for L in LEVERS})
    out.update({f'nat_{L}': None for L in LN.ONE_NUMBER})
    out.update(replacement=d.replacement, const_rate='0.1', completion_rate=d.completion_rate,
               completion_lag_months=d.completion_lag_months, ramp_choice=d.ramp, ramp_year=2040,
               decarbonisation=d.decarbonisation, budget=d.budget)
    out.update({mult_id(t, s): 1.0 for t in TYPOLOGIES for s in STAGES})
    return out


def inputs_from_config(cfg: RunConfig):
    """The input values that give cfg, and the exact λ of Custom levers ({lever: λ}): the inverse of
    config_from_inputs (presets, 'Try this' runs and shared links set the page from a RunConfig). The slider shows λ
    rounded to 0.01; the exact value is kept in the returned override, as for a native-unit entry."""
    out = defaults()
    lam = {}
    for L, v in cfg.lever_levels().items():
        if isinstance(v, str):
            out[f'lv_{L}'] = v
        else:
            out[f'lv_{L}'] = 'custom'
            out[f'lam_{L}'] = round(float(v), 2)
            lam[L] = float(v)
    out.update(replacement=cfg.replacement, completion_rate=cfg.completion_rate,
               completion_lag_months=cfg.completion_lag_months, decarbonisation=cfg.decarbonisation,
               budget=cfg.budget)
    if cfg.constant_rate_pct is not None:
        out['const_rate'] = str(cfg.constant_rate_pct)
    if isinstance(cfg.ramp, int) or cfg.ramp not in RAMP_CHOICES:
        out['ramp_choice'] = 'year'
        out['ramp_year'] = int(cfg.ramp if isinstance(cfg.ramp, int) else str(cfg.ramp)[2:])
    else:
        out['ramp_choice'] = cfg.ramp
    for t, m in (cfg.factor_multipliers or {}).items():
        d = m.model_dump(by_alias=True) if hasattr(m, 'model_dump') else dict(m)
        for s in STAGES:
            out[mult_id(t, s)] = float(d[s])
    return out, lam
