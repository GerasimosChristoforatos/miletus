"""Step 4c, D24: carbon by material for every run (miletus/materials.py).

* without levers and multipliers the lever-layer split equals the projection's own split (flow_annual) to 1e-15, and
  the run shows the projection's split unchanged;
* the materials add up to the run's annual carbon (1e-9 relative) for every preset and every menu run without L8
  (the menu: single levers, strategies, Pathways and TL at by2030 / by2035 / by2045), and for runs with multipliers,
  frozen technology, blends, another scenario and another absorption timing;
* the L10 class paths add up to the material paths of their group (the class terms belong to one group);
* runs with L8 are not split, with the reason.
"""
import contextlib
import io

import numpy as np
import pandas as pd
import pytest

import miletus.core  # noqa: F401
import Building_factors as BF
import levers as LV
import pathways as PW
from miletus import materials as MA
from miletus import run as MR
from miletus.config import LEVERS, RunConfig
from miletus.run import run


def _parts(cfg):
    key = MR._key(MR.projection_settings(cfg))
    ctx = MR._context(key, cfg.replacement)
    mk = MR._mult_key(cfg)
    if mk is not None:
        ctx = MR._apply_multipliers(ctx, mk)
    with contextlib.redirect_stdout(io.StringIO()):
        R = PW.run(ctx, MR._params(), cfg.lever_levels(), cfg.ramp_name())
    return key, MA.split(key, ctx, R, mk)


@pytest.mark.parametrize('cfg', [RunConfig(), RunConfig(replacement='HIGH'), RunConfig(decarbonisation=False),
                                 RunConfig(overbuild_absorption='never'), RunConfig(completion_lag_months=0)])
def test_no_levers_equals_the_projection_split(cfg):
    key, p = _parts(cfg)
    fa = MR._state(key)['flow_annual']
    for g in fa.columns:
        np.testing.assert_allclose(p[g][1:], fa[g].to_numpy(), rtol=1e-15, atol=0)
    r = run(cfg)
    for g in fa.columns:                                   # the run shows the projection's split itself
        assert np.array_equal(r.materials[g].to_numpy(), fa[g].to_numpy() / 1e6)


def _check(r):
    m = r.materials
    assert m is not None, r.materials_note
    tot = m[list(MA.MATERIALS) + [MA.SOIL]].sum(axis=1).to_numpy()
    c = r.annual['carbon_kt'].to_numpy()
    assert (np.abs(tot - c) <= 1e-9 * np.abs(c).clip(min=1.0)).all()


def _menu():
    out = []
    for ramp in ('by2030', 'by2035', 'by2045'):
        for s in ('moderate', 'ambitious', 'tl'):
            out += [dict(levers={L: s}, ramp=ramp) for L in LEVERS]
            out += [dict(levers=LV.pathway_levers(P, s), ramp=ramp) for P in ('S1', 'S2', 'S3', 'pathway')]
    return out


@pytest.mark.parametrize('d', _menu(), ids=lambda d: LV.label(d['levers']) + '-' + d['ramp'])
def test_menu_runs_add_up_or_say_why(d):
    r = run(RunConfig(**d))
    if 'L8' in d['levers']:
        assert r.materials is None and r.materials_note == MA.L8_REASON
    else:
        _check(r)


@pytest.mark.parametrize('d', [
    dict(levers={'L10': {'tl_share': 0.4}}), dict(levers={'L10': 'tl', 'L3': {'tl_share': 0.7}}, ramp=2040),
    dict(levers={'L10': 'tl', 'L9': 'tl'}, factor_multipliers={'Detached': {'A1-A3': 1.3, 'A4-A5': 0.8, 'B2,B4': 1.5},
                                                               'Apartments': {'A1-A3': 0.6, 'A4-A5': 1.2, 'B2,B4': 0.9}}),
    dict(levers={'L10': 'tl', 'L9': 'tl'}, decarbonisation=False),
    dict(levers={'L1': 'tl', 'L2': 'tl', 'L10': 'tl'}, replacement='CONST', constant_rate_pct='0.3'),
    dict(levers={'L4': 'ambitious', 'L10': 'ambitious'}, overbuild_absorption=2040, completion_rate=0.9),
    dict(factor_multipliers={'Townhouses': {'A1-A3': 2.0, 'A4-A5': 1.0, 'B2,B4': 1.0}}),
])
def test_other_options_add_up(d):
    _check(run(RunConfig(**d)))


def test_l10_classes_belong_to_one_group():
    B = MR._state(MR._key(MR.projection_settings(RunConfig())))
    d = pd.read_csv(BF.OUT_A13_CLASS)
    d = d[d['Variant'] == 'horup_item'].assign(g=lambda x: x['Class'].map(MA.group_of))
    fy = list(B['forecast_years'])
    for t in B['typ_names']:
        for g in MA.MATERIALS:
            s = d[(d['Typology'] == t) & (d['g'] == g)].groupby('Year')['A13_kgCO2e_per_m2'].sum().reindex(fy)
            A = float(B['MAT_STAGE']['A1-A3'].loc[g, t]) - np.asarray(B['DECARB13'][g][t], float)
            np.testing.assert_allclose(s.to_numpy(), A, rtol=1e-12, atol=0)
    assert MA.group_of('REINFORCED CONCRETE') == 'CONCRETE (incl. reinforced)'
    assert MA.group_of(LV.L10_ELEVATOR_CLASS) == 'OTHERS' and MA.group_of('FIBRE CEMENT') == 'OTHERS'


def test_l8_runs_are_not_split():
    r = run(RunConfig(levers={'L8': 'ambitious'}))
    assert r.materials is None and 'L8' in r.materials_note
    r = run(RunConfig(preset='pathway', preset_level='moderate'))
    assert r.materials is None
