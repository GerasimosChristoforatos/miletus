"""D15: the constant net replacement rate (a Miletus option, not in the paper).

It goes through the paper's own constant-rate code path (engine.replacement_path 'LOW'), so a constant rate equal to
the paper's Low rate must reproduce the Low runs exactly, and one equal to the 2018-2023 rate must reproduce High.
The rate is entered in % per year and converted by an exact decimal shift (RunConfig.constant_rate); the tests enter
the paper's rate as its decimal shifted by two places, which must give back the paper's rate bit for bit."""
import numpy as np
import pandas as pd
import pydantic
import pytest

import miletus.core  # noqa: F401
import boundaries as BD
import levers as LV
import pathways as PW
from miletus import run as MR
from miletus.config import RunConfig
from miletus.run import run

LABELS = ('run', 'scenario')


def exact_pct(rate):
    """The rate as a person would type it in %: its shortest decimal representation shifted by two places (text)."""
    from decimal import Decimal
    return str(Decimal(repr(rate)).scaleb(2))


def paper_rates():
    B = MR._state(MR._key(dict(PW.SCENARIOS['LOW'][1])))
    low = B['demolition_rate'] + B['unconsented_rate']          # projection.py: the LOW branch's argument
    assert np.array_equal(B['rate_path'], np.full(26, float(low)))
    Bh = MR._state(MR._key(dict(PW.SCENARIOS['HIGH'][1])))
    high = float(Bh['rate_path'][0])
    assert np.array_equal(Bh['rate_path'], np.full(26, high))
    return float(low), high


LOW_RATE, HIGH_RATE = paper_rates()


def same(a, b):
    """Every reported number of two results equal (labels excepted), and the annual tables equal."""
    for k, v in a.metrics.items():
        if k in LABELS:
            continue
        w = b.metrics[k]
        assert (pd.isna(v) and pd.isna(w)) or v == w, (k, v, w)
    x, y = a.annual.drop(columns=list(LABELS)), b.annual.drop(columns=list(LABELS))
    pd.testing.assert_frame_equal(x, y, check_exact=True)


@pytest.mark.parametrize('variant,rate', [('LOW', LOW_RATE), ('HIGH', HIGH_RATE)])
@pytest.mark.parametrize('levers', [dict(), dict(preset='pathway', preset_level='moderate'),
                                    dict(preset='pathway', preset_level='ambitious'),
                                    dict(preset='pathway', preset_level='tl'), dict(levers={'L3': 'tl'})])
def test_constant_rate_reproduces_paper_variant_exactly(variant, rate, levers):
    c = run(RunConfig(replacement='CONST', constant_rate_pct=exact_pct(rate), **levers))
    p = run(RunConfig(replacement=variant, **levers))
    same(c, p)


@pytest.mark.parametrize('rate', [LOW_RATE, HIGH_RATE, 0.001, 0.0005890598, 1e-5])
def test_percent_entry_converts_exactly(rate):
    assert RunConfig(replacement='CONST', constant_rate_pct=exact_pct(rate)).constant_rate() == rate


def test_rates_are_the_papers():
    assert LOW_RATE == pytest.approx(0.000589060, rel=1e-6)      # long-run 1991-2023 (MODEL_MAP section 5)
    assert HIGH_RATE == pytest.approx(0.0017333, rel=1e-4)       # 2018-2023


def test_carbon_rises_with_the_rate():
    c = [run(RunConfig(replacement='CONST', constant_rate_pct=str(x))).metrics['carbon_kt'] for x in (0, 0.05, 0.1, 0.2,
                                                                                                    0.5, 1.0)]
    assert all(a < b for a, b in zip(c, c[1:]))


@pytest.mark.parametrize('pct', [0.0, 0.02, 0.05, 0.1, 0.3, 1.0])
def test_l3_never_raises_replacement(pct):
    """D6 on the constant path: at every L3 level, every year's net replacement rate is <= the rate without L3
    (below the long-run rate the surge is negative and L3 leaves the rate unchanged)."""
    cfg = RunConfig(replacement='CONST', constant_rate_pct=pct)
    ctx = MR._context(MR._key(MR.projection_settings(cfg)), 'CONST')
    base = ctx['rate_demol'] + np.asarray(ctx['rate_unc'], float)
    for level in ('moderate', 'ambitious', 'tl', 0.25):
        fi, _ = LV.inputs(ctx, MR._params(), {'L3': level})
        rate = np.asarray(fi['rate_demol'], float) + np.asarray(fi['rate_unc'], float)
        assert np.all(rate <= base + 1e-18), (pct, level)
        r = run(RunConfig(replacement='CONST', constant_rate_pct=pct, levers={'L3': level}))
        assert r.metrics['carbon_kt'] <= run(cfg).metrics['carbon_kt']


def test_ar_budget_unaffected():
    """Replacement does not enter the AR base: the base impact of a constant-rate projection state is the Reference's
    (boundaries.window_base on the history), and the run keeps the Reference AR budget."""
    ref_B = MR._state(MR._key(dict(PW.SCENARIOS['REF'][1])))
    for pct in (0.0, 0.3, 1.0):
        cfg = RunConfig(replacement='CONST', constant_rate_pct=pct)
        B = MR._state(MR._key(MR.projection_settings(cfg)))
        assert BD.window_base(B, BD.AR_BASE_WINDOW)[0] == BD.window_base(ref_B, BD.AR_BASE_WINDOW)[0]
        r = run(cfg)
        assert r.flags['ar_budget_changed'] is False
        assert r.metrics['B_AR_kt'] == run().metrics['B_AR_kt']
        assert r.metrics['B_AtP_kt'] == run().metrics['B_AtP_kt']


@pytest.mark.parametrize('kwargs,message', [
    (dict(replacement='CONST'), 'needs constant_rate_pct'),
    (dict(constant_rate_pct=0.1), 'replacement is not CONST'),
    (dict(replacement='CONST', constant_rate_pct=1.5), 'less than or equal to 1'),
    (dict(replacement='CONST', constant_rate_pct=-0.1), 'greater than or equal to 0'),
])
def test_invalid_constant_rate_refused(kwargs, message):
    with pytest.raises(pydantic.ValidationError, match=message):
        RunConfig(**kwargs)
