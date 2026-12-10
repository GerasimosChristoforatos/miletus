"""'More results' on the Results page (Step 4f, docs/DECISIONS.md D30): the run per person and per new dwelling, and
the run's upfront intensity beside published reference values. Read from the run's annual series over the reporting
window 2026-end; nothing here changes a model number.

Definitions (all over the years 2026-end of the window, or one year for the selected years):
- population = households x household size of the run's annual series (the Stats NZ median projection the model
  uses; equal to the AESA population P_NZ);
- per person: kg CO2e per person and year = sum carbon / sum population (person-years);
- per new dwelling: t CO2e per dwelling built = sum carbon / sum dwellings built (in scope), and the upfront part
  (A1-A5 and soil carbon) alone. In one year, carbon also holds the maintenance (B2/B4) of the dwellings built since
  2026, so the yearly 'all carbon' per new dwelling is not a per-dwelling footprint; the upfront part is;
- per m2: kg CO2e per m2 of floor area built = sum stages / sum floor area (gross floor area of the case studies),
  for A1-A5 (A1-A3 + A4-A5, without soil carbon) and for A4-A5.
"""
from __future__ import annotations

import csv
import os

import miletus.core  # noqa: F401
import _paths

START = 2026
SELECTED_YEARS = (2026, 2030, 2035, 2040, 2050)
REFERENCE_FILE = os.path.join(_paths.PACK_DIR, 'reference_values.csv')


def _window(r, first, last):
    a = r.annual
    return a[(a['year'] >= first) & (a['year'] <= last)].sort_values('year')


def _per(a) -> dict:
    pop = float((a['households'] * a['household_size']).sum())
    dw = float(a['dwellings_built'].sum())
    fa = float(a['floor_area_Mm2'].sum()) * 1e6
    c, up = float(a['carbon_kt'].sum()), float(a['upfront_kt'].sum())
    a15 = float((a['a1a3_kt'] + a['a4a5_kt']).sum())
    return dict(kg_per_person_year=c * 1e6 / pop if pop else None,
                t_per_dwelling=c * 1e3 / dw if dw else None,
                t_upfront_per_dwelling=up * 1e3 / dw if dw else None,
                a1a5_kg_per_m2=a15 * 1e6 / fa if fa else None,
                a4a5_kg_per_m2=float(a['a4a5_kt'].sum()) * 1e6 / fa if fa else None)


def per_unit(r, end: int) -> dict:
    """{'period': {...}, 'years': {year: {...}}} for the window 2026-end and the selected years up to end."""
    return dict(period=_per(_window(r, START, end)),
                years={y: _per(_window(r, y, y)) for y in SELECTED_YEARS if y <= end})


def reference_values_shown(env=None) -> bool:
    """Whether More results shows the reference values: only with MILETUS_REFERENCE_VALUES=on (default off, until
    their primary sources are verified; CHANGELOG backlog)."""
    env = os.environ if env is None else env
    return env.get('MILETUS_REFERENCE_VALUES', 'off').strip().lower() in ('on', '1', 'true', 'yes')


def reference_values(path: str = REFERENCE_FILE) -> list[dict]:
    """The pack's reference values (packs/<pack>/reference_values.csv): id, label, value (float or None), unit,
    reference_period_yr, stages, basis, scope_note, source, status. Refuses a file without them rather than showing none."""
    if not os.path.exists(path):
        raise FileNotFoundError(f'reference values: no file at {path}')
    rows = list(csv.DictReader(open(path, encoding='utf-8')))
    need = {'id', 'label', 'value', 'unit', 'reference_period_yr', 'stages', 'basis', 'scope_note', 'source', 'status'}
    if not rows or need - set(rows[0]):
        raise ValueError(f'{path}: needs the columns {sorted(need)}')
    for row in rows:
        row['value'] = float(row['value']) if row['value'].strip() else None
    return rows


def per_m2_reference(row: dict) -> float:
    """A reference value as kg CO2e/m2: a yearly value (kg CO2e/m2/yr) times its reference period
    (reference_period_yr in the file, e.g. 50 years in the Danish rules); a per-m2 value unchanged."""
    if row['unit'] == 'kg CO2e/m2/yr':
        if not row.get('reference_period_yr'):
            raise ValueError(f"reference value {row['id']}: a yearly value needs its reference period")
        return row['value'] * float(row['reference_period_yr'])
    if row['unit'] == 'kg CO2e/m2':
        return row['value']
    raise ValueError(f"reference value {row['id']}: unit {row['unit']!r} not known")
