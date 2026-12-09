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
