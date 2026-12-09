# Provenance of `miletus/core`

| | |
|---|---|
| Source repository | `GerasimosChristoforatos/Pathway-Paper` |
| Source version | branch `release/model-v5.0.0`, commit `f8d21fb7b47f6e764067f0774b7be8b3b3a786ca` (`runprofile.MODEL_VERSION = '5.0.0'`). To be replaced by tag `v5.0.0` once the author tags it. |
| Licence | MIT, copyright notice in `LICENSE` (copied unchanged) |
| Copied on | 2026-12-09 |

The modules were first committed unchanged (Miletus commit
"Copy paper model core unchanged ..."), so `git diff <that commit> -- miletus/core`
shows every Miletus change. Each change is marked in the code with `# MILETUS:`.

## Changes made in Miletus

| Date | File | Change | Effect on numbers |
|---|---|---|---|
| 2026-12-09 | all copied `.py` files | three-line provenance header | none |
| 2026-12-09 | `projection.py`, `Building_factors.py`, `boundaries.py`, `household_headship.py`, `levers.py` | input data root `<repo>/data` → `packs/<pack>/data` (`_paths.py`) | none: same files, same names |
| 2026-12-09 | `layout.py` | output root `<repo>/outputs` → `precomputed/<pack>` (`_paths.py`) | none |

Added by Miletus (not paper code): `__init__.py`, `_paths.py`, this file.
