"""The paper model core (housing-carbon-pathways-nz v5.0.0, commit f8d21fb), see PROVENANCE.md.

The paper modules import each other by flat name (``import engine``), so this
package puts its own directory on ``sys.path``. Miletus always runs the paper's
``full`` profile (the published results); the light profile is a paper
development aid and is not used here.
"""
import os
import sys

_CORE = os.path.dirname(os.path.abspath(__file__))
for _p in (_CORE, os.path.join(_CORE, 'tools')):
    if _p not in sys.path:
        sys.path.insert(0, _p)

os.environ.setdefault('PATHWAY_PROFILE', 'full')
if os.environ['PATHWAY_PROFILE'] != 'full':
    raise RuntimeError("Miletus runs the paper's full profile only; unset PATHWAY_PROFILE or set it to 'full'.")
