"""Step 4c, D23: the overbuild absorption option.

* the default (absorbed by 2035, the model's logistic rule) is the paper's Reference, exactly;
* each timing the paper evaluated (Sensitivity.py '2026 overbuild' rows: by 2030, by 2045, never) reproduces its
  published sensitivity result exactly (sensitivity/reference_carbon.csv, the projection totals Sensitivity.totals);
* the option never touches the AR or AtP budget (the AR base is built from past building only);
* the Monte Carlo refuses it with a reason (the setup and its check were built with absorption by 2035);
* validated for the evaluated timings on the Reference without levers, exploratory otherwise.
"""
import os

import pandas as pd
import pytest

import miletus.core  # noqa: F401
import Sensitivity as SE
from miletus import flags as FL
from miletus import mc
from miletus import run as MR
from miletus import share
from miletus.config import RunConfig
from miletus.run import run

FIX = os.path.join(os.path.dirname(__file__), 'fixtures', 'paper_v5.0.0', 'sensitivity', 'reference_carbon.csv')


@pytest.fixture(scope='module')
def published():
    d = pd.read_csv(FIX, float_precision='round_trip')
    return dict(zip(d['case'], d['carbon_kt'])), float(d['central_carbon_kt'].iloc[0])


@pytest.fixture(scope='module')
def ref():
    return run()


def test_default_is_the_reference(ref, published):
    _, central = published
    for a in ('by2035', 2035):
        r = run(RunConfig(overbuild_absorption=a))
        assert r.metrics == ref.metrics
        assert r.annual.equals(ref.annual)
        assert r.metrics['carbon_kt'] == central
        assert r.setting == 'validated'


@pytest.mark.parametrize('opt', ['by2030', 'by2045', 'never'])
def test_evaluated_timings_reproduce_the_sensitivity_rows(opt, published):
    pub, _ = published
    cfg = RunConfig(overbuild_absorption=opt)
    _, carbon = SE.totals(MR._state(MR._key(MR.projection_settings(cfg))))
    assert carbon == pub[FL.PUBLISHED_ABSORPTION[opt]]                   # exact
    r = run(cfg)
    # the pathway layer sums the same carbon in another order (by year, not by typology): equal to 1e-12
    assert r.metrics['carbon_kt'] == pytest.approx(carbon, rel=1e-12, abs=0)
    assert r.setting == 'validated', r.setting_reasons
    assert r.flags['mc_band_run'] is None and r.uncertainty is None


@pytest.mark.parametrize('opt', ['by2030', 'never', 2028, 2040])
def test_budgets_unchanged(opt, ref):
    r = run(RunConfig(overbuild_absorption=opt))
    for k in ('B_AR_kt', 'B_AtP_kt'):
        assert r.metrics[k] == ref.metrics[k]
    assert r.flags['ar_budget'] == ref.flags['ar_budget']
    assert MR.projection_settings(RunConfig(overbuild_absorption=opt), for_ar_base=True) == \
        MR.projection_settings(RunConfig(), for_ar_base=True)


def test_other_years_and_levers_are_exploratory():
    r = run(RunConfig(overbuild_absorption=2040))
    assert r.setting == 'exploratory'
    assert any('overbuild absorbed by 2040' in w for w in r.setting_reasons)
    r = run(RunConfig(overbuild_absorption=2028))
    assert any(o['option'] == 'overbuild_absorption' for o in r.flags['outside_paper_range'])
    r = run(RunConfig(overbuild_absorption='by2030', preset='pathway'))
    assert r.setting == 'exploratory'
    assert r.flags['mc_band_run'] is None and r.uncertainty is None


def test_monte_carlo_refuses_with_a_reason():
    ok, why = mc.method_allows(RunConfig(overbuild_absorption='never'))
    assert not ok and 'absorption' in why
    assert mc.method_allows(RunConfig(overbuild_absorption='by2035'))[0]


@pytest.mark.parametrize('bad', [2027, 2046, True, 'by2040', 'soon'])
def test_refused(bad):
    with pytest.raises(ValueError):
        RunConfig(overbuild_absorption=bad)


def test_share_round_trip_and_default_links_unchanged():
    for opt in ('never', 2040, 'by2045'):
        c = RunConfig(overbuild_absorption=opt, preset='S1')
        assert share.decode(share.encode(c)) == c
    assert 'overbuild' not in share.decode(share.encode(RunConfig(preset='pathway'))).model_fields_set
    assert share.encode(RunConfig()) == share.encode(RunConfig(overbuild_absorption='by2035'))


def test_app_controls_round_trip():
    import sys
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(__file__)), 'app'))
    import mapping as M
    for opt in ('by2035', 'by2030', 'by2045', 'never', 2040, 2030):
        cfg = RunConfig(overbuild_absorption=opt)
        vals, lam = M.inputs_from_config(cfg)
        back = RunConfig(**M.config_from_inputs(vals, lam))
        assert back.absorption_end() == cfg.absorption_end()
    assert M.config_from_inputs(M.defaults())['overbuild_absorption'] == 'by2035'
