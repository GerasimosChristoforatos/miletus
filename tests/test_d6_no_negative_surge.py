"""Method rule D6 (docs/DECISIONS.md): L3 never raises replacement (no negative surge).

1. In every paper replacement path the surge (rate_unc - long-run residual) is >= 0 in every year, so the rule is
   inactive on every paper number; with it, l3_rates is bit-identical to the paper's expression for those paths at
   every L3 level (and the byte lock, tests/test_paper_lock.py, covers the published L3 runs).
2. With a negative surge, L3 leaves that year's rate unchanged at any level."""
import numpy as np
import pytest

import miletus.core  # noqa: F401
import levers as LV
import pathways as PW
from miletus import run as MR


def paper_l3(rate_demol, rate_unc, lr, d_demolition, w, d_surge):
    """The paper's expression (housing-carbon-pathways-nz v5.0.0 levers.l3_rates), kept here verbatim for the comparison."""
    return (float(rate_demol) * (1.0 - w * float(d_demolition)),
            float(lr) + (np.asarray(rate_unc, float) - lr) * (1.0 - w * float(d_surge)))


@pytest.mark.parametrize('scenario', ['LOW', 'REF', 'HIGH', 'VHIGH'])
def test_rule_inactive_on_paper_paths(scenario):
    key = MR._key(dict(PW.SCENARIOS[scenario][1]))
    ctx = MR._context(key, scenario)
    surge = np.asarray(ctx['rate_unc'], float) - ctx['long_run_residual']
    assert surge.min() >= 0.0
    w = LV.ramp_named(ctx['years'])
    p = MR._params()
    for level in ('moderate', 'ambitious', 'tl', 0.3):
        d = LV.native(p, 'L3', level, ctx['years'])
        new = LV.l3_rates(ctx['rate_demol'], ctx['rate_unc'], ctx['long_run_residual'], d['d_demolition'], w,
                          d['d_surge'])
        old = paper_l3(ctx['rate_demol'], ctx['rate_unc'], ctx['long_run_residual'], d['d_demolition'], w,
                       d['d_surge'])
        assert np.array_equal(new[0], old[0])
        assert np.array_equal(new[1], old[1])               # bit for bit


def test_negative_surge_left_unchanged():
    lr = 0.00059
    rate_unc = np.array([0.0002, 0.00059, 0.0010])          # below, at, above the long-run residual
    w = np.array([1.0, 1.0, 1.0])
    _, r = LV.l3_rates(0.00135, rate_unc, lr, 0.4, w, 0.4)
    assert r[0] == rate_unc[0]                              # negative surge: not raised
    assert r[1] == lr
    assert r[2] == pytest.approx(lr + (0.0010 - lr) * 0.6)  # positive surge: the paper's rule
