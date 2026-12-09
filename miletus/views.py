"""Display views of a result, with the paper's own rules (no new model logic): the demand bands merged into the
paper's display bands (bands.DISPLAY, DISPLAY_ORDER, DISPLAY_LABEL, as the paper's figures draw them)."""
from __future__ import annotations

import pandas as pd

import miletus.core  # noqa: F401
import bands as BANDS
import naming as N

_ID_OF_LABEL = {N.band_data_label(b): b for b in N.BANDS}


def display_bands(bands: pd.DataFrame) -> pd.DataFrame:
    """Rows (display id, label, floor_area_Mm2, carbon_kt) in the paper's display order; the detailed bands are summed
    into their display band (bands.DISPLAY). The totals are unchanged."""
    d = bands.copy()
    unknown = set(d['band']) - set(_ID_OF_LABEL)
    if unknown:
        raise KeyError(f'display_bands: unknown band labels {sorted(unknown)}')
    d['display'] = d['band'].map(lambda b: BANDS.DISPLAY[_ID_OF_LABEL[b]])
    keys = [c for c in ('year',) if c in d.columns]
    g = d.groupby(keys + ['display'], sort=False)[['floor_area_Mm2', 'carbon_kt']].sum().reset_index()
    g['order'] = g['display'].map(BANDS.DISPLAY_ORDER.index)
    g['label'] = g['display'].map(BANDS.DISPLAY_LABEL)
    g = g.sort_values(keys + ['order']).drop(columns='order').reset_index(drop=True)
    for c in ('floor_area_Mm2', 'carbon_kt'):
        if abs(g[c].sum() - d[c].sum()) > 1e-9 * max(1.0, abs(d[c].sum())):
            raise RuntimeError('display_bands: the display bands do not add up to the detailed bands')
    return g


# ---------------------------------------------------------------- carbon by life-cycle stage and by material ----
STAGES = (('a1a3_kt', 'Materials (A1–A3)', 'a1_a3'), ('a4a5_kt', 'Construction (A4–A5)', 'a4_a5'),
          ('soil_carbon_loss_kt', 'Soil carbon loss', 'soil_carbon_loss'),
          ('maintenance_kt', 'Maintenance (B2, B4)', 'maintenance'))
MATERIALS = (('CONCRETE (incl. reinforced)', 'Concrete (incl. reinforced)', 'concrete'), ('STEEL', 'Steel', 'steel'),
             ('TIMBER', 'Timber', 'timber'), ('PLASTERBOARD', 'Plasterboard', 'plasterboard'),
             ('PLASTICS & PAINT', 'Plastics & paint', 'plastics_paint'), ('OTHERS', 'Others', 'others'),
             ('SOIL', 'Soil carbon loss', 'soil_carbon_loss'))


def stage_annual(r) -> pd.DataFrame:
    """Annual carbon (kt) by life-cycle stage, from the run's own annual table (pathways.annual_rows); the stages add
    up to the annual carbon (checked to 1e-9, as the paper's projection.export_stage_material checks them)."""
    a = r.annual
    out = pd.DataFrame({'year': a['year']})
    for col, label, _ in STAGES:
        out[label] = a[col]
    total = out[[s[1] for s in STAGES]].sum(axis=1)
    if not (abs(total - a['carbon_kt']) <= 1e-9 * a['carbon_kt'].abs().clip(lower=1.0)).all():
        raise RuntimeError('stage_annual: the stages do not add up to the annual carbon')
    return out


def material_annual(r):
    """Annual carbon (kt) by material (the six material groups and soil carbon loss; each includes its maintenance),
    or None. The paper splits carbon by material in the projection only (projection.export_stage_material,
    flow_annual): so this is given for runs without levers and without carbon-factor multipliers, read from the
    run's own projection state and checked to add up to the run's annual carbon (1e-9). The paper's lever layer
    (pathways.run) carries no material split."""
    from miletus import run as MR
    cfg = r.config
    if cfg.lever_levels() or not cfg.multipliers_are_default():
        return None
    fa = MR._state(MR._key(MR.projection_settings(cfg)))['flow_annual']
    years = [int(y) for y in r.annual['year']]
    if [int(y) for y in fa.index] != years or set(fa.columns) != {m[0] for m in MATERIALS}:
        return None
    out = pd.DataFrame({'year': years})
    for col, label, _ in MATERIALS:
        out[label] = fa[col].to_numpy(float) / 1e6
    total = out[[m[1] for m in MATERIALS]].sum(axis=1).to_numpy()
    c = r.annual['carbon_kt'].to_numpy(float)
    if not (abs(total - c) <= 1e-9 * abs(c).clip(min=1.0)).all():
        raise RuntimeError('material_annual: the materials do not add up to the annual carbon')
    return out
