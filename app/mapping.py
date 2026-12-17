"""App inputs -> RunConfig fields. The only place the app turns what the user set into a run; no model logic.

INPUTS lists every input id of the Model and levers page with the RunConfig field it sets
(tests/test_app.py checks that nothing is left unmapped and that every RunConfig field is reachable).
"""
from __future__ import annotations

import math

from miletus import levers_native as LN
from miletus.config import BLEND_LEVERS, LEVERS, STAGES, TYPOLOGIES, RunConfig, TowardTL

LEVEL_CHOICES = {'reference': 'Reference', 'moderate': 'Moderate', 'ambitious': 'Ambitious', 'tl': 'TL',
                 'custom': 'Custom'}
REPLACEMENT_CHOICES = {'LOW': 'Low', 'REF': 'Reference', 'HIGH': 'High',
                       'VHIGH': 'Very high (sensitivity, not adopted)',
                       'CONST': 'Constant rate (Miletus option)'}
RAMP_CHOICES = {'by2030': 'By 2030', 'by2035': 'By 2035 (default)', 'by2045': 'By 2045',
                'year': 'Another year'}
ABSORPTION_CHOICES = {'by2035': 'By 2035 (model rule, default)', 'by2030': 'By 2030 (published sensitivity)',
                      'by2045': 'By 2045 (published sensitivity)',
                      'never': 'Never: the surplus stays vacant, new building is not reduced (published sensitivity)',
                      'year': 'Another year (Miletus option)'}
BUDGET_CHOICES = {'AR': 'Acquired rights (AR)', 'AtP': 'Ability to pay (AtP)',
                  'user': 'User-defined budget (Miletus option, exploratory)'}
WINDOW_CHOICES = {'2030': '2026–2030', '2035': '2026–2035', '2040': '2026–2040', '2050': '2026–2050 (default)'}
USER_MODE_CHOICES = {'total': 'One total for 2026–2050', 'file': 'By year, from a CSV or Excel file'}


def stage_id(stage):
    return stage.replace('-', '').replace(',', '')        # A1-A3 -> A1A3, B2,B4 -> B2B4 (valid input ids)


def mult_id(typology, stage):
    return f'mult_{typology}_{stage_id(stage)}'


# input id -> the RunConfig field it sets
INPUTS = {
    **{f'lv_{L}': 'levers' for L in LEVERS},
    **{f'lam_{L}': 'levers' for L in LEVERS if L not in BLEND_LEVERS},   # Custom: lambda, Reference -> Ambitious
    **{f'cs_{L}': 'levers' for L in BLEND_LEVERS},                      # Custom: % of the way Reference -> TL (D21)
    **{f'nat_{L}': 'levers' for L in LN.ONE_NUMBER},
    'replacement': 'replacement',
    'const_rate': 'constant_rate_pct',
    'completion_rate': 'completion_rate',
    'completion_lag_months': 'completion_lag_months',
    'ramp_choice': 'ramp',
    'ramp_year': 'ramp',
    'decarbonisation': 'decarbonisation',
    'absorb_choice': 'overbuild_absorption',
    'absorb_year': 'overbuild_absorption',
    **{mult_id(t, s): 'factor_multipliers' for t in TYPOLOGIES for s in STAGES},
    'budget': 'budget',
    'user_mode': 'budget',
    'user_total': 'user_budget_total_kt',
    'user_file': 'user_budget_kt',
    'window_end': 'window_end',                    # read by the server (budget_file.parse), passed as user_budget
}
# RunConfig fields the app sets through the levers (a preset button sets the lever controls; the run then carries
# the levers explicitly, and run_label recognises the paper's presets from their levels)
VIA_LEVERS = ('preset', 'preset_level')
# the page's other inputs: buttons and helpers that set no RunConfig field themselves
CONTROLS = {
    'run': 'starts a run', 'shapley_go': 'computes the Shapley split of the last run',
    'p_ref': 'published scenario: resets every setting and runs', 'p_mod': 'published scenario: resets every setting and runs',
    'p_amb': 'published scenario: resets every setting and runs', 'p_tl': 'published scenario: resets every setting and runs',
    'all_reference': 'sets every lever control', 'all_moderate': 'sets every lever control',
    'all_ambitious': 'sets every lever control', 'all_tl': 'sets every lever control',
    'annual_budget': 'display: budget line on the annual chart', 'bands_what': 'display: demand-band chart measure',
    'share_btn': 'shows the share link', 'save_btn': 'saves the run for comparison',
    'save_name': 'name of a saved run', 'save_ok': 'saves the run for comparison',
    'compare_clear': 'removes the saved runs', 'cmp_pick': 'saved run to rename or remove',
    'cmp_name': 'new name of a saved run', 'cmp_rename': 'renames a saved run', 'cmp_remove': 'removes a saved run', 'goto_results': 'opens the Results page', 'mc_go': 'starts the full Monte Carlo for the run', 'mc_cancel': 'stops the running full Monte Carlo',
}
# controls the server adds to the page only when they apply (the Shapley button: runs without a precomputed split;
# the save dialog; the remove button once runs are saved; the uncertainty button for runs without a band)
SERVER_RENDERED = ('shapley_go', 'save_name', 'save_ok', 'mc_go', 'mc_cancel', 'goto_results')


NATIVE_TOL = 0.005        # display units (percentage points): an entry within it of an end is that end exactly


def native_entry(L, value):
    """The level of a native-unit entry of a one-number lever (None: no entry): for L2 its λ (Reference ->
    Ambitious), for L3, L6, L7 its Reference-to-TL share s (D21). Out of range: ValueError, with the allowed range;
    the entry is never replaced by another value."""
    if value is None or (isinstance(value, str) and not value.strip()):
        return None
    scale = LN.ONE_NUMBER[L]['display_scale']
    try:
        v = float(value)
    except (TypeError, ValueError):
        raise ValueError(f'{L}: "{value}" is not a number.')
    if not math.isfinite(v):
        raise ValueError(f'{L}: enter a finite number.')
    if L in BLEND_LEVERS:
        return LN.s_from_native(L, v / scale, tol=NATIVE_TOL / scale)
    return LN.lam_from_native(L, v / scale, tol=NATIVE_TOL / scale)


def custom_level(L, value):
    """The RunConfig level of a Custom value: for a blend lever s (0-1) -> {'tl_share': s}; for L2 λ. None: the
    Reference (s or λ 0)."""
    if isinstance(value, TowardTL):
        value = value.tl_share if L in BLEND_LEVERS else value
    if isinstance(value, dict):
        value = value['tl_share']
    value = float(value)
    if value == 0.0:
        return None
    return {'tl_share': value} if L in BLEND_LEVERS else value


def _number(value, what, integer=False):
    """A number typed in a numeric field. Empty, not a number, not finite, or (integer=True) not a whole number:
    ValueError naming the field; never replaced by another value (the range itself is checked by RunConfig)."""
    if value is None or (isinstance(value, str) and not value.strip()):
        raise ValueError(f'{what}: enter a number.')
    try:
        v = float(value)
    except (TypeError, ValueError):
        raise ValueError(f'{what}: "{value}" is not a number.')
    if not math.isfinite(v):
        raise ValueError(f'{what}: enter a finite number.')
    if integer:
        if abs(v) >= 1e6:
            raise ValueError(f'{what}: {v:g} is far outside the allowed range.')
        if v != int(v):
            raise ValueError(f'{what}: enter a whole number (got {v:g}).')
        return int(v)
    return v


FIELD_LABEL = {
    'levers': 'Levers', 'replacement': 'Replacement', 'constant_rate_pct': 'Constant replacement rate (% per year)',
    'completion_rate': 'Completion rate', 'completion_lag_months': 'Months from consent to completion',
    'ramp': 'Year the levers reach full strength', 'overbuild_absorption': 'Year the overbuild is taken up',
    'decarbonisation': 'Decarbonisation', 'factor_multipliers': 'Carbon-factor multipliers', 'budget': 'Budget',
    'user_budget_total_kt': 'User-defined budget', 'user_budget_kt': 'User-defined budget file', 'window_end': 'Reporting window'}


def validation_message(e) -> str:
    """A short plain message from a RunConfig ValidationError: the field's page name and what is wrong."""
    known = set(LEVERS) | set(TYPOLOGIES) | set(STAGES) | {'tl_share'}
    by = {}                       # one message per field (for a choice of types, the last: the most specific)
    for x in e.errors():
        loc = [str(p) for p in x.get('loc', ())]
        field = FIELD_LABEL.get(loc[0], loc[0]) if loc else 'Settings'
        detail = ' '.join(p for p in loc[1:] if p in known or p.isdigit())
        msg = x.get('msg', 'not allowed').replace('Value error, ', '')
        by[f'{field}{" " + detail if detail else ""}'] = msg[0].lower() + msg[1:] if msg else msg
    by = {k: v for k, v in by.items() if not any(o != k and o.startswith(k + ' ') for o in by)}
    out = [f'{k}: {v}' for k, v in by.items()]
    return '; '.join(out[:3]) + ('; …' if len(out) > 3 else '') + '.'


def config_from_inputs(inp: dict, lam_override: dict | None = None, user_budget: dict | None = None) -> dict:
    """RunConfig keyword arguments from the input values. inp: {input id: value}; lam_override: {lever: level}
    exact Custom values set from a link (a λ, or {'tl_share': s}), used while that lever is on Custom and its slider
    has not been moved. A native-unit entry, where given, sets a Custom lever; out of range it raises ValueError (the
    run is refused, never run with another value). The Custom slider is λ for L2 and the % of the way from the
    Reference to the Theoretical Limit for every other lever (D21). user_budget: {year: kt} read from the uploaded
    file (budget_file.parse) or kept from a link; with budget 'user' and 'By year' it is required (ValueError)."""
    lam_override = lam_override or {}
    levers = {}
    for L in LEVERS:
        level = inp[f'lv_{L}']
        if level == 'custom':
            nat = native_entry(L, inp.get(f'nat_{L}')) if L in LN.ONE_NUMBER else None
            if nat is not None:
                v = custom_level(L, nat)
            elif L in lam_override:
                o = lam_override[L]
                v = o if not isinstance(o, (int, float)) or L not in BLEND_LEVERS else float(o)
                v = None if v == 0.0 else v
            elif L in BLEND_LEVERS:
                v = custom_level(L, float(inp[f'cs_{L}']) / 100.0)
            else:
                v = custom_level(L, inp[f'lam_{L}'])
            if v is not None:
                levers[L] = v
        elif level != 'reference':
            levers[L] = level
    cfg = dict(levers=levers, replacement=inp['replacement'],
               completion_rate=_number(inp['completion_rate'], 'Completion rate'),
               completion_lag_months=_number(inp['completion_lag_months'], 'Months from consent to completion',
                                             integer=True),
               window_end=int(inp['window_end']),
               decarbonisation=bool(inp['decarbonisation']), budget=inp['budget'])
    if inp['budget'] == 'user':
        if inp['user_mode'] == 'total':
            if inp.get('user_total') in (None, ''):
                raise ValueError('Enter the user-defined budget: the total for 2026–2050 in kt CO2e.')
            cfg['user_budget_total_kt'] = _number(inp['user_total'], 'User-defined budget')
        else:
            if not user_budget:
                raise ValueError('Upload the budget file (columns year and budget_kt, every year 2026–2050; '
                                 'download the template).')
            cfg['user_budget_kt'] = dict(user_budget)
    if inp['replacement'] == 'CONST':
        cfg['constant_rate_pct'] = str(inp['const_rate']).strip()     # as text: kept as the decimal entered (D15)
    cfg['ramp'] = (_number(inp['ramp_year'], 'Year the levers reach full strength', integer=True)
                   if inp['ramp_choice'] == 'year' else inp['ramp_choice'])
    cfg['overbuild_absorption'] = (_number(inp['absorb_year'], 'Year the overbuild is taken up', integer=True)
                                   if inp['absorb_choice'] == 'year' else inp['absorb_choice'])
    mult = {}
    for t in TYPOLOGIES:
        m = {s: _number(inp[mult_id(t, s)], f'Carbon-factor multiplier {t} {s}') for s in STAGES}
        if any(v != 1.0 for v in m.values()):
            mult[t] = m
    if mult:
        cfg['factor_multipliers'] = mult
    return cfg


def defaults() -> dict:
    """The input values that give the paper's Reference."""
    d = RunConfig()
    out = {f'lv_{L}': 'reference' for L in LEVERS}
    out.update({f'lam_{L}': 0.5 for L in LEVERS if L not in BLEND_LEVERS})
    out.update({f'cs_{L}': 50 for L in BLEND_LEVERS})
    out.update({f'nat_{L}': None for L in LN.ONE_NUMBER})
    out.update(replacement=d.replacement, const_rate='0.1', completion_rate=d.completion_rate,
               completion_lag_months=d.completion_lag_months, ramp_choice=d.ramp, ramp_year=2040,
               decarbonisation=d.decarbonisation, budget=d.budget, user_mode='total', user_total=None,
               user_file=None, window_end=str(d.window_end), absorb_choice=d.overbuild_absorption,
               absorb_year=2040)
    out.update({mult_id(t, s): 1.0 for t in TYPOLOGIES for s in STAGES})
    return out


def inputs_from_config(cfg: RunConfig):
    """The input values that give cfg, and the exact values of Custom levers ({lever: λ or {'tl_share': s}}): the
    inverse of config_from_inputs (presets and shared links set the page from a RunConfig). The slider shows the value
    rounded; the exact value is kept in the returned override. A λ on a lever whose slider is Reference -> TL (from a
    link made before D21) is kept exactly as λ."""
    out = defaults()
    lam = {}
    for L, v in cfg.lever_levels().items():
        if isinstance(v, str):
            out[f'lv_{L}'] = v
            continue
        out[f'lv_{L}'] = 'custom'
        x = cfg.levers.get(L)
        if isinstance(x, TowardTL):                   # D21: the slider shows s in %, the exact s is kept
            out[f'cs_{L}'] = round(100.0 * x.tl_share, 1)
            lam[L] = {'tl_share': x.tl_share}
        elif L in BLEND_LEVERS:                       # a λ (Reference -> Ambitious) from a link: kept exactly
            lam[L] = float(v)
        else:
            out[f'lam_{L}'] = round(float(v), 2)
            lam[L] = float(v)
    out.update(replacement=cfg.replacement, completion_rate=cfg.completion_rate,
               completion_lag_months=cfg.completion_lag_months, decarbonisation=cfg.decarbonisation,
               budget=cfg.budget, window_end=str(cfg.window_end))
    if cfg.user_budget_total_kt is not None:
        out.update(user_mode='total', user_total=cfg.user_budget_total_kt)
    elif cfg.user_budget_kt is not None:
        out['user_mode'] = 'file'                     # the values themselves travel in the config (server state)
    if cfg.constant_rate_pct is not None:
        out['const_rate'] = str(cfg.constant_rate_pct)
    if isinstance(cfg.ramp, int) or cfg.ramp not in RAMP_CHOICES:
        out['ramp_choice'] = 'year'
        out['ramp_year'] = int(cfg.ramp if isinstance(cfg.ramp, int) else str(cfg.ramp)[2:])
    else:
        out['ramp_choice'] = cfg.ramp
    a = cfg.overbuild_absorption
    if isinstance(a, int) and f'by{a}' in ABSORPTION_CHOICES:
        out['absorb_choice'] = f'by{a}'
    elif isinstance(a, int):
        out['absorb_choice'], out['absorb_year'] = 'year', a
    else:
        out['absorb_choice'] = a
    for t, m in (cfg.factor_multipliers or {}).items():
        d = m.model_dump(by_alias=True) if hasattr(m, 'model_dump') else dict(m)
        for s in STAGES:
            out[mult_id(t, s)] = float(d[s])
    return out, lam
