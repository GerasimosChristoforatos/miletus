"""Step 4c: the reporting window 2026-end (miletus/window.py).

* the 2050 window reproduces every published number of the run (carbon, floor area, dwellings, both budgets, both
  LoE, the remaining reductions, committed emissions) for the presets;
* a shorter window equals the sum of the annual values (carbon, budgets, floor area), LoE = carbon / budget, and has
  no committed emissions;
* the window is a reporting option: the run itself does not change.
"""
import pytest

from miletus import share
from miletus import window as W
from miletus.config import RunConfig
from miletus.run import run

PRESETS = [RunConfig()] + [RunConfig(preset=p, preset_level=s) for p in ('S1', 'S2', 'S3', 'pathway')
                           for s in ('moderate', 'ambitious', 'tl')]


@pytest.mark.parametrize('cfg', PRESETS, ids=lambda c: f'{c.preset}-{c.preset_level}')
def test_2050_window_is_published(cfg):
    r = run(cfg)
    v = W.view(r)
    m = r.metrics
    assert v['end'] == 2050 and v['committed'] == (m['committed_lower_kt'], m['committed_upper_kt'])
    for k in ('carbon_kt', 'floor_area_Mm2', 'dwellings_built'):
        assert v[k] == m[k]
    for b in ('AR', 'AtP'):
        assert v['B_kt'][b] == m[f'B_{b}_kt'] and v['LoE'][b] == m[f'LoE_{b}']
        assert v['remaining_reduction'][b] == m[f'remaining_reduction_{b}']
    assert r.loe == m['LoE_AR']


@pytest.mark.parametrize('end', [2030, 2035, 2040])
@pytest.mark.parametrize('cfg', [RunConfig(), RunConfig(preset='pathway', preset_level='ambitious'),
                                 RunConfig(levers={'L4': 'tl'}, budget='AtP')])
def test_shorter_window_is_the_sum_of_the_years(cfg, end):
    from miletus.record import settings
    r = run(RunConfig(**{**settings(cfg), 'window_end': end}))
    v = W.view(r)
    a = r.annual[(r.annual['year'] >= 2026) & (r.annual['year'] <= end)]
    assert len(a) == end - 2025
    assert v['carbon_kt'] == float(a['carbon_kt'].sum()) and v['floor_area_Mm2'] == float(a['floor_area_Mm2'].sum())
    for b in ('AR', 'AtP'):
        assert v['B_kt'][b] == float(a[f'B_{b}_kt'].sum())
        assert v['LoE'][b] == v['carbon_kt'] / v['B_kt'][b]
    assert v['committed'] is None
    assert r.metrics == run(cfg).metrics                     # a reporting option: the run is the same
    assert r.loe == v['loe']


def test_window_with_your_budget_and_link():
    cfg = RunConfig(budget='user', user_budget_total_kt=2500.0, window_end=2035)
    r = run(cfg)
    v = W.view(r)
    assert v['B_kt']['user'] == 2500.0 * 10 / 25 and r.loe == v['carbon_kt'] / v['B_kt']['user']
    assert share.decode(share.encode(cfg)) == cfg
    assert 'window_end' not in share.decode(share.encode(RunConfig(preset='pathway'))).model_fields_set
