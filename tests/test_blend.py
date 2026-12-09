"""Custom level = Reference -> Theoretical Limit blend (D21): for every lever that can be blended, s = 0 reproduces the
Reference exactly and s = 1 reproduces that lever's TL single-lever run exactly (all numeric metrics and the whole
annual table, bit for bit); L2 cannot be blended (it keeps the Reference -> Ambitious λ); native entry round trips;
share links carry s; the on-demand uncertainty band accepts a blended run."""
import contextlib
import io

import numpy as np
import pandas as pd
import pytest

import miletus.core  # noqa: F401
import levers as LV
import pathways as PW
from miletus import levers_native as LN
from miletus import mc as MC
from miletus import share
from miletus.config import BLEND_LEVERS, RunConfig
from miletus.run import RunConfig as RC, _context, _key, _params, projection_settings, run


@pytest.fixture(scope='module')
def core():
    ctx = _context(_key(projection_settings(RC())), 'REF')
    p = _params()

    def go(levels):
        with contextlib.redirect_stdout(io.StringIO()):
            R = PW.run(ctx, p, levels, None)
            m = PW.metrics(ctx, R, 'x', 'x')
            a = pd.DataFrame(PW.annual_rows(ctx, R, 'x'))
        return m, a
    return go


def identical(x, y):
    (m1, a1), (m2, a2) = x, y
    num = [k for k in m1 if isinstance(m1[k], (int, float)) and not isinstance(m1[k], bool)]
    same_m = all(m1[k] == m2[k] or (m1[k] != m1[k] and m2[k] != m2[k]) for k in num)
    n = a1.select_dtypes('number').columns
    return same_m and list(n) == list(a2.select_dtypes('number').columns) and a1[n].equals(a2[n])


def test_blend_levers():
    assert set(BLEND_LEVERS) == set(LV.LEVERS) - {'L2'}


@pytest.mark.parametrize('lever', BLEND_LEVERS)
def test_s1_is_the_tl_single_lever_run(core, lever):
    assert identical(core({lever: LV.Blend(1.0)}), core({lever: 'tl'}))


@pytest.mark.parametrize('lever', BLEND_LEVERS)
def test_s0_is_the_reference(core, lever):
    assert identical(core({lever: LV.Blend(0.0)}), core({}))


@pytest.mark.parametrize('lever', BLEND_LEVERS)
def test_ends_through_runconfig(lever):
    assert RunConfig(levers={lever: {'tl_share': 0.0}}).lever_levels() == {}
    assert RunConfig(levers={lever: {'tl_share': 1.0}}).lever_levels() == {lever: 'tl'}


@pytest.mark.parametrize('lever', BLEND_LEVERS)
def test_between_is_between(lever):
    """A blend's carbon lies between the Reference and that lever's TL run (except L6 near s = 0, see D21)."""
    ref = run(RunConfig()).metrics['carbon_kt']
    tl = run(RunConfig(levers={lever: 'tl'})).metrics['carbon_kt']
    mid = run(RunConfig(levers={lever: {'tl_share': 0.5}})).metrics['carbon_kt']
    assert min(ref, tl) - 1e-6 <= mid <= max(ref, tl) + 1e-6


def test_l2_cannot_be_blended():
    with pytest.raises(ValueError):
        RunConfig(levers={'L2': {'tl_share': 0.5}})


@pytest.mark.parametrize('lever', ['L3', 'L6', 'L7'])
def test_native_round_trip_s(lever):
    for s in (0.0, 0.1, 0.25, 0.5, 0.73, 1.0):
        v = LN.native_value(lever, LV.Blend(s) if 0 < s < 1 else ('reference' if s == 0 else 'tl'))
        assert LN.s_from_native(lever, v) == pytest.approx(s, abs=1e-12)


def test_native_round_trip_l2_lambda():
    for lam in (0.0, 0.1, 0.5, 0.73, 1.0):
        assert LN.lam_from_native('L2', LN.native_value('L2', lam)) == pytest.approx(lam, abs=1e-14)


@pytest.mark.parametrize('lever', ['L3', 'L6', 'L7'])
def test_native_out_of_range_refused(lever):
    ref, tl = LN.native_value(lever, 'reference'), LN.native_value(lever, 'tl')
    for v in (ref + 0.5 * (ref - tl), tl + 0.5 * (tl - ref)):
        with pytest.raises(ValueError):
            LN.s_from_native(lever, v)


def test_share_link_carries_s():
    cfg = RunConfig(levers={'L3': {'tl_share': 0.37}, 'L10': {'tl_share': 0.8}, 'L2': 0.25})
    back = share.decode(share.encode(cfg))
    assert back == cfg
    assert back.levers['L3'].tl_share == 0.37


def test_uncertainty_band_allowed_for_a_blend():
    assert MC.method_allows(RunConfig(levers={'L3': {'tl_share': 0.25}, 'L10': {'tl_share': 0.5}})) == (True, '')


@pytest.mark.parametrize('lever', BLEND_LEVERS)
def test_continuous_at_s0(core, lever):
    """s -> 0 approaches the Reference. L6 is the documented exception, inherited from the paper's own λ: a tiny L6
    level already acts in the years whose own replacement share is below the Reference share (levers.native, L6);
    a tiny blend gives exactly what the paper's tiny λ gives (D21)."""
    ref = core({})[0]['carbon_kt']
    tiny = core({lever: LV.Blend(1e-9)})[0]['carbon_kt']
    if lever == 'L6':
        assert tiny == pytest.approx(core({lever: 1e-9})[0]['carbon_kt'], rel=1e-9)
        assert abs(tiny - ref) > 1.0
    else:
        assert tiny == pytest.approx(ref, rel=1e-6)


def test_runconfig_accepts_the_core_level_and_contributions_run():
    """lever_levels() gives the core's Blend; a RunConfig rebuilt from it (as the contributions do) is the same."""
    from miletus import contributions as C
    cfg = RunConfig(levers={'L1': {'tl_share': 0.5}, 'L3': {'tl_share': 0.4}})
    assert C.with_levers(cfg, cfg.lever_levels()) == cfg
    one = C.single_lever(cfg)
    assert list(one['lever']) == ['L1', 'L3']
    w = C.waterfall(cfg)
    assert w['reduction_carbon_kt'].sum() == pytest.approx(w['carbon_kt'].iloc[0] - w['carbon_kt'].iloc[-1], rel=1e-12)
