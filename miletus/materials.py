"""Carbon by material for a lever run (D24): the run's own carbon, split by the model's own material data.

The paper splits carbon by material in the projection only (projection.py flow_annual: floor area by typology x each
material's construction-year intensity, the in-window events by material, soil apart). The lever layer
(pathways.run) works on typology totals. This module splits a lever run's carbon with the same material data, using
only what the model itself applies, so that the materials add up to the run's carbon (checked, 1e-9 relative):

  A1-A3, material g, typology t, year y:
      k13 (A_gt(y) m10_t(y) + sum over the L10 classes k in g of a13_class_kt(y) corr_kt(y))
      A_gt = MAT_STAGE A1-A3 - DECARB13 (the projection's material path); m10 = 1 and corr = 0 without L10.
      L10 applies one archetype multiplier m to every item (the model's statement: uniform within a typology) and a
      class factor to the cement and steel classes; each class belongs to one material group
      (Building_factors.MATERIAL_GROUPS, the rest OTHERS), so the class terms go to their group.
  A4-A5: the typology's A4-A5 path (info['a45'], with L9) x the material's share of the 2025 A4-A5 (MAT_STAGE).
      The model scales A4-A5 as one stage (its decarbonisation and L9 are one factor on the typology's A4-A5; the case
      studies do not separate A4-A5 by process); the projection's own split does the same.
  B2, B4: the run's floor area by cohort x the material's event kernel (projection EVENTS_MAT), with L10 on the
      A1-A3 component of the events (m10 - 1 on the material's A1-A3 kernel, the class kernels with corr) and kB.
  Soil carbon loss: the run's own soil (E['soil']).
  k13, kB: the carbon-factor multipliers of the typology (run._apply_multipliers), on every material alike.

Not split: runs with L8. L8 replaces the typical design by lower-carbon designs through one ratio r on the whole
A1-A3 term (a Harrell-Davis quantile of case-study ratios); the model has no material composition for that ratio, so
any split would need a new assumption. material_annual() returns None with that reason.
"""
from __future__ import annotations

import functools

import numpy as np
import pandas as pd

import miletus.core  # noqa: F401
import Building_factors as BF
import events as EV

MATERIALS = ('CONCRETE (incl. reinforced)', 'STEEL', 'TIMBER', 'PLASTERBOARD', 'PLASTICS & PAINT', 'OTHERS')
SOIL = 'SOIL'
TOL = 1e-9
L8_REASON = ('L8 lowers material carbon through one ratio on the whole A1–A3 term (a quantile of case-study '
             'ratios), and the model has no material composition for that ratio; a split by material would need a '
             'new assumption, so only the split by life-cycle stage is shown for runs with L8.')


def group_of(cls):
    """The material group of an item class (Building_factors.MATERIAL_GROUPS; the rest, the elevator included,
    OTHERS)."""
    for g, raws in BF.MATERIAL_GROUPS.items():
        if cls in raws:
            return g
    return BF.OTHERS_LABEL


@functools.lru_cache(maxsize=16)
def _a13_event_kernels(key):
    """{typology: {material: A1-A3 component event kernel}} of the projection state of `key` (run._state)."""
    from miletus import run as MR
    import validation
    B = MR._state(key)
    P = validation.projection
    fy = np.asarray(B['forecast_years'])
    out = {}
    for t in B['typ_names']:
        prof = B['EV_PROFILE'][B['EV_PROFILE']['Typology'] == t].reset_index(drop=True)
        settings = dict(key)
        f = EV.row_factors(prof, fy, settings.get('DECARB_MODE', P.DECARB_MODE),
                           settings.get('DECARB_ITEM_CASE', P.DECARB_ITEM_CASE),
                           settings.get('DECARB_A45', P.DECARB_A45))
        a = (prof['Component'] == 'A1-A3').to_numpy()
        out[t] = EV.kernel(prof[a].reset_index(drop=True), fy, f[a], by_material=True)
    return out


def split(key, ctx, R, mult_key=None):
    """{material or SOIL: annual kg over the run's years (index 0 = 2025)} of one run: key the projection state key
    (run._key), ctx the run's context (multipliers applied), R the pathways.run result, mult_key run._mult_key (None:
    no multipliers). Raises ValueError if L8 is on."""
    from miletus import run as MR
    info = R['info']
    if 'L8' in info['levels']:
        raise ValueError(L8_REASON)
    B = MR._state(key)
    typ = list(ctx['typ'])
    mult = dict(mult_key) if mult_key is not None else {}
    gfa = np.asarray(R['E']['gfa_t'], float)
    n = gfa.shape[1]
    ms = B['MAT_STAGE']
    d13 = B['DECARB13']
    m10, corr = info.get('m10'), info.get('l10_corr') or {}
    ev_mat = B['EVENTS_MAT']
    ev13 = _a13_event_kernels(key) if (m10 is not None and ev_mat is not None) else None
    out = {g: np.zeros(n) for g in MATERIALS}
    for i, t in enumerate(typ):
        k13, _, kB = mult.get(t, (1.0, 1.0, 1.0))
        a45_2025 = float(ms['A4-A5'][t].sum())        # the share base: the projection's 2025 A4-A5 (k45 is in a45_t)
        mt = np.ones(n) if m10 is None else np.asarray(m10[t], float)
        a45_t = np.asarray(info['a45'][t], float)
        for g in MATERIALS:
            A = float(ms['A1-A3'].loc[g, t]) - (np.asarray(d13[g][t], float) if d13 else 0.0)
            a13 = k13 * A * mt
            for k, c in corr.get(t, {}).items():      # ctx class paths carry k13 already
                if group_of(k) == g:
                    a13 = a13 + np.asarray(ctx['a13_class'][t][k], float) * np.asarray(c, float)
            a45 = a45_t * (float(ms['A4-A5'].loc[g, t]) / a45_2025)
            b = np.zeros(n)
            if ev_mat is not None and g in ev_mat[t]:
                K = np.asarray(ev_mat[t][g], float)
                if ev13 is not None and g in ev13[t]:
                    K = K + np.asarray(ev13[t][g], float) * (mt - 1.0)[None, :]
                K = kB * K
                for k, c in corr.get(t, {}).items():  # ctx class kernels carry kB already
                    if group_of(k) == g:
                        K = K + np.asarray(ctx['events_a13_class'][t][k], float) * np.asarray(c, float)[None, :]
                b = gfa[i] @ K
            out[g] = out[g] + gfa[i] * (a13 + a45) + b
    out[SOIL] = np.asarray(R['E']['soil'], float)
    return out


def annual_table(parts, years, carbon_kt):
    """DataFrame year + one column per material (kt) over `years` (the run's annual table), checked against the
    run's annual carbon (1e-9 relative)."""
    out = pd.DataFrame({'year': list(years)})
    for g in MATERIALS + (SOIL,):
        out[g] = np.asarray(parts[g], float)[1:] / 1e6
    total = out[list(MATERIALS) + [SOIL]].sum(axis=1).to_numpy()
    c = np.asarray(carbon_kt, float)
    if not (np.abs(total - c) <= TOL * np.abs(c).clip(min=1.0)).all():
        worst = float(np.max(np.abs(total - c) / np.abs(c).clip(min=1.0)))
        raise RuntimeError(f'materials: the materials do not add up to the annual carbon (worst {worst:.2e}).')
    return out
