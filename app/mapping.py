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
    'run': 'starts a run', 'run2': 'starts a run', 'shapley_go': 'computes the Shapley split of the last run',
    'p_ref': 'preset: sets the lever controls', 'p_mod': 'preset: sets the lever controls',
    'p_amb': 'preset: sets the lever controls', 'p_tl': 'preset: sets the lever controls',
    'p_strategy': 'preset choice', 'p_strategy_go': 'preset: sets the lever controls',
    'p_single': 'preset choice', 'p_single_go': 'preset: sets the lever controls',
    **{f'nat_{L}': 'native-unit entry: converted to the lever\'s lambda (sets levers)' for L in LN.ONE_NUMBER},
    **{f'natuse_{L}': 'applies the native-unit entry' for L in LN.ONE_NUMBER},
}
# controls the server adds to the page only when they apply (the Shapley button: runs without a precomputed split)
SERVER_RENDERED = ('shapley_go',)


def config_from_inputs(inp: dict, lam_override: dict | None = None) -> dict:
    """RunConfig keyword arguments from the input values. inp: {input id: value}; lam_override: {lever: lambda}
    set from a native-unit entry (exact), used while that lever is on Custom."""
    lam_override = lam_override or {}
    levers = {}
    for L in LEVERS:
        level = inp[f'lv_{L}']
        if level == 'custom':
            lam = lam_override.get(L, inp[f'lam_{L}'])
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
    out.update(replacement=d.replacement, const_rate='0.1', completion_rate=d.completion_rate,
               completion_lag_months=d.completion_lag_months, ramp_choice=d.ramp, ramp_year=2040,
               decarbonisation=d.decarbonisation, budget=d.budget)
    out.update({mult_id(t, s): 1.0 for t in TYPOLOGIES for s in STAGES})
    return out
