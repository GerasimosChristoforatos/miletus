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
from miletus import cpu, mc
from miletus.config import RunConfig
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


@pytest.fixture(scope='module')
def sim():
    cfgs = dict(PAPER)
    cfgs[MENU_RUN] = dict(B.menu())[MENU_RUN]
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
