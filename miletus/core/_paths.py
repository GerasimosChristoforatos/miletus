"""Miletus path locator for the copied paper core (Miletus addition, not paper code).

The paper modules located their data relative to their own file
(``<repo>/data`` for inputs, ``<repo>/outputs`` for results). In Miletus the
inputs live in a country pack (``packs/<pack>/data``) and the results that the
core needs as inputs (building factors, AESA annual series) live in
``precomputed/<pack>/``. Only the directory roots change; every file name and
every computation is unchanged.

Environment variables (read once at import):
  MILETUS_PACK         country pack name, default ``nz``
  MILETUS_OUTPUT_ROOT  where the core writes outputs (layout.OUT_FULL);
                       default ``precomputed/<pack>``
"""
import os

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
PACK = os.environ.get('MILETUS_PACK', 'nz')
PACK_DIR = os.path.join(REPO_ROOT, 'packs', PACK)
DATA_DIR = os.path.join(PACK_DIR, 'data')                       # paper: <repo>/data
OUTPUT_ROOT = os.environ.get('MILETUS_OUTPUT_ROOT',
                             os.path.join(REPO_ROOT, 'precomputed', PACK))  # paper: <repo>/outputs
