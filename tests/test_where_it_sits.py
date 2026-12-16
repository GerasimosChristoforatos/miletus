"""'Where this run sits' (Results and Compare, D42): floor area × carbon per m² is the window's headline total, and every
budget curve is the budget the other charts and the value boxes use."""
import os
import sys

import numpy as np
import pytest

from miletus import window as W
from miletus.config import RunConfig
from miletus.record import settings
from miletus.run import run

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'app'))
import charts as CH  # noqa: E402

CONFIGS = {
    'published-ambitious': RunConfig(preset='pathway', preset_level='ambitious'),
    'exploratory-own-budget': RunConfig(levers={'L1': 'moderate', 'L4': 'tl'}, replacement='HIGH', completion_rate=0.93,
                                        budget='user', user_budget_total_kt=6000.0),
}


def _fig(cfg, end):
    r = run(RunConfig(**{**settings(cfg), 'window_end': end}))
    v = W.view(r)
    ref = W.view(run(RunConfig()), end)
    fig = CH.where_it_sits([('Reference', ref, '#969696'), ('This run', v, CH.INK)], CH._budget_styles(v['B_kt']),
                           v['years'])
    return r, v, ref, fig


@pytest.mark.parametrize('end', (2030, 2035, 2040, 2050))
@pytest.mark.parametrize('key', list(CONFIGS))
def test_point_area_is_the_headline_total_and_curves_are_the_budgets(key, end):
    r, v, ref, fig = _fig(CONFIGS[key], end)
    pts = {tr.name: (tr.x[0], tr.y[0]) for tr in fig.data if tr.mode == 'markers'}
    for name, view in (('This run', v), ('Reference', ref)):
        x, y = pts[name]
        assert x == view['floor_area_Mm2']
        assert x * y == pytest.approx(view['carbon_kt'], rel=1e-9)          # the headline total of the window
    a = W.in_window(r.annual, end)
    assert pts['This run'][0] == pytest.approx(a['floor_area_Mm2'].sum(), rel=1e-12)
    assert v['carbon_kt'] == pytest.approx(a['carbon_kt'].sum(), rel=1e-12)
    if end == 2050:                                     # the model's own carbon per m2 metric
        assert pts['This run'][1] == pytest.approx(r.metrics['carbon_per_m2_kg'], rel=1e-12)
    curves = {tr.name: tr for tr in fig.data if tr.mode == 'lines'}
    expected = {'Budget, acquired rights': v['B_kt']['AR'], 'Budget, ability to pay': v['B_kt']['AtP']}
    if v['B_kt']['user'] is not None:
        expected['User-defined budget'] = v['B_kt']['user']
    assert set(curves) == set(expected)
    for name, b in expected.items():
        xs, ys = np.asarray(curves[name].x), np.asarray(curves[name].y)
        assert np.allclose(xs * ys, b, rtol=1e-12, atol=0)                   # every point on it uses exactly b
        assert curves[name].customdata[0] == b
    # the same budgets as the value boxes: LoE = carbon / budget
    assert v['carbon_kt'] / expected['Budget, acquired rights'] == pytest.approx(v['LoE']['AR'], rel=1e-12)
    assert v['carbon_kt'] / expected['Budget, ability to pay'] == pytest.approx(v['LoE']['AtP'], rel=1e-12)
    assert expected['Budget, acquired rights'] == pytest.approx(a['B_AR_kt'].sum(), rel=1e-12)


def test_compare_curves_one_per_distinct_budget():
    a, b = W.view(run(RunConfig(window_end=2035))), W.view(run(RunConfig(window_end=2035, completion_rate=0.93)))
    c = W.view(run(RunConfig(window_end=2035, preset='pathway', preset_level='moderate')))
    out = CH.compare_budgets(['a', 'b', 'c'], [a, b, c])
    ar = [x for x in out if x[0].startswith('Budget, acquired rights')]
    assert len(ar) == 2                                  # the completion rate changes the AR budget (D3)
    assert {x[1] for x in ar} == {a['B_kt']['AR'], b['B_kt']['AR']} and c['B_kt']['AR'] == a['B_kt']['AR']
    assert [x[0] for x in out if 'ability to pay' in x[0]] == ['Budget, ability to pay']
