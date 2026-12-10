"""The paper's pathway Monte Carlo for any lever setting (miletus/mc.py, D20) and the Monte Carlo menu
(scripts/build_mc_menu.py, precomputed/nz/data/pathways/miletus_mc_*).

One simulation of the full 5,000 draws (about 80 s) serves every test here: the Reference, the Moderate and Ambitious
Pathways and TL must reproduce the paper's montecarlo_summary.csv / montecarlo_annual.csv exactly, and one Miletus
menu run must reproduce its precomputed band (exactly when computed on the same CPU level, else to 1e-12, D18).
"""
import csv
import hashlib
import json
import os
import sys

import numpy as np
import pandas as pd
import pytest

import miletus.core  # noqa: F401
import naming as N  # noqa: E402
from miletus import contributions, cpu, mc, menu_ext
from miletus.config import RunConfig, TowardTL
from miletus.run import run

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, 'scripts'))
import build_mc_menu as B  # noqa: E402

PRE = os.path.join(REPO, 'precomputed', 'nz')
PATHWAYS = os.path.join(PRE, 'data', 'pathways')
MENU_BUILT = os.path.exists(os.path.join(PATHWAYS, 'miletus_mc_summary.csv'))
PAPER = {'REF': RunConfig(), 'pathway_moderate': RunConfig(preset='pathway', preset_level='moderate'),
         'pathway_ambitious': RunConfig(preset='pathway', preset_level='ambitious'),
         'TL': RunConfig(preset='pathway', preset_level='tl')}
MENU_RUN = 'L2_ambitious_by2030'          # a Miletus menu run (one lever, cheap) checked against its stored band
COLS = ['mean', 'p5', 'p25', 'p50', 'p75', 'p95', 'probability_LoE_at_most_1']


def read(name):
    return pd.read_csv(os.path.join(PATHWAYS, name), float_precision='round_trip')


# A sample of the extended menu (D36), one run of each group, checked against the stored files.
# by2035.L1t.L3m was computed on a runner without AVX-512 (part ext-mc-15): checked to 1e-12 on an AVX-512 machine.
EXT_SAMPLE = ('by2035.L1m.L2t', 'by2035.L1t.L3m', 'by2035.L1a.L3t.L5m', 'by2035.L6m.L7a.L8t', 'by2035.L3s0.5',
              'by2035.L2x0.5')
EXT_DIR = os.path.join(PATHWAYS, 'menu_ext')
EXT_BUILT = os.path.exists(os.path.join(EXT_DIR, 'index.csv'))


@pytest.fixture(scope='module')
def sim():
    cfgs = dict(PAPER)
    cfgs[MENU_RUN] = dict(B.menu())[MENU_RUN]
    if EXT_BUILT:
        cfgs.update({k: menu_ext.parse(k) for k in EXT_SAMPLE})
    return mc.simulate({k: (c.lever_levels(), c.ramp_name()) for k, c in cfgs.items()})


# ---- which runs the method allows ----

@pytest.mark.parametrize('kwargs, ok', [
    ({}, True), (dict(levers={'L4': 0.37}), True), (dict(preset='S1', preset_level='tl', ramp=2041), True),
    (dict(budget='AtP'), True),
    (dict(replacement='HIGH'), False), (dict(replacement='CONST', constant_rate_pct='0.1'), False),
    (dict(completion_rate=0.95), False), (dict(completion_lag_months=12), False),
    (dict(decarbonisation=False), False),
    (dict(factor_multipliers={'Detached': {'A1-A3': 1.1, 'A4-A5': 1.1, 'B2,B4': 1.1}}), False),
])
def test_method_allows(kwargs, ok):
    allowed, why = mc.method_allows(RunConfig(**kwargs))
    assert allowed is ok and (why == '') is ok


def test_band_refused_where_the_method_does_not_allow_it():
    with pytest.raises(ValueError, match='completion rate'):
        mc.band(RunConfig(completion_rate=0.95))


def test_names():
    for k, c in PAPER.items():
        assert mc.mc_name(c) == k
    assert mc.mc_name(RunConfig(levers={'L2': 'ambitious'}, ramp='by2030')) == MENU_RUN


# ---- full Monte Carlo (n = 5,000) against the paper and the menu ----

@pytest.mark.parametrize('name', list(PAPER))
def test_full_mc_reproduces_the_papers_band_exactly(sim, name):
    S, A = read('montecarlo_summary.csv'), read('montecarlo_annual.csv')
    got = N.columns(pd.DataFrame(mc.summary_rows(name, sim[name])))
    want = S[(S['run'] == name) & S['quantity'].isin(mc.QUANTITIES)].reset_index(drop=True)
    assert list(got['quantity']) == list(want['quantity'])
    for c in COLS:
        assert np.array_equal(got[c].to_numpy(float), want[c].to_numpy(float), equal_nan=True), c
    ga = N.columns(pd.DataFrame(mc.annual_rows(name, sim[name])))
    assert ga.equals(A[A['run'] == name].reset_index(drop=True))


@pytest.mark.skipif(not MENU_BUILT, reason='the Monte Carlo menu is not built yet (.github/workflows/mc-menu.yml)')
def test_full_mc_reproduces_the_menu_band(sim):
    info = json.load(open(os.path.join(PATHWAYS, 'miletus_mc_menu.json')))
    same_cpu = info['runs'][MENU_RUN]['cpu_avx512'] == cpu.reference_capable()
    S, A = read('miletus_mc_summary.csv'), read('miletus_mc_annual.csv')
    got = N.columns(pd.DataFrame(mc.summary_rows(MENU_RUN, sim[MENU_RUN])))
    want = S[S['run'] == MENU_RUN].reset_index(drop=True)
    ga = N.columns(pd.DataFrame(mc.annual_rows(MENU_RUN, sim[MENU_RUN])))
    wa = A[A['run'] == MENU_RUN].reset_index(drop=True)
    for g, w in [(got[c], want[c]) for c in COLS] + [(ga.iloc[:, 2:], wa.iloc[:, 2:])]:
        g, w = np.asarray(g, float), np.asarray(w, float)
        if same_cpu:
            assert np.array_equal(g, w, equal_nan=True)
        else:
            np.testing.assert_allclose(g, w, rtol=B.TOL, atol=0)


# ---- the extended menu (D36) ----

def _ext(kind, group):
    return pd.read_csv(os.path.join(EXT_DIR, f'{kind}_{group}.csv.gz'), float_precision='round_trip')


@pytest.mark.skipif(not EXT_BUILT, reason='the extended menu is not built yet (.github/workflows/mc-menu-extended.yml)')
@pytest.mark.parametrize('k', EXT_SAMPLE)
def test_full_mc_reproduces_the_extended_menu_band(sim, k):
    info = B.ext_info(json.load(open(os.path.join(EXT_DIR, 'menu_ext.json'))))
    group = menu_ext.index()[k]
    groups = menu_ext.BASE_GROUPS if group in menu_ext.BASE_GROUPS else ('requested',)
    part = info['groups'][group]['parts'][B.ext_part_of(k, groups)]
    same_cpu = part['cpu_avx512'] == cpu.reference_capable()
    S, A = _ext('summary', group), _ext('annual', group)
    got = N.columns(pd.DataFrame(mc.summary_rows(k, sim[k])))
    want = S[S['run'] == k].reset_index(drop=True)
    assert len(want) and list(got['quantity']) == list(want['quantity'])
    ga = N.columns(pd.DataFrame(mc.annual_rows(k, sim[k])))
    wa = A[A['run'] == k].reset_index(drop=True)
    assert list(ga.columns) == list(wa.columns) and list(ga['year']) == list(wa['year'])
    for g, w in [(got[c], want[c]) for c in COLS] + [(ga.iloc[:, 2:], wa.iloc[:, 2:])]:
        g, w = np.asarray(g, float), np.asarray(w, float)
        if same_cpu:
            assert np.array_equal(g, w, equal_nan=True)
        else:
            np.testing.assert_allclose(g, w, rtol=B.TOL, atol=0)


@pytest.mark.skipif(not EXT_BUILT, reason='the extended menu is not built yet')
def test_extended_menu_covers_its_runs_and_manifest():
    info = B.ext_info(json.load(open(os.path.join(EXT_DIR, 'menu_ext.json'))))
    runs = menu_ext.runs()
    assert info['n_draws'] == 5000 and info['runs'] == len(runs) == len(menu_ext.index())
    assert {k: g for k, g, _ in runs} == menu_ext.index()
    for g in menu_ext.BASE_GROUPS:
        assert info['groups'][g]['workflow_run']
        assert set(_ext('summary', g)['run']) == {k for k, x, _ in runs if x == g}
    rows = {r['file']: r['sha256'] for r in csv.DictReader(open(os.path.join(PRE, 'MANIFEST.csv')))}
    for f in sorted(os.listdir(EXT_DIR)):
        with open(os.path.join(EXT_DIR, f), 'rb') as fh:
            assert rows[f'data/pathways/menu_ext/{f}'] == hashlib.sha256(fh.read()).hexdigest(), f


@pytest.mark.skipif(not EXT_BUILT, reason='the extended menu is not built yet')
def test_extended_menu_shapley_split_recomputed():
    k = 'by2035.L1m.L2t'
    want = _ext('shapley', 'pairs')
    want = want[want['run'] == k].drop(columns='run').reset_index(drop=True)
    got = contributions.shapley(menu_ext.parse(k))[list(want.columns)].reset_index(drop=True)
    assert list(got['metric']) == list(want['metric']) and list(got['player']) == list(want['player'])
    np.testing.assert_allclose(got[['reduction', 'share_of_total']].to_numpy(float),
                               want[['reduction', 'share_of_total']].to_numpy(float), rtol=B.TOL, atol=1e-9)


@pytest.mark.skipif(not EXT_BUILT, reason='the extended menu is not built yet')
@pytest.mark.parametrize('kwargs, source', [
    (dict(levers={'L1': 'moderate', 'L2': 'tl'}, ramp='by2035'), 'miletus_precomputed'),
    (dict(levers={'L4': TowardTL(tl_share=0.5)}), 'miletus_precomputed'),
    (dict(levers={'L2': 0.5}), 'miletus_precomputed'),                     # L2 on its λ scale
    (dict(levers={'L4': TowardTL(tl_share=0.26)}), 'none'),                # a custom value must match exactly
    (dict(levers={'L4': 0.5}), 'none'),                                    # λ on L4: not a menu value
    (dict(levers={'L1': 'moderate', 'L2': 'tl'}, ramp='by2030'), 'none'),  # extended runs are by 2035 only
    (dict(levers={'L1': 'moderate', 'L6': 'tl', 'L9': 'tl'}), 'none'),      # across strategy groups
    (dict(levers={'L1': 'moderate', 'L2': 'tl'}, completion_rate=0.95), 'none'),
])
def test_run_serves_the_extended_menu(kwargs, source):
    cfg = RunConfig(**kwargs)
    r = run(cfg)
    assert r.mc_band_source == source and (r.uncertainty is None) is (source == 'none')
    if source != 'none':
        assert list(r.uncertainty_annual['year']) == list(range(2026, 2051))
        if len(cfg.lever_levels()) > 1:
            assert not contributions.menu_shapley(cfg).empty


# ---- the menu files ----

@pytest.mark.skipif(not MENU_BUILT, reason='the Monte Carlo menu is not built yet')
def test_menu_covers_the_menu_and_records_its_source():
    info = json.load(open(os.path.join(PATHWAYS, 'miletus_mc_menu.json')))
    names = [n for n, _ in B.menu()]
    assert len(names) == 126 and set(info['runs']) == set(names)
    assert info['n_draws'] == 5000
    S = read('miletus_mc_summary.csv')
    assert set(S['run']) == set(names) - B.PAPER_MC                  # the paper's runs come from the paper's files
    for n, r in info['runs'].items():
        assert r['source'] == ('paper' if n in B.PAPER_MC else B.SOURCE)
        assert isinstance(r['cpu_avx512'], bool)
    for p in info['parts'].values():
        for chk in p['paper_check'].values():
            assert chk['max_rel_diff'] <= B.TOL and (chk['identical'] or not p['cpu_avx512'])
    sh = read('miletus_shapley_menu.csv')
    assert set(sh['game']) == set(info['shapley_runs'])
    assert set(sh['game']) == {n for n, c in B.menu() if len(c.lever_levels()) > 1} - B.PAPER_SHAPLEY


@pytest.mark.skipif(not MENU_BUILT, reason='the Monte Carlo menu is not built yet')
def test_menu_manifest():
    rows = {r['file']: r['sha256'] for r in csv.DictReader(open(os.path.join(PRE, 'MANIFEST.csv')))}
    for f in B.FILES:
        with open(os.path.join(PATHWAYS, f), 'rb') as fh:
            assert rows[f'data/pathways/{f}'] == hashlib.sha256(fh.read()).hexdigest()


@pytest.mark.skipif(not MENU_BUILT, reason='the Monte Carlo menu is not built yet')
@pytest.mark.parametrize('kwargs, source', [
    ({}, 'paper'), (dict(preset='pathway', preset_level='tl'), 'paper'),
    (dict(levers={'L2': 'ambitious'}, ramp='by2030'), 'miletus_precomputed'),
    (dict(preset='S3', preset_level='tl', ramp='by2045', budget='AtP'), 'miletus_precomputed'),
    (dict(levers={'L4': 'tl'}), 'miletus_precomputed'),
    (dict(levers={'L4': 0.5}), 'none'), (dict(levers={'L4': 'tl'}, ramp=2040), 'none'),
    (dict(levers={'L4': 'tl'}, completion_rate=0.95), 'none'),
])
def test_run_serves_the_menu(kwargs, source):
    r = run(RunConfig(**kwargs))
    assert r.mc_band_source == source
    assert (r.uncertainty is None) is (source == 'none')
    if source == 'paper':
        assert r.uncertainty == r.mc_band
    if source != 'none':
        assert list(r.uncertainty_annual['year']) == list(range(2026, 2051))


# ---- reporting windows (Step 4c): the window totals per draw ----

@pytest.mark.parametrize('name', list(PAPER))
def test_window_2050_is_the_published_band(sim, name):
    got = mc.window_band(sim[name]['windows'], 2050)
    want = mc.as_band(N.columns(pd.DataFrame(mc.summary_rows(name, sim[name]))))
    for q in mc.QUANTITIES:
        for c in COLS:
            assert got[q][c] == want[q][c] or (got[q][c] is None and want[q][c] is None), (q, c)
    w = sim[name]['windows'][2050]
    budgets = mc.setup()['budgets']                  # the saved per-draw budgets, as the Monte Carlo reads them
    assert np.array_equal(w['B_AR_kt'], budgets['B_AR_kt_2026_2050'].to_numpy(float))
    assert np.array_equal(w['B_AtP_kt'], budgets['B_AtP_kt_2026_2050'].to_numpy(float))


@pytest.mark.parametrize('end', [2030, 2035, 2040])
def test_shorter_windows_are_sums_of_the_draws(sim, end):
    d = sim['REF']
    w = d['windows'][end]
    yrs = np.asarray(mc.setup()['years'])
    cols = (yrs >= 2026) & (yrs <= end)
    np.testing.assert_allclose(w['carbon_kt'], d['annual'][:, cols].sum(axis=1) / mc.M6, rtol=1e-12, atol=0)
    assert (w['B_AR_kt'] < sim['REF']['windows'][2050]['B_AR_kt']).all()
    assert (w['carbon_kt'] < d['carbon_kt']).all()
    # the draw's window budget shares: the Reference draw at the median would give the deterministic shares; here the
    # median share lies near the deterministic one (the population spread is small in 2026-2030)
    det = run(RunConfig(window_end=end))
    from miletus import window as Wv
    v = Wv.view(det)
    share = np.median(w['B_AR_kt'] / sim['REF']['windows'][2050]['B_AR_kt'])
    assert share == pytest.approx(v['B_kt']['AR'] / det.metrics['B_AR_kt'], rel=2e-2)
    band = mc.window_band(d['windows'], end, user_budget_kt=1000.0)
    assert band['LoE_user']['p50'] == pytest.approx(band['carbon_kt']['p50'] / 1000.0, rel=1e-12)


def test_draws_key_ignores_the_reporting_options():
    a = RunConfig(preset='S1', preset_level='tl')
    b = RunConfig(preset='S1', preset_level='tl', window_end=2030, budget='user', user_budget_total_kt=5.0)
    assert mc.draws_key(a) == mc.draws_key(b)


# ---- the on-demand band is drawn as a precomputed one (Step 4c, section 6) ----

def test_on_demand_band_drawn_on_the_charts(sim):
    sys.path.insert(0, os.path.join(REPO, 'app'))
    import app as A
    import charts as CH
    import content as T
    cfg = RunConfig(levers={'L4': 'ambitious', 'L6': 'tl', 'L9': 'tl'}, window_end=2035)  # no precomputed band
    r = run(cfg)
    assert r.uncertainty is None
    name = 'pathway_moderate'                       # any simulated run's draws serve to check the drawing
    od = dict(summary=None, annual=N.columns(pd.DataFrame(mc.annual_rows(name, sim[name]))),
              windows=sim[name]['windows'])
    band, annual, src = A.select_band(r, cfg, od)
    assert src == 'on_demand' and band['carbon_kt']['p5'] < band['carbon_kt']['p95']
    fig = CH.annual_carbon(r, 'AR', band=annual, band_label=A.BAND_SOURCE_TEXT[src])
    assert sum(1 for t in fig.data if getattr(t, 'fill', None) == 'tonexty') == 2      # 5-95 % and 25-75 %
    bar = CH.cumulative(r, band)
    assert bar.data[0].error_y.array is not None                                      # the 90 % range
    assert 'of 5\u202f000 draws' in T.verdict(r, 'AR', band)
    # without the on-demand result: no summary band for the 2035 window, nothing drawn
    assert A.select_band(r, cfg, None)[2] == 'none'
    # a run with a precomputed band, 2035 window: the annual band stays, the summary needs the on-demand run
    p = run(RunConfig(preset='pathway', preset_level='moderate', window_end=2035))
    b, a, s = A.select_band(p, p.config, None)
    assert b is None and a is not None and s == 'precomputed_2050_only'
