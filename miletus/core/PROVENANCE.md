# Provenance of `miletus/core`

| | |
|---|---|
| Source repository | `GerasimosChristoforatos/housing-carbon-pathways-nz` |
| Source version | branch `release/model-v5.0.0`, commit `f8d21fb7b47f6e764067f0774b7be8b3b3a786ca` (`runprofile.MODEL_VERSION = '5.0.0'`), tag `model_v5.0.0` (points to that commit; checked 2026-12-10, D1). |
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
| 2026-12-09 | `projection.py`, `levers.py`, `pathways.py`, `engine.py`, `boundaries.py`, `Building_factors.py`, `household_headship.py` | 89 New Zealand settings read from `packs/nz/settings.toml` (`_pack.py`) instead of literals | none: `tests/test_pack.py` (same value and type), byte lock |
| 2026-12-09 | `levers.py` `l3_rates` | rule D6: L3 leaves a negative surge unchanged | none on paper paths (surge >= 0 everywhere; `tests/test_d6_no_negative_surge.py`, byte lock) |
| 2026-12-09 | `levers.py` (`a45_reference`, `a45_target`, `l9_parts`, `l9_delta`, `a45_path`, `inputs`, new `check_a45_path`), `pathways.py` `base_context` | decision S1-1: the run's own A4-A5 path (`a45_mode`) drives L9 and the stage split | none: 'resch' keeps the paper's expression (byte lock) |
| 2026-12-09 | `projection.py` | D15: `REPLACEMENT_VARIANT = 'CONST'` with `REPLACEMENT_CONST_RATE` calls the paper's `'LOW'` branch of `engine.replacement_path` with the user's rate | none: the paper variants take the unchanged line (byte lock) |
| 2026-12-09 | `levers.py` `ramp_named` | accepts `byYYYY` for any end year, built with the paper's `adoption_window` | none: by2030 / by2035 / by2045 unchanged |
| 2026-12-09 | `pathways_mc.py`, `mcstats.py` | copied later (Step 2, commit "Copy pathways_mc.py and mcstats.py unchanged ..."), then the three-line provenance header; no code change | none: the offline build reproduces the paper's published `pathways/montecarlo_*` files byte for byte (D16) |
| 2026-12-09 | `levers.py` (new `Blend`, `_mix`; `lam_of`, `active`, `native`, `l9_cut`, `inputs` L1 and L10, `label`) | D21: a custom level between the Reference and TL, Reference + s (TL − Reference) on the yearly inputs | none: only reached with a `Blend` level; s = 1 equals the TL run bit for bit (`tests/test_blend.py`), byte and λ-sweep locks |
| 2026-12-10 | `levers.py` `inputs` | D24: the L10 class terms (`corr`, as already applied) are also returned in `info['l10_corr']`, for the material split of a lever run | none: an extra output, no computation changed (byte and λ-sweep locks) |
| 2026-12-10 | every module's first line (provenance comment), `__init__.py` docstring | D27: the source repository was renamed on GitHub; the comment now names `GerasimosChristoforatos/housing-carbon-pathways-nz`. Branch, tag and commit are unchanged | none: comments only, no code |
| 2026-12-10 | every module's second line (provenance comment) | D1 closed: the comment cites tag `model_v5.0.0` instead of "to be cited as tag v5.0.0 once tagged" | none: comments only, no code |

Added by Miletus (not paper code): `__init__.py`, `_paths.py`, `_pack.py`, this file.
