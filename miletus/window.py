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


def used_up_year(r, which: str):
    """The year NZ new housing's share of the carbon budget for 2026-2050 is used up under the share principle `which`
    ('AR', 'AtP' or 'user'): the first year in which the carbon emitted since 2026 reaches the whole 2026-2050 share
    (the sum of the yearly budgets). None: not used up by 2050 (or no such budget). A Miletus reading of the run's
    annual series (docs/DECISIONS.md D29); it does not depend on the reporting window."""
    a = r.annual[(r.annual['year'] >= YEARS[0]) & (r.annual['year'] <= YEARS[-1])].sort_values('year')
    if which == 'user':
        total = user_budget_window(r.config, YEARS[-1])
    else:
        total = float(a[f'B_{which}_kt'].sum())
    if total is None:
        return None
    cum = a['carbon_kt'].cumsum().to_numpy()
    hit = (cum >= total).nonzero()[0]
    return int(a['year'].iloc[hit[0]]) if len(hit) else None
