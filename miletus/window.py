"""What the results page reports for a run: the carbon, the budgets and the LoE over the reporting window 2026 to
`end` (Step 4c), for the AR, AtP and your own budget.

The model always runs to 2050. For the 2050 window every number is the run's published metric itself
(pathways.metrics: carbon_kt, B_AR_kt, LoE_AR, ...), unchanged. For a shorter window the carbon, floor area,
dwellings and the AR and AtP budgets are the sums of the run's annual values over 2026-end (pathways.annual_rows) and
LoE = carbon / budget, as the paper's cumulative LoE (aesa.cumulative_loe: sum I / sum B).

Your own budget: a total T for 2026-2050 is spread evenly over the 25 years (T / 25 a year; the window takes
T x years / 25, and the 2050 window T itself); a budget by year is summed over the window.
"""
from __future__ import annotations

import pandas as pd

from miletus.config import USER_BUDGET_YEARS, RunConfig

YEARS = list(range(USER_BUDGET_YEARS[0], USER_BUDGET_YEARS[1] + 1))
N_YEARS = len(YEARS)
BUDGETS = ('AR', 'AtP', 'user')
SUMMED = ('carbon_kt', 'floor_area_Mm2', 'dwellings_built')


def user_budget_annual(cfg: RunConfig):
    """Your budget by year (kt) as a Series over 2026-2050, or None. A total is spread evenly (T / 25 a year)."""
    if cfg.user_budget_kt is not None:
        return pd.Series(cfg.user_budget_kt, dtype=float).reindex(YEARS)
    if cfg.user_budget_total_kt is not None:
        return pd.Series(cfg.user_budget_total_kt / N_YEARS, index=YEARS, dtype=float)
    return None


def user_budget_window(cfg: RunConfig, end: int):
    """Your budget over 2026-end (kt), or None."""
    if cfg.user_budget_total_kt is not None:
        if end == YEARS[-1]:
            return float(cfg.user_budget_total_kt)
        return float(cfg.user_budget_total_kt) * (end - YEARS[0] + 1) / N_YEARS
    if cfg.user_budget_kt is not None:
        return float(sum(cfg.user_budget_kt[y] for y in YEARS if y <= end))
    return None


def _loe(c, b):
    """carbon / budget; None when there is no budget or it is zero in the window (no finite level of exceedance: the
    verdict says the budget is zero, the cards show a dash, the run record holds null)."""
    return None if not b else c / b


def view(r, end: int | None = None) -> dict:
    """{end, years, carbon_kt, floor_area_Mm2, dwellings_built, B_kt: {AR, AtP, user}, LoE: {...},
    remaining_reduction: {...}, committed (2050 only, else None), budget, loe}: the run over 2026-end (default: the
    run's own window, else 2050)."""
    cfg = r.config
    end = end or getattr(cfg, 'window_end', YEARS[-1])
    m = r.metrics
    if end == YEARS[-1]:
        vals = {k: m[k] for k in SUMMED}
        B = {'AR': m['B_AR_kt'], 'AtP': m['B_AtP_kt']}
        loe = {'AR': m['LoE_AR'], 'AtP': m['LoE_AtP']}
        rr = {'AR': m['remaining_reduction_AR'], 'AtP': m['remaining_reduction_AtP']}
        committed = (m['committed_lower_kt'], m['committed_upper_kt'])
    else:
        a = r.annual[(r.annual['year'] >= YEARS[0]) & (r.annual['year'] <= end)]
        vals = {k: float(a[k].sum()) for k in SUMMED}
        B = {'AR': float(a['B_AR_kt'].sum()), 'AtP': float(a['B_AtP_kt'].sum())}
        loe = {k: vals['carbon_kt'] / B[k] for k in ('AR', 'AtP')}
        rr = {k: 1.0 - 1.0 / loe[k] for k in ('AR', 'AtP')}
        committed = None
    B['user'] = user_budget_window(cfg, end)
    loe['user'] = _loe(vals['carbon_kt'], B['user'])
    rr['user'] = None if not loe['user'] else 1.0 - 1.0 / loe['user']
    return dict(end=end, years=f'2026–{end}', **vals, B_kt=B, LoE=loe, remaining_reduction=rr, committed=committed,
                budget=cfg.budget, loe=loe[cfg.budget], budget_kt=B[cfg.budget])


def used_up_year(r, which: str, end: int | None = None):
    """The year NZ new housing's share of the carbon budget for the window 2026-end is used up under the share
    principle `which` ('AR', 'AtP' or 'user'): the first year in which the carbon emitted since 2026 reaches the
    window's whole share (the sum of its yearly budgets; your total budget: its share of the window, as view()).
    None: not used up within the window (or no such budget). A Miletus reading of the run's annual series (D29); for
    a shorter window it uses that window's years and budget only (D41). end: default 2050."""
    end = end or YEARS[-1]
    a = in_window(r.annual, end).sort_values('year')
    if which == 'user':
        total = user_budget_window(r.config, end)
    else:
        total = float(a[f'B_{which}_kt'].sum())
    if total is None:
        return None
    cum = a['carbon_kt'].cumsum().to_numpy()
    hit = (cum >= total).nonzero()[0]
    return int(a['year'].iloc[hit[0]]) if len(hit) else None


# ---------------------------------------------------------------- every result over the window (Step 8, D41) ----
def in_window(df, end: int):
    """The rows of an annual table (column 'year') inside the window 2026-end."""
    return df[(df['year'] >= YEARS[0]) & (df['year'] <= end)]


# Results that are sums of the run's annual values: the same column in metrics and in the annual table.
_SUMMED_FIELDS = ('floor_area_Mm2', 'carbon_kt', 'upfront_kt', 'a1a3_kt', 'a4a5_kt', 'soil_carbon_loss_kt',
                  'maintenance_kt', 'dwellings_built', 'dwellings_built_all_categories', 'vacancy_change_dwellings')
# Results at the last year of the window: metrics field -> annual column (the 2050 window: the 2050 value).
_END_FIELDS = {'stock_vacancy_2050': 'stock_vacancy', 'mean_household_size_2050': 'household_size'}
TEXT_FIELDS = ('run', 'scenario', 'setting', 'levers', 'adoption')
# Results the annual table cannot give for a shorter window: they are reported for 2026-2050 only.
WHOLE_PERIOD_ONLY = ('committed emissions after 2050', 'brownfield and replacement shares', 'households not formed',
                     'model diagnostics')


def window_key(name: str, end: int) -> str:
    """The results field name for the window 2026-end: a field named after 2050 is named after the window's last
    year (floor_area_2027_2035_Mm2, stock_vacancy_2035); for 2050 the names are unchanged."""
    return name.replace('2050', str(end))


def results(r, end: int | None = None) -> dict:
    """Every result of the run over the window 2026-end, as {field: value}. For 2050 this is the run's published
    metrics (every field, unchanged). For a shorter window only what the run's annual table gives exactly over
    2026-end (the paper's own definitions, pathways.metrics, applied to the window's years): the sums of the annual
    values; floor area 2027-end; carbon without soil (carbon - soil); mean dwelling size (floor area / dwellings),
    carbon per m2 and per dwelling; the budgets, LoE and further cut (view()); the stock vacancy and household size
    in the window's last year. tests/test_window.py checks that these formulas give the published metrics for 2050.
    The rest (WHOLE_PERIOD_ONLY) is left out."""
    end = end or getattr(r.config, 'window_end', YEARS[-1])
    if end == YEARS[-1]:
        return dict(r.metrics)
    return from_annual(r, end)


def from_annual(r, end: int) -> dict:
    """results() of a shorter window, from the run's annual table only (any end, 2050 included: the check)."""
    m = r.metrics
    a = in_window(r.annual, end)
    last = a[a['year'] == end].iloc[0]
    s = {k: float(a[k].sum()) for k in _SUMMED_FIELDS}
    B = {k: float(a[f'B_{k}_kt'].sum()) for k in ('AR', 'AtP')}
    loe = {k: s['carbon_kt'] / B[k] for k in B}
    out = {k: m[k] for k in TEXT_FIELDS}
    out.update({
        'floor_area_Mm2': s['floor_area_Mm2'],
        window_key('floor_area_2027_2050_Mm2', end): float(a.loc[a['year'] >= YEARS[0] + 1, 'floor_area_Mm2'].sum()),
        'carbon_kt': s['carbon_kt'], 'upfront_kt': s['upfront_kt'], 'maintenance_kt': s['maintenance_kt'],
        'soil_carbon_loss_kt': s['soil_carbon_loss_kt'], 'a1a3_kt': s['a1a3_kt'], 'a4a5_kt': s['a4a5_kt'],
        'carbon_excl_soil_kt': s['carbon_kt'] - s['soil_carbon_loss_kt'],
        'B_AR_kt': B['AR'], 'B_AtP_kt': B['AtP'], 'LoE_AR': loe['AR'], 'LoE_AtP': loe['AtP'],
        'remaining_reduction_AR': 1.0 - 1.0 / loe['AR'], 'remaining_reduction_AtP': 1.0 - 1.0 / loe['AtP'],
        'dwellings_built': s['dwellings_built'], 'dwellings_built_all_categories': s['dwellings_built_all_categories'],
        'mean_dwelling_size_m2': s['floor_area_Mm2'] * 1e6 / s['dwellings_built'],
        'carbon_per_m2_kg': s['carbon_kt'] / s['floor_area_Mm2'],
        'carbon_per_dwelling_t': s['carbon_kt'] * 1e3 / s['dwellings_built'],
        window_key('stock_vacancy_2050', end): float(last['stock_vacancy']),
        'vacancy_change_dwellings': s['vacancy_change_dwellings'],
        window_key('mean_household_size_2050', end): float(last['household_size']),
    })
    return out


def schema_name(field: str, end: int) -> str:
    """The RESULTS_SCHEMA.md field a window field stands for (stock_vacancy_2035 -> stock_vacancy_2050)."""
    return field if end == YEARS[-1] else field.replace(str(end), '2050')


def window_text(text: str, end: int) -> str:
    """A label or meaning written for 2026-2050, said for the window 2026-end."""
    if end == YEARS[-1]:
        return text
    return (text.replace('2026–2050', f'2026–{end}').replace('2027–2050', f'2027–{end}')
            .replace('2026-2050', f'2026-{end}').replace(' 2050', f' {end}'))


# The demand band booked in 2050 only (core bands.py: rem[-1] = 1, "the 2050 booking of what is still unusable"):
# zero in every earlier year, so a window shorter than 2050 leaves it out (D41).
BOOKED_IN_2050 = ('Surplus kept vacant (2050)',)


def window_bands(bands_annual, end: int):
    """The demand bands by year for a window ending in end (D41): the window's years; for a window shorter than 2050
    without the band booked in 2050 only (checked to be zero in the window) and with the maintenance label naming the
    window ('Maintenance (B2, B4), 2026–2050' -> 2026–end; its yearly values are that year's maintenance)."""
    import re
    d = in_window(bands_annual, end)
    if end == 2050:
        return d
    late = d['band'].isin(BOOKED_IN_2050)
    if (d.loc[late, ['floor_area_Mm2', 'carbon_kt']].abs().to_numpy() > 0).any():
        raise RuntimeError('window_bands: a band booked in 2050 has values before 2050')
    d = d.loc[~late].copy()
    d['band'] = d['band'].map(lambda b: re.sub(r', 2026[-–]2050$', f', 2026–{end}', b))
    return d
