"""Step 4c: your own carbon budget (a total spread evenly, or by year from a CSV / Excel file).

* LoE = the run's carbon 2026-2050 / your total; a file with the total spread evenly gives the same LoE;
* the file is checked (every year 2026-2050 once, numbers >= 0) with clear messages, never filled in;
* the run is exploratory, the file goes into the run record, the share link carries the budget;
* AR and AtP are unchanged.
"""
import base64
import io
import json

import pandas as pd
import pytest

from miletus import budget_file as BF
from miletus import record as REC
from miletus import share
from miletus import window as W
from miletus.config import RunConfig
from miletus.run import run

YEARS = list(range(2026, 2051))


def csv_bytes(values, years=YEARS):
    return ('year,budget_kt\n' + ''.join(f'{y},{v!r}\n' for y, v in zip(years, values))).encode()


@pytest.fixture(scope='module')
def ref():
    return run()


@pytest.mark.parametrize('total', [2500.0, 4426.63332205925, 31234.5])
def test_total_and_even_file_give_the_same_loe(total, ref):
    a = run(RunConfig(budget='user', user_budget_total_kt=total))
    b = run(RunConfig(budget='user', user_budget_kt=BF.parse(csv_bytes([total / 25] * 25), 'b.csv')))
    assert a.loe == ref.metrics['carbon_kt'] / total                           # the definition, exactly
    assert b.loe == pytest.approx(a.loe, rel=1e-14, abs=0)
    if total == 2500.0:                                                        # 100 a year: the sums are exact
        assert b.loe == a.loe
    for r in (a, b):
        assert r.metrics == ref.metrics                                        # AR, AtP and the run unchanged
        assert r.setting == 'exploratory' and any('own carbon budget' in w for w in r.setting_reasons)


def test_window_share_of_a_total():
    cfg = RunConfig(budget='user', user_budget_total_kt=2500.0)
    assert W.user_budget_window(cfg, 2050) == 2500.0
    assert W.user_budget_window(cfg, 2030) == 2500.0 * 5 / 25
    assert list(W.user_budget_annual(cfg)) == [100.0] * 25


def test_file_reading_csv_and_excel():
    vals = [float(100 + i) for i in range(25)]
    got = BF.parse(csv_bytes(vals), 'b.csv')
    assert list(got) == YEARS and list(got.values()) == vals
    buf = io.BytesIO()
    pd.DataFrame({'Year': YEARS[::-1], 'Budget_kt': vals[::-1]}).to_excel(buf, index=False)   # any order and case
    assert BF.parse(buf.getvalue(), 'b.xlsx') == got
    t = BF.template_csv()
    assert t.splitlines()[0] == 'year,budget_kt' and len(t.splitlines()) == 26


@pytest.mark.parametrize('data, name, msg', [
    (csv_bytes([1.0] * 24, YEARS[:-1]), 'b.csv', 'years missing: 2050'),
    (csv_bytes([1.0] * 26, YEARS + [2026]), 'b.csv', 'year 2026 appears twice'),
    (csv_bytes([1.0] * 24 + [-5.0]), 'b.csv', 'budget_kt for 2050 is negative'),
    (b'year,budget_kt\n' + b''.join(f'{y},abc\n'.encode() for y in YEARS), 'b.csv', 'is not a number'),
    (b'year,budget\n2026,1\n', 'b.csv', 'Column(s) missing: budget_kt'),
    (csv_bytes([1.0] * 25), 'b.pdf', 'Upload a .csv or .xlsx file'),
    (csv_bytes([0.0] * 25), 'b.csv', 'zero in every year'),
    (b'year,budget_kt\n2025,1\n', 'b.csv', 'year 2025 is outside 2026-2050'),
    (BF.template_csv().encode(), 'template.csv', 'is not a number'),
])
def test_file_errors_are_clear(data, name, msg):
    with pytest.raises(ValueError) as e:
        BF.parse(data, name)
    assert msg in str(e.value)


def test_record_and_link():
    data = csv_bytes([float(y - 2000) for y in YEARS])
    cfg = RunConfig(budget='user', user_budget_kt=BF.parse(data, 'mine.csv'))
    r = run(cfg)
    rec = json.loads(REC.run_record_json(r, BF.attachment(data, 'mine.csv')))
    f = rec['user_budget']['file']
    assert f['filename'] == 'mine.csv' and base64.b64decode(f['content_base64']) == data
    assert rec['user_budget']['LoE_user_2026_2050'] == r.loe
    assert RunConfig(**rec['settings']) == cfg                                 # the run can be repeated
    assert share.decode(share.encode(cfg)) == cfg
    tot = RunConfig(budget='user', user_budget_total_kt=3000.5)
    assert share.decode(share.encode(tot)) == tot


def test_a_budget_of_zero_in_the_window_gives_no_level_of_exceedance():
    """Step 4d stress test: an own budget that is zero in every year of the reporting window has no finite LoE; the
    view, the verdict and the run record say so (None / null), never infinity."""
    import json
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'app'))
    import content as T
    from miletus import record as REC
    from miletus import window as W
    from miletus.config import RunConfig
    from miletus.run import run
    kt = {y: (0.0 if y <= 2035 else 10.0) for y in range(2026, 2051)}
    r = run(RunConfig(budget='user', user_budget_kt=kt, window_end=2035))
    v = W.view(r)
    assert v['B_kt']['user'] == 0.0 and v['LoE']['user'] is None and r.loe is None
    assert 'is zero in this window' in T.verdict(r, 'user')
    json.loads(REC.run_record_json(r))                       # valid JSON (no Infinity)
    assert W.view(r, 2050)['LoE']['user'] > 0


def test_budget_share_used_up_year():
    """The year the carbon since 2026 reaches the whole 2026-2050 share (window.used_up_year, D29): the yearly budgets
    add up to the published 2026-2050 budget; the run within its AR budget (TL, LoE 0.94) never uses it up."""
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'app'))
    import content as T
    for key, ar in (('reference', 2029), ('tl', None)):
        r = run(T.scenario_config(key))
        assert abs(float(r.annual['B_AR_kt'].sum()) - r.metrics['B_AR_kt']) < 1e-6
        assert W.used_up_year(r, 'AR') == ar
        a = r.annual.set_index('year')
        if ar is not None:
            cum = a['carbon_kt'].cumsum()
            assert cum[ar] >= r.metrics['B_AR_kt'] > cum[ar - 1]
    assert W.used_up_year(run(RunConfig(budget='user', user_budget_total_kt=1e6)), 'user') is None
    assert W.used_up_year(run(RunConfig()), 'user') is None
