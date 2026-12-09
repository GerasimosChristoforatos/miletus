"""Custom lever values typed in native units (app/mapping.py native_entry, miletus/levers_native.py).

The bug of Step 4: a typed value outside the allowed range was refused by a message, but Run then used the slider's
value (the Reference or another level). Now the typed value is part of the run's settings: out of range, the run is
refused (ValueError with the allowed range) whatever the slider shows; it is never replaced by another value.
"""
import os
import sys

import pandas as pd
import pytest

from miletus import levers_native as LN
from miletus.config import BLEND_LEVERS, RunConfig
from miletus.run import run

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'app'))
import mapping as M  # noqa: E402

ONE = sorted(LN.ONE_NUMBER)


def scale(L):
    return LN.ONE_NUMBER[L]['display_scale']


def end(L):
    """The far end of a lever's native entry: the Theoretical Limit for levers with a Reference-to-TL blend (D21),
    Ambitious for L2."""
    return 'tl' if L in BLEND_LEVERS else 'ambitious'


def custom_inputs(L, typed, slider):
    """Custom inputs; slider 0-1 (λ for L2, the share of the way to TL for the others, as % on the page)."""
    sid, val = (f'cs_{L}', 100 * slider) if L in BLEND_LEVERS else (f'lam_{L}', slider)
    return {**M.defaults(), f'lv_{L}': 'custom', sid: val, f'nat_{L}': typed}


def outside(L):
    """Values outside the allowed range, in display units: beyond each end, and the user's 7 % for L2."""
    lo, hi = sorted((LN.native_value(L, 'reference') * scale(L), LN.native_value(L, end(L)) * scale(L)))
    out = [lo - 0.5, hi + 0.5, lo - 50, hi + 50]
    return out + ([7.0] if L == 'L2' else [])


@pytest.mark.parametrize('L', ONE)
@pytest.mark.parametrize('slider', [0.0, 0.5, 1.0])
def test_out_of_range_entry_never_produces_a_run(L, slider):
    for v in outside(L):
        with pytest.raises(ValueError, match='outside the allowed range') as e:
            M.config_from_inputs(custom_inputs(L, v, slider))
        assert 'Reference' in str(e.value)          # the message names the allowed range and its ends


@pytest.mark.parametrize('typed', ['abc', '7,5'])
def test_entry_that_is_not_a_number_is_refused(typed):
    with pytest.raises(ValueError, match='not a number'):
        M.config_from_inputs(custom_inputs('L2', typed, 0.5))


def test_the_reported_case():
    """L2 Custom, 7 % typed: no run settings at all (before: the slider's value ran)."""
    with pytest.raises(ValueError, match='L2: 7 % of dwellings is outside the allowed range'):
        M.config_from_inputs(custom_inputs('L2', 7, 0.5))


@pytest.mark.parametrize('L', ONE)
def test_in_range_entry_is_exact_and_wins_over_the_slider(L):
    import levers as LV
    ref, far = LN.native_value(L, 'reference'), LN.native_value(L, end(L))
    typed = (ref + 0.3 * (far - ref)) * scale(L)
    kw = M.config_from_inputs(custom_inputs(L, typed, 0.9))
    x = kw['levers'][L]
    level = LV.Blend(x['tl_share']) if L in BLEND_LEVERS else x
    assert abs(LN.native_value(L, level) * scale(L) - typed) <= 1e-12 * max(1.0, abs(typed))


@pytest.mark.parametrize('L', ONE)
def test_displayed_ends_are_the_ends_exactly(L):
    """Typing an end as displayed (2 decimals) gives that end exactly: the Reference (no lever), Ambitious (L2) or
    the Theoretical Limit (the others; RunConfig then runs the level 'tl' itself)."""
    ref, far = LN.native_value(L, 'reference') * scale(L), LN.native_value(L, end(L)) * scale(L)
    assert L not in M.config_from_inputs(custom_inputs(L, round(ref, 2), 0.5))['levers']
    x = M.config_from_inputs(custom_inputs(L, round(far, 2), 0.5))['levers'][L]
    assert x == ({'tl_share': 1.0} if L in BLEND_LEVERS else 1.0)
    if L in BLEND_LEVERS:
        assert RunConfig(levers={L: x}).lever_levels() == {L: 'tl'}


def test_ambitious_typed_runs_the_ambitious_level():
    L = 'L2'
    kw = M.config_from_inputs(custom_inputs(L, round(LN.native_value(L, 'ambitious') * scale(L), 2), 0.0))
    a, b = run(RunConfig(**kw)), run(RunConfig(levers={L: 'ambitious'}))
    for k, v in a.metrics.items():                    # every number equal; only the labels name the level
        if not isinstance(v, str):
            assert v == b.metrics[k] or (v != v and b.metrics[k] != b.metrics[k]), k
    num = a.annual.select_dtypes('number').columns
    pd.testing.assert_frame_equal(a.annual[num], b.annual[num], check_exact=True)


def test_empty_entry_uses_the_slider():
    for empty in (None, '', '  '):
        assert M.config_from_inputs(custom_inputs('L2', empty, 0.25))['levers']['L2'] == 0.25
        assert M.config_from_inputs(custom_inputs('L3', empty, 0.25))['levers']['L3'] == {'tl_share': 0.25}
