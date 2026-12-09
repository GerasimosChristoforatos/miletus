"""Step 4b page text: the material message, neutral wording (no "paper" on the pages; provenance stays in the run
record and the CSV), the validated / exploratory labels."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'app'))
import content as T  # noqa: E402


def test_material_message():
    assert T.MATERIAL_UNAVAILABLE == ('Material breakdown is available for runs without levers or carbon-factor '
                                      'changes. For other runs, see carbon by life-cycle stage.')


def test_setting_labels():
    assert T.SETTING_LABEL == {
        'validated': 'Validated setting (matches the published reference analysis)',
        'exploratory': 'Exploratory setting (outside the tested range / Miletus option)'}
