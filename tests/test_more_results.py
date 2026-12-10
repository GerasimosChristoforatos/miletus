"""More results (D30): the per-person, per-dwelling and per-m2 readings of a run, and the pack's reference values."""
import csv
import hashlib
import os

import pytest

from miletus import more_results as MR
from miletus.config import RunConfig
from miletus.run import run

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


@pytest.fixture(scope='module')
def ref():
    return run(RunConfig())


def test_per_m2_counts_a1a5_without_soil_or_maintenance(ref):
    a = ref.annual[(ref.annual.year >= 2026) & (ref.annual.year <= 2050)]
    p = MR.per_unit(ref, 2050)['period']
    area = a.floor_area_Mm2.sum() * 1e6
    assert p['a1a5_kg_per_m2'] == pytest.approx((a.a1a3_kt + a.a4a5_kt).sum() * 1e6 / area, rel=1e-12)
    assert p['a1a5_kg_per_m2'] < (a.upfront_kt.sum() * 1e6 / area)          # soil carbon left out
    assert p['a4a5_kg_per_m2'] == pytest.approx(a.a4a5_kt.sum() * 1e6 / area, rel=1e-12)


def test_per_person_and_per_dwelling_use_the_window(ref):
    a = ref.annual[(ref.annual.year >= 2026) & (ref.annual.year <= 2035)]
    u = MR.per_unit(ref, 2035)
    assert set(u['years']) == {2026, 2030, 2035}
    pop = (a.households * a.household_size).sum()
    assert u['period']['kg_per_person_year'] == pytest.approx(a.carbon_kt.sum() * 1e6 / pop, rel=1e-12)
    assert u['period']['t_upfront_per_dwelling'] == pytest.approx(a.upfront_kt.sum() * 1e3 / a.dwellings_built.sum(),
                                                                  rel=1e-12)


def test_reference_values_are_listed_with_their_hash_and_marked_to_verify():
    rows = MR.reference_values()
    assert {r['id'] for r in rows} >= {'LETI_2020_band_C', 'LETI_2030_band_A', 'DK_BR18_A4A5'}
    assert all(r['source'] and r['status'] for r in rows)
    dk = next(r for r in rows if r['id'] == 'DK_BR18_A4A5')
    assert MR.per_m2_reference(dk) == pytest.approx(75.0)
    src = {r['file']: r['sha256'] for r in csv.DictReader(open(os.path.join(REPO, 'packs', 'nz', 'sources.csv')))}
    data = open(MR.REFERENCE_FILE, 'rb').read()
    assert src['reference_values.csv'] == hashlib.sha256(data).hexdigest()


def test_reference_values_are_hidden_unless_switched_on():
    assert MR.reference_values_shown({}) is False
    assert MR.reference_values_shown({'MILETUS_REFERENCE_VALUES': 'off'}) is False
    assert MR.reference_values_shown({'MILETUS_REFERENCE_VALUES': 'on'}) is True
