"""Shareable links (miletus/share.py): a link holds a run's settings exactly; opening it gives the same RunConfig and
therefore the same run. The constant replacement rate travels as the text typed, so no digit is lost (D17)."""
import pytest

from miletus import share as SH
from miletus.config import LEVERS, RunConfig
from miletus.record import settings
from miletus.run import run
from test_constant_rate import LOW_RATE, exact_pct, same

import levers as LV

CASES = [
    RunConfig(),
    RunConfig(levers={'L2': 'ambitious'}),
    RunConfig(levers=LV.pathway_levers(LV.PATHWAY, 'ambitious')),
    RunConfig(levers={L: 'tl' for L in LEVERS}),
    RunConfig(levers={'L2': 0.123456789012345, 'L9': 1.0}, ramp='by2045'),
    RunConfig(replacement='CONST', constant_rate_pct=f' {exact_pct(LOW_RATE)} '),
    RunConfig(completion_rate=0.9, completion_lag_months=9, decarbonisation=False, budget='AtP'),
    RunConfig(ramp=2040, factor_multipliers={'Detached': {'A1-A3': 1.1}}),
]


@pytest.mark.parametrize('cfg', CASES, ids=range(len(CASES)))
def test_round_trip_exact(cfg):
    back = SH.decode(SH.encode(cfg))
    assert back == cfg
    assert settings(back) == settings(cfg)
    assert SH.encode(back) == SH.encode(cfg)


def test_constant_rate_kept_as_text():
    """The link holds the rate as decimal text (never a float), and it comes back as the same exact Decimal."""
    import base64
    import json
    from decimal import Decimal
    cfg = RunConfig(replacement='CONST', constant_rate_pct=f' {exact_pct(LOW_RATE)} ')
    link = SH.encode(cfg)
    body = link[1:]
    d = json.loads(base64.urlsafe_b64decode(body + '=' * (-len(body) % 4)))
    assert isinstance(d['constant_rate_pct'], str)
    assert Decimal(d['constant_rate_pct']) == Decimal(exact_pct(LOW_RATE))
    assert SH.decode(link).constant_rate_pct == cfg.constant_rate_pct


@pytest.mark.parametrize('cfg', [CASES[1], CASES[5]], ids=['L2', 'CONST'])
def test_link_reproduces_the_run(cfg):
    same(run(SH.decode(SH.encode(cfg))), run(cfg))


def test_default_link_is_short():
    assert SH.encode(RunConfig()) == '1e30'           # '{}' encoded: the Reference holds nothing


@pytest.mark.parametrize('bad', ['', '2abc', '1!!!!', '1' + 'W10'])   # empty; other version; not base64; a list
def test_bad_links_refused(bad):
    with pytest.raises(Exception):
        SH.decode(bad)


def test_link_values_are_checked_again():
    import base64
    import json
    raw = json.dumps({'completion_rate': 5}).encode()
    with pytest.raises(Exception):
        SH.decode('1' + base64.urlsafe_b64encode(raw).decode().rstrip('='))
