"""λ <-> native units (decision R1): round trips for the one-number levers L2, L3, L6, L7, agreement with the paper's
levers.native and with the runs, and display values for the other six levers."""
import numpy as np
import pytest

from miletus import levers_native as LN
from miletus.config import RunConfig
from miletus.run import run

GRID = [0.0, 0.1, 0.25, 0.5, 0.73, 1.0]


@pytest.mark.parametrize('lever', sorted(LN.ONE_NUMBER))
def test_round_trip(lever):
    for lam in GRID:
        v = LN.native_value(lever, lam)
        assert LN.lam_from_native(lever, v) == pytest.approx(lam, abs=1e-14)
        assert LN.native_value(lever, LN.lam_from_native(lever, v)) == pytest.approx(v, rel=1e-14, abs=1e-16)


@pytest.mark.parametrize('lever', sorted(LN.ONE_NUMBER))
def test_named_levels(lever):
    t = LN.one_number_table()[lever]
    assert t['moderate'] == pytest.approx((t['reference'] + t['ambitious']) / 2, rel=1e-14)   # Moderate = midpoint
    assert LN.lam_from_native(lever, t['ambitious']) == 1.0 and LN.lam_from_native(lever, t['reference']) == 0.0


@pytest.mark.parametrize('lever', sorted(LN.ONE_NUMBER))
def test_native_entry_gives_the_same_run(lever):
    """A level entered in native units runs as its λ (λ stays the internal value)."""
    v = LN.native_value(lever, 0.3)
    a = run(RunConfig(levers={lever: LN.lam_from_native(lever, v)})).metrics['carbon_kt']
    b = run(RunConfig(levers={lever: 0.3})).metrics['carbon_kt']
    assert a == pytest.approx(b, rel=1e-12)


def test_paper_values():
    t = LN.one_number_table()
    assert t['L2']['ambitious'] == pytest.approx(0.0401325, rel=1e-6)   # Ambitious vacancy 4.01 %
    assert t['L3']['ambitious'] == 0.4 and t['L3']['tl'] == 1.0
    assert t['L6']['ambitious'] == 0.59 and t['L6']['tl'] == 0.8
    assert t['L7']['ambitious'] == 0.146


@pytest.mark.parametrize('lever,value', [('L2', 0.02), ('L2', 0.06), ('L3', 0.5), ('L6', 0.05), ('L7', -0.1)])
def test_outside_reference_ambitious_refused(lever, value):
    with pytest.raises(ValueError, match='Theoretical Limit'):
        LN.lam_from_native(lever, value)


@pytest.mark.parametrize('lever', LN.OTHER)
@pytest.mark.parametrize('level', ['reference', 'moderate', 'ambitious', 'tl', 0.3])
def test_display_values_for_other_levers(lever, level):
    d = LN.native_display(lever, level)
    assert d['parameter'] and d['values'] is not None

    def finite(x):
        if isinstance(x, dict):
            return all(finite(y) for y in x.values())
        return bool(np.all(np.isfinite(np.asarray(x, float))))
    assert finite(d['values'])


def test_one_number_lever_refused_for_other():
    with pytest.raises(ValueError, match='not a one-number lever'):
        LN.lam_from_native('L4', 0.1)
