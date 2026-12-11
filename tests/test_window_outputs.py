"""Step 8 (D41): with a reporting window shorter than 2050, every result is for the window only.

* no CSV download holds a year after the window (the annual tables end at its last year, no column is named after a
  later year) and each states the window in its first line;
* no chart of the Results or Compare page draws a year after the window, and no title, legend, annotation or hover
  text names one;
* the window's results (window.results) are the paper's own definitions applied to the window's years: for 2050 the
  same formulas give the published metrics;
* lever contributions over the window: the waterfall steps add up to the window's no-lever minus all-lever carbon,
  and the exact Shapley split (paper's function) adds up to the same;
* the year the budget share is used up lies inside the window, or is None.
The browser click-through (docs/DECISIONS.md D41) checks the rendered pages the same way.
"""
import io
import json
import os
import re
import sys

import pandas as pd
import pytest

from miletus import contributions as C
from miletus import record as REC
from miletus import views as V
from miletus import window as W
from miletus.config import RunConfig
from miletus.record import settings
from miletus.run import run

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, 'app'))
import charts as CH  # noqa: E402

ENDS = (2030, 2035, 2040)
CONFIGS = {
    'published-reference': RunConfig(),
    'published-ambitious': RunConfig(preset='pathway', preset_level='ambitious'),
    'exploratory': RunConfig(levers={'L1': 'moderate', 'L4': 'tl', 'L8': 'ambitious'}, replacement='HIGH',
                             budget='user', user_budget_total_kt=6000.0),
}


def windowed(cfg, end):
    return RunConfig(**{**settings(cfg), 'window_end': end})


def later_years(text, end):
    """Years after the window named in a text (2031 ... 2050 for the 2030 window)."""
    return sorted({int(y) for y in re.findall(r'(?<!\d)(20[2-5]\d)(?!\d)', text) if end < int(y) <= 2050})


def fig_x(fig, tr):
    """The x values of a trace given in plotly's typed-array form: read from the figure object itself."""
    i = [t.get('uid') for t in json.loads(fig.to_json())['data']].index(tr.get('uid'))
    return [float(v) for v in fig.data[i].x]


def fig_years(fig):
    """(every numeric x value that is a year, every text of the figure) of a plotly figure."""
    d = json.loads(fig.to_json())               # plain JSON: numpy arrays become lists of numbers
    xs, texts = [], []
    for tr in d['data']:
        vals = tr.get('x') if tr.get('orientation') != 'h' else None     # horizontal bars: x is kt, not a year
        if isinstance(vals, dict):                 # plotly's typed-array encoding
            vals = fig_x(fig, tr)
        for v in (vals if vals is not None else []):
            if isinstance(v, (int, float)) and not isinstance(v, bool) and 2000 <= v <= 2100:
                xs.append(v)
        texts += [str(tr.get(k, '')) for k in ('name', 'hovertemplate')]
    lay = d['layout']
    dump = lambda o: json.dumps(o, ensure_ascii=False)          # an en dash stays a dash, not \u2013
    texts.append(dump(lay.get('title', {})))
    texts += [dump(a) for a in lay.get('annotations', [])]
    texts += [dump(lay.get(k, {}).get('title', {})) for k in lay if k.startswith(('xaxis', 'yaxis'))]
    return xs, ' '.join(texts)


# columns that hold the run's settings (e.g. ramp by2035): a setting, not a result for a year
SETTING_COLUMNS = ('ramp', 'overbuild_absorption', 'adoption', 'levers', 'levers_on', 'run', 'run_label')


@pytest.mark.parametrize('end', ENDS)
@pytest.mark.parametrize('key', list(CONFIGS))
def test_no_csv_holds_a_year_after_the_window(key, end):
    r = run(windowed(CONFIGS[key], end))
    for name, text in (('results', REC.results_csv(r)), ('annual', REC.annual_csv(r)), ('bands', REC.bands_csv(r))):
        first = text.split('\n', 1)[0]
        assert first.startswith('# Miletus NZ') and f'reporting window 2026-{end}' in first, name
        d = pd.read_csv(io.StringIO(text), comment='#')
        assert not later_years(' '.join(d.columns), end), (name, later_years(' '.join(d.columns), end))
        cells = ' '.join(str(v) for c in d.columns if not pd.api.types.is_numeric_dtype(d[c]) and c not in SETTING_COLUMNS for v in d[c])
        assert not later_years(cells, end), (name, later_years(cells, end))       # labels and text values too
        if 'year' in d.columns:
            assert d['year'].min() == 2026 and d['year'].max() == end, name
            assert len(d['year'].unique()) == end - 2025
    res = pd.read_csv(io.StringIO(REC.results_csv(r)), comment='#').iloc[0]
    assert not [c for c in res.index if c.startswith('committed')]          # committed after 2050: not in a window
    assert res['carbon_kt'] == pytest.approx(W.view(r)['carbon_kt'], rel=1e-15)


@pytest.mark.parametrize('end', ENDS)
@pytest.mark.parametrize('key', list(CONFIGS))
def test_no_chart_draws_or_names_a_year_after_the_window(key, end):
    r = run(windowed(CONFIGS[key], end))
    ref = run(windowed(RunConfig(), end))
    yrs = W.view(r)['years']
    a_band = r.uncertainty_annual
    figs = {
        'annual': CH.annual_carbon(r, 'AR', ref=ref, band=a_band, band_label='Uncertainty: the published Monte Carlo.'),
        'annual-user': CH.annual_carbon(r, 'user' if r.config.budget == 'user' else 'AtP', ref=ref),
        'cumulative': CH.cumulative(r),
        'bands': CH.bands_stacked(V.display_bands(W.in_window(r.bands_annual, end)), 'floor'),
        'stages': CH.stacked_annual(W.in_window(V.stage_annual(r), end), CH.stage_colours(), f'Stages, {yrs}'),
        'compare-annual': CH.compare_annual([('a', r), ('b', ref)], end),
        'compare-bands': CH.compare_cumulative_bands([('a', r), ('b', ref)], end),
    }
    if V.material_annual(r) is not None:
        figs['materials'] = CH.stacked_annual(W.in_window(V.material_annual(r), end), CH.material_colours(), yrs)
    if C.active_levers(r.config):
        wf = C.waterfall(r.config, end)
        figs['single'] = CH.single_lever(C.single_lever(r.config, end), yrs)
        figs['waterfall'] = CH.waterfall(wf, yrs)
        figs['compare-waterfalls'] = CH.compare_waterfalls(['a'], [wf], yrs)
    for name, fig in figs.items():
        xs, text = fig_years(fig)
        assert all(2026 <= x <= end for x in xs), (name, sorted(set(x for x in xs if x > end)))
        assert not later_years(text, end), (name, later_years(text, end))
        rng = fig.layout.xaxis.range                         # a year axis stops half a year after the window
        if xs and rng is not None:
            assert rng[1] <= end + 0.5 and fig.layout.xaxis.autorange is False, (name, rng)


@pytest.mark.parametrize('key', list(CONFIGS))
def test_window_formulas_give_the_published_metrics_for_2050(key):
    r = run(CONFIGS[key])
    x, m = W.from_annual(r, 2050), r.metrics
    assert set(x) <= set(m)
    for k, v in x.items():
        if k in W.TEXT_FIELDS:
            assert v == m[k]
        else:
            assert v == pytest.approx(m[k], rel=1e-12, abs=1e-9), k


@pytest.mark.parametrize('end', ENDS)
def test_window_results_are_the_window_only(end):
    r = run(windowed(CONFIGS['exploratory'], end))
    x = W.results(r)
    assert not later_years(' '.join(x), end)
    a = W.in_window(r.annual, end)
    assert x['carbon_kt'] == float(a['carbon_kt'].sum()) and x['floor_area_Mm2'] == float(a['floor_area_Mm2'].sum())
    assert x[f'stock_vacancy_{end}'] == float(a.loc[a['year'] == end, 'stock_vacancy'].iloc[0])
    for k in ('AR', 'AtP', 'user'):
        y = W.used_up_year(r, k, end)
        assert y is None or 2026 <= y <= end
        assert (y is not None) == (W.view(r)['LoE'][k] >= 1.0)       # used up inside the window iff LoE >= 1


@pytest.mark.parametrize('end', (2030, 2040))
def test_lever_contributions_over_the_window_add_up(end):
    cfg = windowed(RunConfig(levers={'L1': 'ambitious', 'L4': 'tl', 'L9': 'moderate'}), end)
    none = W.view(run(windowed(C.with_levers(cfg, {}), end)), end)['carbon_kt']
    all_ = W.view(run(cfg), end)['carbon_kt']
    wf = C.waterfall(cfg, end)
    assert wf['reduction_carbon_kt'].sum() == pytest.approx(none - all_, rel=1e-12)
    assert wf['carbon_kt'].iloc[0] == pytest.approx(none, rel=1e-15)
    sh = C.shapley(cfg, end=end)
    assert sh[sh['metric'] == 'carbon_kt']['reduction'].sum() == pytest.approx(none - all_, rel=1e-12)
    # the 2050 window is the published path, unchanged
    assert C.waterfall(cfg, 2050).equals(C.waterfall(cfg))


def test_band_booked_in_2050_is_zero_before_and_left_out_of_shorter_windows():
    r = run(RunConfig())
    late = r.bands_annual[r.bands_annual['band'].isin(W.BOOKED_IN_2050)]
    assert (late.loc[late['year'] < 2050, ['floor_area_Mm2', 'carbon_kt']] == 0).all().all()
    for end in (2030, 2035, 2040):
        d = W.window_bands(r.bands_annual, end)
        assert not d['band'].isin(W.BOOKED_IN_2050).any()
        whole = W.in_window(r.bands_annual, end)
        assert d['carbon_kt'].sum() == pytest.approx(whole['carbon_kt'].sum(), rel=1e-15)
        assert f'Maintenance (B2, B4), 2026–{end}' in set(d['band'])
    assert W.window_bands(r.bands_annual, 2050).equals(W.in_window(r.bands_annual, 2050))
