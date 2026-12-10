"""One version for a release: the package, the newest CHANGELOG entry and CITATION.cff agree."""
import os
import re

import miletus

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def test_changelog_citation_and_package_agree():
    log = open(os.path.join(REPO, 'CHANGELOG.md'), encoding='utf-8').read()
    newest = re.search(r'^## (\d+\.\d+\.\d+)', log, re.M).group(1)
    cff = open(os.path.join(REPO, 'CITATION.cff'), encoding='utf-8').read()
    assert re.search(r'^version: (\S+)', cff, re.M).group(1) == newest == miletus.__version__
