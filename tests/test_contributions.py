"""Demand bands (RunResult.bands) and lever contributions (miletus/contributions.py) reproduce the paper's published
tables exactly: pathways/bands.csv, bands_annual.csv, waterfall.csv, waterfall_tl_from_reference.csv, shapley.csv."""
import pandas as pd
import pytest

import paper
from miletus import contributions as C
from miletus.config import RunConfig
from miletus.run import run
from test_defaults_equal_paper import CASES, config_of

BANDS = paper.read('pathways/bands.csv')
BANDS = BANDS[BANDS['definition'] == 'in_scope']
BANDS_ANNUAL = paper.read('pathways/bands_annual.csv')
WF = paper.read('pathways/waterfall.csv')
WF_TL = paper.read('pathways/waterfall_tl_from_reference.csv')
SHAP = paper.read('pathways/shapley.csv')


def exact(df, cols):
    """As the paper's CSV writer writes and reads back (D10)."""
    return paper.as_table(df, cols)


@pytest.mark.parametrize('name,scenario', CASES)
def test_bands_reproduced_exactly(name, scenario):
    r = run(config_of(name, scenario))
    want = BANDS[(BANDS['run'] == name) & (BANDS['scenario'] == scenario)].set_index('band')
    got = exact(r.bands, ['band', 'floor_area_Mm2', 'carbon_kt']).set_index('band')
    assert list(got.index) == list(want.index)
    for c in ('floor_area_Mm2', 'carbon_kt'):
        assert (got[c] == want[c]).all(), c


@pytest.mark.parametrize('name', ['REF', 'pathway-moderate', 'pathway-ambitious', 'TL'])
def test_bands_annual_reproduced_exactly(name):
    r = run(config_of(name, 'REF'))
    want = BANDS_ANNUAL[(BANDS_ANNUAL['run'] == name) & (BANDS_ANNUAL['scenario'] == 'REF')]
    got = exact(r.bands_annual, ['year', 'band', 'floor_area_Mm2', 'carbon_kt'])
    want = want.set_index(['year', 'band'])[['floor_area_Mm2', 'carbon_kt']]
    got = got.set_index(['year', 'band'])[['floor_area_Mm2', 'carbon_kt']]
    assert got.index.equals(want.index)
    assert (got.values == want.values).all()


def test_bands_add_up_to_carbon():
    r = run(RunConfig(preset='pathway', preset_level='ambitious'))
    assert abs(r.bands['carbon_kt'].sum() / r.metrics['carbon_kt'] - 1) < 1e-9


@pytest.mark.parametrize('setting', ['moderate', 'ambitious'])
def test_waterfall_equals_paper(setting):
    wf = C.waterfall(RunConfig(preset='pathway', preset_level=setting))
    want = WF[(WF['setting'] == setting) & (WF['step'] <= 10)].groupby('step')['total_carbon_kt'].first()
    got = exact(wf, ['step', 'carbon_kt']).set_index('step')['carbon_kt']
    assert list(got.index) == list(want.index)
    assert (got.values == want.values).all()


def test_waterfall_tl_equals_paper_tl_from_reference():
    wf = C.waterfall(RunConfig(preset='pathway', preset_level='tl'))
    want = WF_TL.groupby('step')['total_carbon_kt'].first()
    got = exact(wf, ['step', 'carbon_kt']).set_index('step')['carbon_kt']
    assert (got.values == want.values).all()


def test_waterfall_steps_add_up():
    cfg = RunConfig(levers={'L2': 'tl', 'L5': 0.3, 'L8': 'ambitious'}, replacement='HIGH')
    wf = C.waterfall(cfg)
    assert list(wf['step_id']) == ['none', 'L2', 'L5', 'L8']
    total = wf['carbon_kt'].iloc[0] - wf['carbon_kt'].iloc[-1]
    assert abs(wf['reduction_carbon_kt'].sum() - total) < 1e-9 * abs(total)
    assert wf['carbon_kt'].iloc[-1] == run(cfg).metrics['carbon_kt']


def test_single_lever_equals_lambda_runs():
    cfg = RunConfig(preset='S2', preset_level='ambitious')
    s = C.single_lever(cfg).set_index('lever')
    for L in ('L6', 'L7', 'L8'):
        assert s.loc[L, 'carbon_kt'] == run(RunConfig(levers={L: 'ambitious'})).metrics['carbon_kt']


@pytest.mark.parametrize('setting', ['moderate', 'ambitious', 'tl'])
def test_shapley_equals_paper(setting):
    sh = C.shapley(RunConfig(preset='pathway', preset_level=setting))
    want = SHAP[SHAP['game'] == f'levers_{setting}'].set_index(['metric', 'player'])
    got = exact(sh, ['metric', 'player', 'reduction', 'share_of_total']).set_index(['metric', 'player'])
    assert got.index.equals(want.index)
    assert (got['reduction'] == want['reduction']).all()
    assert (got['share_of_total'] == want['share_of_total']).all()


def test_shapley_run_count():
    assert C.shapley_run_count(RunConfig(levers={'L1': 'tl', 'L4': 0.5})) == 4
    assert C.shapley_run_count(RunConfig()) == 1
