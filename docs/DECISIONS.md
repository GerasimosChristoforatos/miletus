# Decisions

One line per decision, dated. "Method rule" marks a rule Miletus adds to the paper's method.

| date | id | decision |
|---|---|---|
| 2026-12-09 | D1 | Paper source is v5.0.0, commit f8d21fb (branch release/model-v5.0.0); cite the hash until the author tags v5.0.0, then the tag. |
| 2026-12-09 | D2 | Copy the paper modules into `miletus/core/` unchanged first, then change them in marked steps (`# MILETUS:`), each checked by the byte lock. |
| 2026-12-09 | D3 | AR budget follows the paper's shared-parameter rule (`boundaries.AR_BASE_RULE`): completion rate, completion lag and carbon-factor level recompute the AR base; replacement, decarbonisation, levers and ramp keep the Reference base. Every result says whether the AR budget differs from the default, with old and new values. |
| 2026-12-09 | D4 | Lever parameters are resolved once on the paper Reference and held for every run (as the paper's `pathways.compute` and `pathways_mc`). |
| 2026-12-09 | D5 | Miletus runs the paper's full profile only (the published results); the light profile is a paper development aid. |
| 2026-12-09 | D6 | **Method rule (new):** no negative surge: L3 never raises replacement. Implemented in `levers.l3_rates` as: where the surge (rate_unc − long-run residual) is >= 0 the paper's expression is used unchanged; where it is negative the year's rate is left unchanged at every L3 level (L3 then acts on demolition only, as approved). A literal `max(0, surge)` was not used because it would also move the no-lever rate to the long-run rate. It changes no paper number: in every paper replacement variant the surge is >= 0 (minimum: LOW 0, REF +0.000202, HIGH +0.001144, VHIGH +0.000995 per year); `tests/test_d6_no_negative_surge.py` proves the paper runs are unchanged. |
| 2026-12-09 | D7 | Monte Carlo runs offline only; the app shows precomputed bands (`precomputed/nz`, rebuilt by `scripts/build_precomputed_nz.py`). |
| 2026-12-09 | D8 | Carbon-factor option = multipliers by typology x stage (A1-A3, A4-A5, B2/B4); material-group multipliers deferred to Tier 2. |
| 2026-12-09 | D9 | Country-pack data adapters (different data shapes, e.g. Eurostat) deferred to Layer 2; Step 1 moves values and files only. |
| 2026-12-09 | D10 | Regression lock reads CSVs with `float_precision='round_trip'` (pandas' default parser can differ by 1 ulp). |
| 2026-12-09 | D11 | The byte lock uses the paper's own lock and digest rule; it covers the 26 locked files produced by Building_factors, projection, Sensitivity and pathways. The other 8 locked files come from paper steps Miletus does not run (Diagnostics, tools/*) and are not reproduced. AESA and the Reference Monte Carlo are checked by the offline build (byte-identical to the paper). |
| 2026-12-09 | D12 | What moves to the country pack: New Zealand data, calibration, study-window and source values. What stays in the core: global constants (SOS, I_glob source pairs), model-method switches (accounting, event timing, overbuild rule, tail method), numerical tolerances. Python lists and dicts with integer keys (e.g. `TYP_ORDER`, `L10_S_MILESTONES`) stay in the core in Step 1, because TOML would change their Python type. |
| 2026-12-09 | D13 | Custom adoption end year: `byYYYY` for 2028-2050 uses the paper's one rule for every window (`levers.adoption_window`: logistic, midpoint start + W/2, 10-90 % in the middle two-thirds); by2030 / by2045 are bit-identical to the paper's sensitivities. |
| 2026-12-09 | D14 | `run()` returns the paper's published names: metric columns through `naming.columns`; run names as `pathways.compute` names them; any other configuration is labelled `custom: <levers>`. |
| 2026-12-09 | S1-1 | **Open:** decarbonisation off is refused for now. The paper's lever and reporting code assumes the adopted A4-A5 path (`levers.a45_reference`, Resch) and stops on any other path (L9 check; the stage-split identity in `pathways.metrics`). Decision needed (Step 1 report). |
