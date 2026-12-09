"""Each option changes only the outputs it should, and reproduces the paper's own sensitivity rows where the paper
has one (sensitivity/reference_carbon.csv; the AR anchors of aesa/results.json one_at_a_time_ar_base)."""
import numpy as np
import pandas as pd
import pytest

import paper
from miletus.config import RunConfig
from miletus.run import run

SENS = paper.read('sensitivity/reference_carbon.csv')
AR = paper.aesa_results()['one_at_a_time_ar_base']
RTOL = 1e-12        # the paper's own tolerance for these identities (boundaries.one_at_a_time_bases)
FLOOR_AREA = ('floor_area_Mm2', 'floor_area_2027_2050_Mm2')


def sens(case):
    rows = SENS[SENS.iloc[:, 3] == case]
    assert len(rows) == 1, case
    return float(rows.iloc[0, 4])


@pytest.fixture(scope='module')
def ref():
    return run()


# ---------------------------------------------------------------- option 2: completion rate and lag ----
COMPLETION = [  # (config, Sensitivity case, AR row, side)
    (dict(completion_rate=0.93), 'Completion rate 0.93', 'Completion rate 0.93 / 0.96', 'low'),
    (dict(completion_rate=0.96), 'Completion rate 0.96', 'Completion rate 0.93 / 0.96', 'high'),
    (dict(completion_rate=0.95), 'Completion rate 0.95', 'Completion rate 0.95', 'single'),
    (dict(completion_lag_months=15), 'Completion lag 15 months', 'Completion lag 15 / 19 months', 'low'),
    (dict(completion_lag_months=19), 'Completion lag 19 months', 'Completion lag 15 / 19 months', 'high'),
    (dict(completion_lag_months=0), 'Completion lag 0 months (same calendar year)', 'Completion lag 0 months', 'single'),
]


@pytest.mark.parametrize('cfg,case,row,side', COMPLETION)
def test_completion_reproduces_paper_sensitivity_and_ar_rule(cfg, case, row, side, ref):
    r = run(RunConfig(**cfg))
    assert r.metrics['carbon_kt'] == pytest.approx(sens(case), rel=RTOL)
    # D3: the AR budget is recomputed by the paper's rule, flagged, with the old and new values
    a = AR[row]['sides'][side]
    assert r.flags['ar_budget_changed'] and r.flags['ar_budget']['reasons']
    assert r.flags['ar_budget']['I_sec_base_kg'] == pytest.approx(a['I_sec_base_kg'], rel=RTOL)
    assert r.flags['ar_budget']['B_AR_kt_2026_2050'] == pytest.approx(a['B_AR_kt_2026_2050'], rel=RTOL)
    assert r.flags['ar_budget']['default_B_AR_kt_2026_2050'] == ref.metrics['B_AR_kt']
    assert r.metrics['B_AR_kt'] == pytest.approx(a['B_AR_kt_2026_2050'], rel=RTOL)
    # the AtP budget does not depend on the history behind the AR base
    assert r.metrics['B_AtP_kt'] == ref.metrics['B_AtP_kt']


def test_default_ar_base_is_the_papers(ref):
    # the default run's AR budget equals aesa/annual.csv; the recompute function reproduces it from I_sec,base
    from miletus.run import ar_series
    assert ref.flags['ar_budget_changed'] is False and ref.flags['ar_budget']['reasons'] == []
    b = ar_series(ref.flags['ar_budget']['I_sec_base_kg'])
    assert b.sum() / 1e6 == pytest.approx(ref.metrics['B_AR_kt'], rel=RTOL)


# ---------------------------------------------------------------- option 2: ramp ----
def test_ramp_named_years_equal_paper_sensitivities():
    for y in (2030, 2045):
        a = run(RunConfig(preset='pathway', preset_level='ambitious', ramp=f'by{y}')).metrics
        b = run(RunConfig(preset='pathway', preset_level='ambitious', ramp=y)).metrics
        assert a['carbon_kt'] == b['carbon_kt'] and a['LoE_AR'] == b['LoE_AR']
    a = run(RunConfig(preset='pathway', preset_level='ambitious')).metrics
    b = run(RunConfig(preset='pathway', preset_level='ambitious', ramp=2035)).metrics
    assert a['carbon_kt'] == b['carbon_kt']


def test_custom_ramp_between_neighbours_and_no_effect_without_levers(ref):
    c = {y: run(RunConfig(preset='pathway', preset_level='ambitious', ramp=y)).metrics['carbon_kt']
         for y in (2030, 2033, 2035, 2040, 2045)}
    assert c[2030] < c[2033] < c[2035] < c[2040] < c[2045]          # later full strength -> more carbon
    assert run(RunConfig(ramp=2040)).metrics['carbon_kt'] == ref.metrics['carbon_kt']
    assert run(RunConfig(ramp=2040)).flags['ar_budget_changed'] is False


# ---------------------------------------------------------------- option 3: carbon factors ----
def test_frozen_technology_reproduces_paper(ref):
    """S1-1: no levers, frozen factors = the paper's frozen-technology result (Sensitivity.FROZEN_CASE)."""
    r = run(RunConfig(decarbonisation=False))
    assert r.metrics['carbon_kt'] == pytest.approx(sens('Frozen technology: 2025 factors held (no decarbonisation)'),
                                                   rel=RTOL)
    assert r.metrics['carbon_kt'] > ref.metrics['carbon_kt']
    for k in FLOOR_AREA + ('B_AR_kt', 'B_AtP_kt', 'soil_carbon_loss_kt'):
        assert r.metrics[k] == ref.metrics[k], k                       # D3: reference base; same building
    assert r.flags['ar_budget_changed'] is False


@pytest.mark.parametrize('lever', ['L8', 'L9', 'L10'])
def test_frozen_technology_with_carbon_levers(lever):
    """S1-1: the carbon levers act on the frozen path (lower carbon, same floor area); the stage-split identity of
    pathways.metrics holds (it raises otherwise)."""
    base = run(RunConfig(decarbonisation=False))
    for lv in ('moderate', 'ambitious', 'tl'):
        r = run(RunConfig(decarbonisation=False, levers={lever: lv}))
        assert r.metrics['carbon_kt'] < base.metrics['carbon_kt']
        assert r.metrics['floor_area_Mm2'] == base.metrics['floor_area_Mm2']


def test_frozen_l9_target_is_paper_rule_on_held_path():
    """With the held A4-A5 path, L9 at full strength cuts A4-A5 by sum(share x cut), as on the adopted path."""
    import miletus.core  # noqa: F401
    import levers as LV
    yrs = list(range(2025, 2051))
    for lam in (0.5, 1.0, 'tl'):
        cut = 1.0 - sum(LV.L9_SHARES[q] * LV.l9_cut(lam)[q] for q in LV.L9_PARTS)
        assert np.allclose(LV.a45_target(yrs, lam, 'held'), cut, rtol=0, atol=1e-15)
        assert np.array_equal(LV.a45_target(yrs, lam, 'resch'), LV.a45_reference(yrs) * cut)


FACTOR_ROWS = [  # (factors_typology column, Sensitivity case, AR row, side)
    ('emb_building_min', 'Materials: lowest single case study', 'Single case study: lowest / highest', 'low'),
    ('emb_building_max', 'Materials: highest single case study', 'Single case study: lowest / highest', 'high'),
    ('emb_jackknife_min', 'Materials: jackknife low (all typologies)', 'Case studies: jackknife low / high', 'low'),
    ('emb_jackknife_max', 'Materials: jackknife high (all typologies)', 'Case studies: jackknife low / high', 'high'),
]


@pytest.mark.parametrize('col,case,row,side', FACTOR_ROWS)
def test_uniform_multipliers_reproduce_paper_factor_rows(col, case, row, side, ref):
    """The paper scales each typology's materials carbon by emb_col / emb0 (Sensitivity.carbon_with); the same ratio
    on all three stages of that typology must give the paper's carbon and the paper's recomputed AR base."""
    import os
    from conftest import REPO
    tf = pd.read_csv(os.path.join(REPO, 'precomputed', 'nz', 'data', 'factors', 'factors_typology.csv'),
                     float_precision='round_trip').set_index('Typology')
    k = (tf[col] / tf['embodied_materials']).to_dict()
    mult = {t: {'A1-A3': k[t], 'A4-A5': k[t], 'B2,B4': k[t]} for t in ('Detached', 'Townhouses', 'Apartments')}
    r = run(RunConfig(factor_multipliers=mult))
    assert r.metrics['carbon_kt'] == pytest.approx(sens(case), rel=RTOL)
    assert r.metrics['soil_carbon_loss_kt'] == ref.metrics['soil_carbon_loss_kt']
    for k_ in FLOOR_AREA:
        assert r.metrics[k_] == ref.metrics[k_]
    a = AR[row]['sides'][side]
    assert r.flags['ar_budget_changed'] and 'carbon-factor level' in r.flags['ar_budget']['reasons']
    assert r.flags['ar_budget']['I_sec_base_kg'] == pytest.approx(a['I_sec_base_kg'], rel=RTOL)
    assert r.metrics['B_AR_kt'] == pytest.approx(a['B_AR_kt_2026_2050'], rel=RTOL)


def test_stage_multiplier_moves_only_its_stage(ref):
    up = run(RunConfig(factor_multipliers={'Detached': {'A4-A5': 1.5}}))
    bb = run(RunConfig(factor_multipliers={'Apartments': {'B2,B4': 2.0}}))
    assert up.metrics['upfront_kt'] > ref.metrics['upfront_kt']
    assert up.metrics['maintenance_kt'] == pytest.approx(ref.metrics['maintenance_kt'], rel=RTOL)
    assert bb.metrics['maintenance_kt'] > ref.metrics['maintenance_kt']
    assert bb.metrics['upfront_kt'] == pytest.approx(ref.metrics['upfront_kt'], rel=RTOL)
    for r in (up, bb):
        assert r.metrics['soil_carbon_loss_kt'] == ref.metrics['soil_carbon_loss_kt']
        for k in FLOOR_AREA + ('B_AtP_kt',):
            assert r.metrics[k] == ref.metrics[k]


def test_unit_multipliers_are_the_paper(ref):
    r = run(RunConfig(factor_multipliers={'Detached': {'A1-A3': 1.0}}))
    assert r.metrics['carbon_kt'] == ref.metrics['carbon_kt'] and r.flags['ar_budget_changed'] is False


# ---------------------------------------------------------------- option 4: levers ----
def test_carbon_only_lever_keeps_floor_area(ref):
    r = run(RunConfig(levers={'L8': 'ambitious'}))
    assert r.metrics['carbon_kt'] < ref.metrics['carbon_kt']
    for k in FLOOR_AREA + ('B_AR_kt', 'B_AtP_kt'):
        assert r.metrics[k] == ref.metrics[k]


def test_lever_entry_overrides_preset():
    a = run(RunConfig(preset='S1', preset_level='ambitious', levers={'L2': 'reference'}))
    b = run(RunConfig(levers={L: 'ambitious' for L in ('L1', 'L3', 'L4', 'L5')}))
    assert a.metrics['carbon_kt'] == b.metrics['carbon_kt']


# ---------------------------------------------------------------- option 5: budget view ----
def test_budget_view_changes_only_the_view(ref):
    r = run(RunConfig(budget='AtP'))
    assert r.loe == ref.metrics['LoE_AtP'] and ref.loe == ref.metrics['LoE_AR']
    assert r.metrics['carbon_kt'] == ref.metrics['carbon_kt'] and r.metrics['LoE_AR'] == ref.metrics['LoE_AR']
    assert r.annual.equals(ref.annual)


# ---------------------------------------------------------------- option 1: replacement ----
def test_replacement_keeps_reference_ar_base(ref):
    for v in ('LOW', 'HIGH'):
        r = run(RunConfig(replacement=v))
        assert r.metrics['B_AR_kt'] == ref.metrics['B_AR_kt'] and r.flags['ar_budget_changed'] is False
    assert run(RunConfig(replacement='LOW')).metrics['carbon_kt'] < ref.metrics['carbon_kt'] < \
        run(RunConfig(replacement='HIGH')).metrics['carbon_kt']
