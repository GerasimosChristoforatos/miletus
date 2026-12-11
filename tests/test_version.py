"""One version and one date for a release: the package, the newest CHANGELOG entry, CITATION.cff (what Zenodo archives)
and the release notes agree."""
import os
import re

import miletus

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _read(*p):
    return open(os.path.join(REPO, *p), encoding='utf-8').read()


def test_changelog_citation_and_package_agree():
    log = _read('CHANGELOG.md')
    newest = re.search(r'^## (\d+\.\d+\.\d+)', log, re.M).group(1)
    cff = _read('CITATION.cff')
    assert re.search(r'^version: (\S+)', cff, re.M).group(1) == newest == miletus.__version__


def test_release_date_agrees():
    v = miletus.__version__
    log_date = re.search(rf'^## {re.escape(v)} \((\d{{4}}-\d{{2}}-\d{{2}})\)$', _read('CHANGELOG.md'), re.M).group(1)
    cff_date = re.search(r'^date-released: (\S+)$', _read('CITATION.cff'), re.M).group(1)
    notes = _read('docs', 'release-notes', f'v{v}.md')
    assert notes.startswith(f'# Miletus NZ {v}\n')
    notes_date = re.search(r'^Released (\d{4}-\d{2}-\d{2})\.', notes, re.M).group(1)
    assert log_date == cff_date == notes_date


def test_whats_new_lists_every_version():
    """About, What's new: one line per version, every CHANGELOG version (and this one) listed once."""
    import sys
    sys.path.insert(0, os.path.join(REPO, 'app'))
    import content as T
    listed = [v for vs, _ in T.WHATS_NEW for v in vs]
    logged = re.findall(r'^## (\d+\.\d+\.\d+)', _read('CHANGELOG.md'), re.M)
    assert len(listed) == len(set(listed)) and set(logged) <= set(listed) and miletus.__version__ in listed
    assert all(t.endswith('.') and t.count('. ') == 0 for _, t in T.WHATS_NEW)      # one sentence each
