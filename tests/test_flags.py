"""Result flags (miletus/flags.py, RunResult.flags) and the precomputed Monte Carlo band (RunResult.mc_band)."""

import pandas as pd
import pytest

from miletus import flags as FL
from miletus.config import RunConfig
from miletus.run import run


KEYS = {'ar_budget_changed', 'ar_budget', 'outside_paper_range', 'mc_band_available', 'mc_band_run',
        'miletus_option_used', 'miletus_options'}


def options(cfg):
    return [o['option'] for o in FL.outside_paper_range(RunConfig(**cfg))]


# ---------------------------------------------------------------- outside_paper_range ----
def test_defaults_are_inside_the_paper_range():
    assert FL.outside_paper_range(RunConfig()) == []


@pytest.mark.parametrize('cfg, inside', [
    (dict(completion_rate=0.93), True), (dict(completion_rate=0.96), True),
    (dict(completion_rate=0.929), False), (dict(completion_rate=0.961), False),
    (dict(completion_lag_months=0), True), (dict(completion_lag_months=19), True),
    (dict(completion_lag_months=20), False),
    (dict(ramp=2030), True), (dict(ramp=2045), True), (dict(ramp=2040), True),
])
def test_completion_and_ramp_edges(cfg, inside):
    assert (options(cfg) == []) is inside


def test_ramp_outside_tested_years():
    from miletus.config import RAMP_END_MAX, RAMP_END_MIN
    for y in (RAMP_END_MIN, RAMP_END_MAX):
        if not FL.PAPER_RAMP_END[0] <= y <= FL.PAPER_RAMP_END[1]:
            assert options(dict(ramp=y)) == ['ramp']


def test_multiplier_span_is_the_paper_single_case_rows():
    span = FL.paper_multiplier_span()
    for t, (lo, hi) in span.items():
        assert lo < 1.0 < hi
        assert options({'factor_multipliers': {t: {'A1-A3': lo, 'A4-A5': hi, 'B2,B4': 1.0}}}) == []
        out = options({'factor_multipliers': {t: {'A4-A5': hi * 1.01}}})
        assert out == [f'factor_multipliers.{t}.A4-A5']


def test_constant_rate_flagged_outside_low_to_very_high():
    lo, hi = FL.paper_replacement_span()
    assert options(dict(replacement='CONST', constant_rate_pct=str(100 * lo))) == []
    assert options(dict(replacement='CONST', constant_rate_pct='0')) == ['constant_rate_pct']
    assert options(dict(replacement='CONST', constant_rate_pct='1')) == ['constant_rate_pct']
    assert lo * 100 < 0.06 and hi * 100 > 0.17      # Low (0.059 %/yr) to above High (0.173 %/yr)


def test_flag_entries_show_the_tested_range():
    out = FL.outside_paper_range(RunConfig(completion_rate=0.9))
    assert out == [dict(option='completion_rate', value=0.9, tested='0.93-0.96')]


# ---------------------------------------------------------------- miletus_option_used ----
@pytest.mark.parametrize('cfg, used', [
    ({}, False),
    (dict(replacement='VHIGH'), False),
    (dict(ramp=2035), False),
    (dict(ramp=2040), True),
    (dict(replacement='CONST', constant_rate_pct='0.1'), True),
    ({'factor_multipliers': {'Detached': {'A1-A3': 1.2, 'A4-A5': 1.2, 'B2,B4': 1.2}}}, False),
    ({'factor_multipliers': {'Detached': {'A4-A5': 1.2}}}, True),
    (dict(decarbonisation=False), False),
    (dict(decarbonisation=False, levers={'L8': 'ambitious'}), True),
])
def test_miletus_option_used(cfg, used):
    assert bool(FL.miletus_options(RunConfig(**cfg))) is used


# ---------------------------------------------------------------- mc_band ----
@pytest.mark.parametrize('cfg, band', [
    ({}, 'REF'),
    (dict(preset='pathway', preset_level='moderate'), 'pathway-moderate'),
    (dict(preset='pathway', preset_level='ambitious'), 'pathway-ambitious'),
    (dict(preset='pathway', preset_level='tl'), 'TL'),
    (dict(replacement='CONST', constant_rate_pct='0.1'), None),
    (dict(replacement='HIGH'), None),
    (dict(completion_rate=0.95), None),
    (dict(preset='pathway', preset_level='ambitious', ramp='by2045'), None),
    (dict(levers={'L4': 'tl'}), None),
    (dict(decarbonisation=False), None),
])
def test_mc_band_available(cfg, band):
    r = run(RunConfig(**cfg))
    assert set(r.flags) == KEYS
    assert r.flags['mc_band_run'] == band
    assert r.flags['mc_band_available'] is (band is not None)
    assert (r.mc_band is None) is (band is None)


def test_mc_band_values_are_the_precomputed_summary():
    import layout
    s = pd.read_csv(layout.data('pathways/montecarlo_summary.csv'), float_precision='round_trip')
    for cfg, name in (({}, 'REF'), (dict(preset='pathway', preset_level='ambitious'), 'pathway_ambitious')):
        r = run(RunConfig(**cfg))
        rows = s[s['run'] == name]
        assert set(r.mc_band) == set(rows['quantity'])
        for _, row in rows.iterrows():
            assert r.mc_band[row['quantity']]['p50'] == row['p50']
            assert r.mc_band[row['quantity']]['p5'] == row['p5']
            assert r.mc_band[row['quantity']]['p95'] == row['p95']


def test_mc_band_central_draw_is_the_run():
    """The band belongs to the run: its central draw is the deterministic run (pathways_mc's own check)."""
    import layout
    s = pd.read_csv(layout.data('pathways/montecarlo_summary.csv'), float_precision='round_trip')
    assert (s['central_draw_max_rel_diff'].dropna() < 1e-9).all()


def test_ar_budget_flag_carries_old_and_new():
    r = run(RunConfig(completion_rate=0.95))
    a = r.flags['ar_budget']
    assert r.flags['ar_budget_changed'] is True and a['reasons']
    assert a['B_AR_kt_2026_2050'] != a['default_B_AR_kt_2026_2050']
    r0 = run(RunConfig())
    assert r0.flags['ar_budget_changed'] is False and r0.flags['ar_budget']['reasons'] == []
