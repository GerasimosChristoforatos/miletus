"""Step 4 app content: the ready-made runs give the paper's runs; the stage and material splits add up
to the run's carbon; the verdict sentence states the run's own numbers; the share link restores the controls."""
import importlib.util
import os
import sys

import numpy as np
import pytest

import paper
from miletus import views as V
from miletus.config import LEVERS, RunConfig
from miletus.run import run

import levers as LV

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
APP_DIR = os.path.join(REPO, 'app')
sys.path.insert(0, APP_DIR)
import content as T  # noqa: E402
import mapping as M  # noqa: E402

RUNS = paper.read('pathways/runs.csv')


def app_module():
    spec = importlib.util.spec_from_file_location('miletus_app_c', os.path.join(APP_DIR, 'app.py'))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def check_paper(r, name):
    row = RUNS[(RUNS['run'] == name) & (RUNS['scenario'] == 'REF')].iloc[0]
    cols = [c for c in RUNS.columns if c in r.metrics]
    assert len(cols) >= 40
    assert paper.differences(row, r.metrics, cols) == []


@pytest.mark.parametrize('key,name', [('p_ref', 'REF'), ('p_mod', 'pathway-moderate'),
                                      ('p_amb', 'pathway-ambitious'), ('p_tl', 'TL')])
def test_ready_made_buttons_give_the_paper_run(key, name):
    """The four Published Scenarios buttons (Step 4d: every setting reset to the scenario) give the paper's runs."""
    r = run(T.scenario_config(app_module().READY[key]))
    assert r.run_label == name
    check_paper(r, name)
    assert r.mc_band_source in ('paper', 'miletus_precomputed', 'none')


@pytest.mark.parametrize('levels,name', [({}, 'REF'), (LV.pathway_levers(LV.PATHWAY, 'moderate'), 'pathway-moderate'),
                                         (LV.pathway_levers(LV.PATHWAY, 'ambitious'), 'pathway-ambitious'),
                                         ({L: 'tl' for L in LEVERS}, 'TL'),
                                         (LV.pathway_levers('S1', 'moderate'), 'S1-moderate'), ({'L6': 'moderate'}, 'L6-moderate')])
def test_ready_made_runs_through_the_controls_give_the_paper_run(levels, name):
    """A ready-made run sets the controls (inputs_from_config) and runs; the controls read back give the same run."""
    cfg = RunConfig(levers=levels)
    vals, lam = M.inputs_from_config(cfg)
    back = RunConfig(**M.config_from_inputs({**M.defaults(), **vals}, lam))
    r = run(back)
    assert r.run_label == name
    check_paper(r, name)


@pytest.mark.parametrize('cfg', [RunConfig(), RunConfig(levers={L: 'tl' for L in LEVERS}),
                                 RunConfig(replacement='HIGH', ramp='by2045')], ids=['REF', 'TL', 'HIGH'])
def test_stages_add_up(cfg):
    r = run(cfg)
    s = V.stage_annual(r)
    tot = s.drop(columns='year').sum(axis=1).to_numpy()
    np.testing.assert_allclose(tot, r.annual['carbon_kt'].to_numpy()[-len(tot):], rtol=1e-9)


def test_materials_add_up_and_not_for_l8():
    r = run(RunConfig())
    m = V.material_annual(r)
    assert m is not None
    tot = m.drop(columns='year').sum(axis=1).to_numpy()
    np.testing.assert_allclose(tot, r.annual['carbon_kt'].to_numpy()[-len(tot):], rtol=1e-9)
    # Step 4c (D24): lever runs and multiplier runs are split too (tests/test_materials.py); L8 runs are not
    assert V.material_annual(run(RunConfig(levers={'L2': 'ambitious'}))) is not None
    assert V.material_annual(run(RunConfig(factor_multipliers={'Detached': {'A1-A3': 1.1}}))) is not None
    assert V.material_annual(run(RunConfig(levers={'L8': 'moderate'}))) is None


def test_verdict_states_the_run_numbers():
    r = run(RunConfig(levers=LV.pathway_levers(LV.PATHWAY, 'ambitious')))
    m = r.metrics
    s = T.verdict(r, 'AR', r.mc_band)
    assert s.startswith('This pathway emits')
    assert f'{m["carbon_kt"]:,.0f} kt'.replace(',', '\u202f') in s and f'{m["LoE_AR"]:.1f} times' in s
    assert f'{100 * m["remaining_reduction_AR"]:.0f} %' in s and '5\u202f000 draws' in s
    a = T.verdict(r, 'AtP')
    assert 'ability-to-pay' in a and f'{m["LoE_AtP"]:.1f} times' in a and 'draws' not in a


def test_verdict_within_budget():
    r = run(RunConfig(levers={L: 'tl' for L in LEVERS}))
    assert r.metrics['LoE_AR'] <= 1
    s = T.verdict(r, 'AR')
    assert s.startswith('The Theoretical Limit emits') and 'within the budget' in s and 'to spare' in s


@pytest.mark.parametrize('key,value', [('completion_lag_months', 2.5), ('completion_lag_months', None),
                                       ('completion_rate', None), ('completion_rate', float('nan')),
                                       (M.mult_id('Detached', 'A1-A3'), None)])
def test_a_page_entry_is_refused_never_rounded_or_filled_in(key, value):
    """Step 4d stress test: an empty, non-finite or (for months and years) fractional entry is refused with a
    message naming the field; it is never truncated (2.5 months -> 2) or replaced."""
    with pytest.raises(ValueError, match='enter a'):
        M.config_from_inputs({**M.defaults(), key: value})


def test_saved_run_names_stay_unique_and_short():
    """Compare renames and removes a saved run by its name: two saved runs must never share one."""
    A = app_module()
    taken = ['Reference', 'Reference (2)', 'Reference (3)']
    assert A.unique_name('Moderate Pathway', taken) == 'Moderate Pathway'
    assert A.unique_name('Reference', taken) == 'Reference (4)'
    long = 'x' * 40
    got = A.unique_name(long, [long])
    assert got != long and len(got) <= 40 and got.endswith(' (2)')


def test_the_public_app_shows_no_python_error_text():
    A = app_module()
    assert A.app.sanitize_errors is True
    assert 'Traceback' not in A.app.sanitize_error_msg and A.app.sanitize_error_msg


def test_displayed_numbers_use_a_thin_space_and_csv_keeps_plain_numbers():
    import schema as S
    from miletus import record as REC
    assert S.tnum(25502.821) == '25\u202f503' and S.tnum(1234.5, 2) == '1\u202f234.50' and S.tnum(950) == '950'
    r = run(RunConfig())
    assert '25\u202f503 kt' in T.verdict(r, 'AR', None)
    csv = REC.results_csv(r)
    assert '\u202f' not in csv
