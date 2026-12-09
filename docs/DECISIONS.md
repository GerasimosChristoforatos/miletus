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
| 2026-12-09 | S1-1 | Decarbonisation off: approved (2026-12-09). The run's own A4-A5 path (projection.DECARB_A45: 'resch' adopted, 'held' frozen) drives the L9 check, the L9 target and the stage split (`levers.a45_reference(years, a45_mode)`; `pathways.base_context` records `a45_mode` and runs the check). The adopted path is the paper's expression unchanged. With frozen factors, L9's target is the paper's own rule (`a45_target`) on the held path, because the held lever parameters were resolved on the adopted path (D4). Test: no levers with frozen factors = 29,292 kt, the paper's frozen-technology result (1e-12); no paper number changes (byte lock 26/26, value lock). |
| 2026-12-09 | R1 | Step 1 decisions (user, 2026-12-09): keep the wide input ranges, with a result flag `outside_paper_range` naming every option set outside the range the paper tested; offer VHIGH as "Very high (sensitivity, not adopted)"; λ stays the internal lever value, with conversions λ ↔ native units for L2, L3, L6, L7 and native-value display for the others; lists and year-keyed dicts stay in the core until Layer 2; D6 reading confirmed. |
| 2026-12-09 | D15 | **Method addition (new, not in the paper): constant net replacement rate.** See the paragraph below. |
| 2026-12-09 | D16 | Monte Carlo bands (D7): the paper's pathway Monte Carlo (`pathways_mc.py`, copied unchanged) is part of the offline build. Its outputs (`pathways/montecarlo_*`, and the `montecarlo/carbon_factors_REF.csv` it writes) are checked byte for byte against the SHA-256 of the files the paper published (`tests/fixtures/paper_v5.0.0/published_sha256.csv`). A run gets a band only if it is one the paper ran through the Monte Carlo (REF, pathway-moderate, pathway-ambitious, TL) with every other option at its default; otherwise `mc_band_available = False`. |
| 2026-12-09 | D17 | Result flags in one place (`RunResult.flags`, `miletus/flags.py`): `ar_budget_changed` with old and new values (D3), `outside_paper_range` (R1), `mc_band_available` (D16), `miletus_option_used` with the list of options. Tested ranges: completion 0.93-0.96 and lag 0-19 months (the paper's sensitivity rows); adoption end year 2030-2045; factor multipliers from the lowest to the highest single case study per typology (`factors_typology.csv`, `emb_building_min/max`; the jackknife rows lie inside); constant rate within the span of the four paper paths. Miletus options: constant rate, an end year other than 2030/2035/2045, stage-specific multipliers, decarbonisation off with levers. |
| 2026-12-09 | D18 | Bit-identity with the paper is defined on x86-64 CPUs where numpy runs its AVX-512 kernels (numpy level `X86_V4`; `miletus/cpu.py`). numpy and OpenBLAS choose their kernels from the CPU at run time; with AVX2 they sum float arrays in a different order, so the last binary digit of some results changes (at most 3.3e-14 relative over the 56 published runs, and at most 3e-11 absolute on values that are numerically zero; no published number changes). The locks stay exact. CI runs the full suite on three parallel attempts, judges the locks only on AVX-512 runners, and is green only if at least one attempt ran on AVX-512 and every such attempt passed. Found when main failed CI at merge e939428 on a runner without AVX-512 kernels (its CPU model was not logged; the CI now prints it); reproduced locally test for test (81 failures) with `NPY_DISABLE_CPU_FEATURES="AVX512_SPR AVX512_ICL X86_V4" OPENBLAS_CORETYPE=Haswell`. |

## D15. Constant net replacement rate (Miletus method addition)

The paper projects net replacement (demolitions minus unconsented additions, as a share of the previous year's
dwelling stock) along four paths: Low (the 1991–2023 long-run rate, constant), High (the 2018–2023 rate, constant),
the Reference (the recent rate fading to the long-run rate, half-life 10 years) and Very High (the census trend).
Miletus adds one option, a constant rate *x* chosen by the user (0–1 % per year), which replaces the whole path,
long-run rate and recent surge together. It uses the paper's own constant-rate code path: the Low branch of
`engine.replacement_path`, which returns the same rate in every year, called with *x* in place of the long-run rate
(`projection.py`, `REPLACEMENT_VARIANT = 'CONST'`). Everything downstream is the paper's: the demolition rate stays at
the BRANZ value and the unconsented-additions residual absorbs the difference; the 2025 anchor and the observed years
2026–2027 behave as under Low or High. Because replacement is a forward assumption, the history behind the AR budget
does not change. The AR base is computed from the observed record (`boundaries.window_base`), so the AR budget is the
Reference's, as for Low and High (`AR_BASE_RULE`). A test shows the base impact of a constant-rate state equals the
Reference's exactly. Lever L3 acts on the constant path under rule D6, so it never raises replacement. The rate is
entered in % and kept as the decimal entered, then divided by 100 in decimal arithmetic and rounded once to binary.
With that conversion, entering the paper's Low rate reproduces every Low run exactly, and entering the High rate
reproduces every High run exactly (Reference levers, the Moderate and Ambitious Pathways, TL, L3 at TL). No Monte
Carlo band exists for a user rate (`mc_band_available = False`). A rate outside the span of the paper's four paths
is flagged (`outside_paper_range`).
