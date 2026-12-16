"""Sufficiency/efficiency split (D45): the additive LMDI-I decomposition (Ang 2004) of the change in the window's
embodied carbon C = A x I between the Reference and a run, on the totals of the "Floor area and carbon intensity"
scatter. The two effects add up to the change exactly (no residual)."""
import math
import os
import sys

import pytest

from miletus import decomposition as D
from miletus import window as W
from miletus.config import LEVERS, RunConfig
from miletus.record import settings
from miletus.run import run

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'app'))
import charts as CH  # noqa: E402

PUBLISHED = {'Reference': RunConfig(), 'Moderate Pathway': RunConfig(preset='pathway', preset_level='moderate'),
             'Ambitious Pathway': RunConfig(preset='pathway', preset_level='ambitious'),
             'Theoretical Limit': RunConfig(levers={L: 'tl' for L in LEVERS})}
OTHERS = {'custom L3 50 % + L6 ambitious': RunConfig(levers={'L3': {'tl_share': 0.5}, 'L6': 'ambitious'}),
          'replacement High, no levers': RunConfig(replacement='HIGH')}


def _split(cfg, end=2050):
    r = run(RunConfig(**{**settings(cfg), 'window_end': end}))
    v, ref = W.view(r), W.view(run(RunConfig()), end)
    return v, ref, D.lmdi_views(ref, v)


@pytest.mark.parametrize('end', (2050, 2030))
@pytest.mark.parametrize('name', list(PUBLISHED) + list(OTHERS))
def test_the_two_effects_add_up_to_the_change_exactly(name, end):
    v, ref, d = _split({**PUBLISHED, **OTHERS}[name], end)
    change = v['carbon_kt'] - ref['carbon_kt']
    assert d['total'] == change
    if change == 0:
        assert d['area'] == d['intensity'] == 0 and d['share_area'] is None
    else:
        assert abs(d['area'] + d['intensity'] - change) <= 1e-9 * abs(change)
        assert abs(d['share_area'] + d['share_intensity'] - 1) <= 1e-9


def test_the_formula_is_the_one_stated():
    A0, C0, A1, C1 = 105.3, 25503.2, 80.1, 17209.4
    L = (C1 - C0) / (math.log(C1) - math.log(C0))
    d = D.lmdi(A0, C0, A1, C1)
    assert d['area'] == pytest.approx(L * math.log(A1 / A0), rel=1e-15)
    assert d['intensity'] == pytest.approx(L * math.log((C1 / A1) / (C0 / A0)), rel=1e-15)
    assert D.log_mean(7.0, 7.0) == 7.0                   # L = C_ref when C_run = C_ref
    assert D.log_mean(3.0, 5.0) == D.log_mean(5.0, 3.0)
    with pytest.raises(ValueError):
        D.lmdi(0.0, 1.0, 1.0, 1.0)
    with pytest.raises(ValueError):
        D.lmdi_views({'end': 2050, 'floor_area_Mm2': 1, 'carbon_kt': 1}, {'end': 2030, 'floor_area_Mm2': 1, 'carbon_kt': 1})


def test_an_improve_only_run_changes_no_floor_area_and_an_avoid_only_run_mostly_floor_area():
    # Improve (L9, L10) lowers carbon per m² only: the floor area is the Reference's, so all of the change is efficiency
    v, ref, imp = _split(RunConfig(preset='S3', preset_level='ambitious'))
    assert v['floor_area_Mm2'] == ref['floor_area_Mm2'] and imp['area'] == 0.0 and imp['intensity'] < 0
    # Avoid (L1-L5) builds less floor area; the carbon per m² can also move (the typology and footprint mix changes)
    _, _, avo = _split(RunConfig(preset='S1', preset_level='ambitious'))
    assert avo['area'] < 0 and abs(avo['area']) > abs(avo['intensity'])
    print(f"Avoid only (ambitious): sufficiency {avo['area']:.1f}, efficiency {avo['intensity']:.1f} kt CO2e; "
          f"Improve only (ambitious): sufficiency {imp['area']:.1f}, efficiency {imp['intensity']:.1f} kt CO2e")


def test_the_scatter_and_the_bars_use_the_same_totals_and_the_bars_show_the_split():
    v, ref, d = _split(PUBLISHED['Moderate Pathway'])
    pts = {tr.name: (tr.x[0], tr.y[0]) for tr in CH.where_it_sits(
        [('Reference', ref, '#969696'), ('This run', v, CH.INK)], CH._budget_styles(v['B_kt']), v['years']).data
        if tr.mode == 'markers'}
    for name, view in (('Reference', ref), ('This run', v)):
        assert pts[name][0] == view['floor_area_Mm2'] and pts[name][0] * pts[name][1] == pytest.approx(view['carbon_kt'],
                                                                                                    rel=1e-12)
    fig = CH.lmdi_bars([('This run', d)], v['years'])
    xs = {tr.name: tr.x[0] for tr in fig.data}
    assert xs == {'Less floor area (sufficiency)': -d['area'], 'Less carbon per m² (efficiency)': -d['intensity']}
    assert all(x > 0 for x in xs.values())                      # reductions are positive bars
    assert [a.text for a in fig.layout.annotations] == [lab for _, lab, _ in CH.DRIVERS]


def test_an_effect_that_adds_carbon_is_a_grey_increase():
    _, _, d = _split(OTHERS['replacement High, no levers'])
    assert d['area'] > 0                                          # more replacement: more floor area
    fig = CH.lmdi_bars([('This run', d)], '2026–2050')
    inc = [tr for tr in fig.data if tr.name == 'Increase in carbon']
    assert len(inc) == 1 and inc[0].marker.color == CH.INCREASE and inc[0].x[0] == -d['area']
    assert inc[0].text[0].startswith('+') and 'Increase' in inc[0].hovertext[0] and inc[0].showlegend


def test_compare_groups_one_bar_per_driver_for_each_run():
    items = [(n, _split(c)[2]) for n, c in list(PUBLISHED.items())[1:]]
    fig = CH.lmdi_bars(items, '2026–2050')
    for key, label, _ in CH.DRIVERS:
        tr = [t for t in fig.data if t.name == label]
        assert len(tr) == 1 and list(tr[0].y) == [n for n, _ in items]
        assert list(tr[0].x) == [-d[key] for _, d in items]


def test_compare_names_saved_reference_runs_in_a_note():
    import content as T
    assert T.lmdi_reference_runs(['Reference']) == ('The saved run \u201cReference\u201d is the Reference run, so there is no '
                                                    'change from the Reference to split.')
    assert T.lmdi_reference_runs(['A', 'B', 'C']).startswith('The saved runs \u201cA\u201d, \u201cB\u201d and \u201cC\u201d are')
