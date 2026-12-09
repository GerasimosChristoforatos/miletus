"""Demand bands (RunResult.bands) and lever contributions (miletus/contributions.py) reproduce the paper's published
tables exactly: pathways/bands.csv, bands_annual.csv, waterfall.csv, waterfall_tl_from_reference.csv, shapley.csv."""
import os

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
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PAPER_SHAP = os.path.join(REPO, 'tests', 'fixtures', 'paper_v5.0.0', 'pathways', 'shapley.csv')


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


# ---- the precomputed Shapley split (scripts/build_shapley_nz.py) ----

def test_precomputed_shapley_file_equals_paper_and_manifest():
    import csv
    import hashlib
    path = os.path.join(REPO, 'precomputed', 'nz', 'data', 'pathways', 'shapley_presets.csv')
    text = open(path, newline='').read()
    want_lines = [x for x in open(PAPER_SHAP, newline='').read().replace('\r\n', '\n').split('\n')
                  if x.split(',', 1)[0] in ('game', 'levers_moderate', 'levers_ambitious', 'levers_tl')]
    assert text.rstrip('\n').split('\n') == want_lines           # byte for byte, line by line
    rows = {r['file']: r['sha256'] for r in csv.DictReader(open(os.path.join(REPO, 'precomputed', 'nz',
                                                                              'MANIFEST.csv')))}
    assert rows['data/pathways/shapley_presets.csv'] == hashlib.sha256(text.encode()).hexdigest()


@pytest.mark.parametrize('setting', ['moderate', 'ambitious', 'tl'])
@pytest.mark.parametrize('extra', [{}, {'budget': 'AtP'}])
def test_precomputed_shapley_served_for_the_presets(setting, extra):
    for cfg in (RunConfig(preset='pathway', preset_level=setting, **extra),
                RunConfig(levers={L: setting for L in C.LV.LEVERS}, **extra)):
        got = C.precomputed_shapley(cfg)
        want = SHAP[SHAP['game'] == f'levers_{setting}'].reset_index(drop=True)
        pd.testing.assert_frame_equal(got[list(want.columns)], want, check_exact=True)


@pytest.mark.parametrize('cfg', [
    RunConfig(),
    RunConfig(levers={'L1': 'ambitious'}),
    RunConfig(preset='S1', preset_level='ambitious'),
    RunConfig(levers={**{L: 'ambitious' for L in C.LV.LEVERS}, 'L4': 0.9}),
    RunConfig(preset='pathway', preset_level='ambitious', ramp='by2045'),
    RunConfig(preset='pathway', preset_level='ambitious', replacement='LOW'),
    RunConfig(preset='pathway', preset_level='moderate', completion_rate=0.9),
    RunConfig(preset='pathway', preset_level='tl', completion_lag_months=12),
    RunConfig(preset='pathway', preset_level='tl', decarbonisation=False),
    RunConfig(preset='pathway', preset_level='moderate',
              factor_multipliers={'Detached': {'A1-A3': 1.1, 'A4-A5': 1.0, 'B2,B4': 1.0}}),
])
def test_precomputed_shapley_only_for_the_presets_with_defaults(cfg):
    assert C.precomputed_shapley(cfg) is None
