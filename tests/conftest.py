import os
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if REPO not in sys.path:
    sys.path.insert(0, REPO)
FIX = os.path.join(REPO, 'tests', 'fixtures', 'paper_v5.0.0')
