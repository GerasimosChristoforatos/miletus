# Decisions

One line per decision, dated. "Method rule" marks a rule Miletus adds to the paper's method.

| date | id | decision |
|---|---|---|
| 2026-12-09 | D1 | Paper source is v5.0.0, commit f8d21fb (branch release/model-v5.0.0); cite the hash until the author tags v5.0.0, then the tag. **Closed 2026-12-10:** tag `model_v5.0.0` points to commit f8d21fb7b47f6e764067f0774b7be8b3b3a786ca (checked with `git ls-remote`); Miletus cites tag `model_v5.0.0` together with commit f8d21fb (PROVENANCE, core module headers, run record `paper.tag`). |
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
| 2026-12-09 | D18 | Bit-identity with the paper is defined on x86-64 CPUs where numpy runs its AVX-512 kernels (numpy level `X86_V4`; `miletus/cpu.py`). numpy and OpenBLAS choose their kernels from the CPU at run time; with AVX2 they sum float arrays in a different order, so the last binary digit of some results changes (at most 3.3e-14 relative over the 56 published runs, and at most 3e-11 absolute on values that are numerically zero; no published number changes). The locks stay exact. CI runs the full suite on six parallel attempts, judges the locks only on AVX-512 runners, and is green only if at least one attempt ran on AVX-512 and every such attempt passed. Found when main failed CI at merge e939428 on a runner without AVX-512 kernels (its CPU model was not logged; the CI now prints it); reproduced locally test for test (81 failures) with `NPY_DISABLE_CPU_FEATURES="AVX512_SPR AVX512_ICL X86_V4" OPENBLAS_CORETYPE=Haswell`. |
| 2026-12-09 | D19 | Precomputed exact Shapley split (user, 2026-12-09): for the Moderate and Ambitious Pathways and TL, with every other option at its default (the same rule as the Monte Carlo band, D16; the budget view does not enter), the app shows the exact Shapley split at once from `precomputed/nz/data/pathways/shapley_presets.csv`. That file is built offline by `scripts/build_shapley_nz.py` from Miletus runs (`contributions.shapley`, 1,024 runs per preset) and written only if every line is byte-identical to the paper's `pathways/shapley.csv` rows for the games `levers_moderate`, `levers_ambitious` and `levers_tl`; its SHA-256 is in `precomputed/nz/MANIFEST.csv`. The Reference has no lever on, so it has no split. Every other run keeps the button (computed on request, about 22 s). |
| 2026-12-09 | D20 | **Uncertainty beyond the paper's four bands: the paper's pathway Monte Carlo, method unchanged.** See the paragraph below. |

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

## D20. Uncertainty beyond the paper's four bands

The paper gives a Monte Carlo band for four runs only: the Reference, the Moderate and Ambitious Pathways and TL
(`pathways_mc.py`: its 5,000 saved Latin-hypercube draws of the Reference, re-run through the pathway layer). Miletus
extends the same calculation to other lever settings without changing the method. `miletus/mc.py` calls the paper's
own functions in the paper's order for each draw: `MonteCarlo.project` (the draw's Reference projection),
`pathways_mc.draw_context` and `draw_params` (the draw's pathway context and lever parameters) and `pathways.run` (the
run's levers and adoption ramp). The LoE of each draw uses that draw's own AR and AtP budgets
(`aesa/montecarlo_draw_budgets.csv`). The summaries are the paper's: the mean and the 5th to 95th percentiles of
cumulative carbon, floor area and the two LoE, P(LoE ≤ 1), and the percentiles of annual carbon. Committed emissions
after 2050 are not summarised (the paper does so only for its four runs). The number of draws is the paper's,
n = 5,000; no run uses fewer (the paper's convergence record is `montecarlo/convergence_REF.csv`). The method allows
only what the paper's draws leave free: lever settings (any level, including λ), the adoption ramp and the budget view.
The draws themselves set the completion rate, the carbon factors (case-study bootstrap) and the replacement path (the
Reference fade with a drawn half-life), and the AR and AtP budget draws were computed with the default completion lag;
a run that changes any of these, or turns decarbonisation off, has no band, and the app says why. Bands come from three
sources, reported as `mc_band_source`: `paper` (the paper's files, unchanged), `miletus_precomputed` (the menu: every
single lever, the Avoid, Switch and Improve strategies, the Pathways and TL, at Moderate, Ambitious and TL, by 2030,
2035 and 2045; computed on GitHub Actions by `scripts/build_mc_menu.py`, `.github/workflows/mc-menu.yml`) and
`on_demand` (the full 5,000 draws for any other allowed run, in the app); otherwise `none`. Checks: with this module
the paper's four runs reproduce `montecarlo_summary.csv` and `montecarlo_annual.csv` exactly (tests/test_mc.py; on the
menu runners, exactly on AVX-512 and to 1e-12 relative otherwise, D18), and a menu run recomputed in the tests equals
its stored band (exactly on the same CPU level, else to 1e-12). Menu runs are labelled "computed by Miletus with the
paper's method", with the CPU of the job that computed them (`miletus_mc_menu.json`). The menu also holds the exact
Shapley split of every multi-lever menu run (deterministic, `contributions.shapley`); the Pathways and TL by 2035 are
the paper's (D19). `RunResult.mc_band` and `flags.mc_band_run` keep their meaning: the paper's band only. The first menu build (workflow run 48274436660) holds 123 Monte Carlo runs and 33 Shapley splits in 0.54 MB, from
28.9 job-minutes in four parallel jobs; the three ramp parts ran on AVX-512 (paper check identical) and the Shapley
part did not (paper check within 1.6e-15 relative, as D18 expects).

## D21. Custom lever level: Reference to Theoretical Limit

The named levels stay exactly as published: Reference, Moderate, Ambitious and TL, and the four named settings keep
their share-link encoding. A custom level is now one share s of the way from the Reference (s = 0) to the
Theoretical Limit (s = 1), instead of the paper's λ from the Reference to Ambitious. Each year's lever inputs are
Reference + s × (TL − Reference), formed in `levers.py` (marked `# MILETUS: D21`) at the same place the paper's λ
forms Reference + λ × (Ambitious − Reference): `levers.native` for the one-number and by-typology levers, the L9
A4–A5 cut, the household-size target S(y) for L1, and the yearly quantities q, m and the class correction for L10
(whose chain is bilinear, so the inputs, not the chain's outputs, are mixed). λ itself is kept in the core and the
λ-sweep lock passes. Checks (tests/test_blend.py): for every lever that takes a blend, s = 1 reproduces that lever's
TL single-lever run bit for bit (all numeric metrics and the annual table), s = 0 is the Reference, and a run at
s = 0.5 lies between the two. L1 to L10 except L2 take a blend. L2 (vacancy) does not: at TL the vacant stock is
re-occupied through its own pool (`levers.releases_dwellings`, `pathways.run`), which no intermediate value switches
on, so s = 1 would not be the TL run (21,291 vs 21,622 kt); L2 keeps the Reference-to-Ambitious λ and says why. One
property is inherited from the paper and stated, not changed: for L6 any level above zero already acts in years
whose own replacement share is below the Reference share, so a very small s gives −19.9 kt, exactly as the paper's
own very small λ does. Typed values for L3, L6 and L7 convert to s (and for L2 to λ) and back exactly; values outside
Reference–TL (Reference–Ambitious for L2) are refused, never replaced. Runs with 0 < s < 1 are labelled
"Exploratory setting"; s = 0 and s = 1 are the Reference and the TL run and keep their validated label. The
on-demand uncertainty band is allowed for a blend (the draws leave lever levels free, D20); checked for L3 at 0.25
and for L1 with L10 at 0.5. Share links carry s (`{"tl_share": s}`).

## D22. Edition and references from the country pack

The app names its edition from the pack (`[edition]` in `packs/<pack>/settings.toml`: code "NZ", name "New Zealand"),
so a later pack plugs in the same way; there is no country selector while there is one pack. The references are the
model's own list, `docs/REFERENCES.md` at tag `model_v5.0.0` (commit f8d21fb, the commit Miletus copies; identical on
branch `release/model-v5.0.0`), kept unchanged as `packs/nz/REFERENCES_model_v5.0.0.md` (outside `data/`, so the data
SHA-256 of the run record does not change). `packs/nz/references.md` selects the 17 entries the lever table cites,
word for word (tested), and states which level each source supports, quoting its basis (Table 1, a footnote or the
reference list); a value gets its own [n] only where that basis exists. Three points are recorded, not resolved:
Table 1's "IEA 2022" names two entries of the list (both cited for L10 at TL; both are listed); footnote 12 cites
"City of Oslo 2025" while its content (85 % of municipal site work) and Table 1's Sources column are the City of Oslo
Climate Agency (2025) report, which is used; the census entry of the list names L2 only, and is also used for the
census basis of L1 at TL ("censuses 2013–2023").

## D23. Overbuild absorption as an option

The surplus of 2024–2026 building over household demand (the starting surplus F1 and the 2026 market excess, both
fixed by the stock and consent data) is unchanged; only when it is taken up becomes an option
(`RunConfig.overbuild_absorption`). It sets the model's own setting `projection.OVERBUILD_ABSORPTION_END` and nothing
else: by2035 (default) is the model rule (logistic, the RECC adoption window); by2030, by2045 and never are the timings
the model's sensitivity analysis already evaluated (Sensitivity.py, the "2026 overbuild" rows; never = the surplus
stays vacant and new building is not reduced, `OVERBUILD_ABSORPTION_END = None` with the model's constant absorption
share 0); a year 2028–2045 gives the same logistic curve ending that year (a Miletus option). Checks
(tests/test_absorption.py): the default is the Reference bit for bit; each evaluated timing reproduces its published
sensitivity carbon exactly (the projection totals `Sensitivity.totals`, as the published table is computed; the
pathway-layer headline sums the same carbon by year rather than by typology and agrees to 1e-12, by 2045 differs by
one unit in the last place). The AR and AtP budgets do not change (the AR base is built from past building only;
boundaries.py marks these rows "future building only"); the option is left out of the AR-base settings. Labels:
validated for by2030, by2045 and never on the Reference without levers and with every other option at its default (the
only runs the model published with them); exploratory with levers, another scenario or another year; years 2028–2029
are outside the tested range. The Monte Carlo is refused with a reason: its setup (`MonteCarlo.build_setup`) reads the
absorption setting once, and every draw's Reference is checked against the saved draws, which were built with 2035;
supporting other timings would need a new setup and new reference draws (a decision, not done). Precomputed bands and
Shapley splits are used only with the default.

## D24. Carbon by material for every run (except L8)

The paper splits carbon by material in the projection only (`flow_annual`); the lever layer works on typology
totals. `miletus/materials.py` splits a lever run's own carbon with the model's own material data and only the
factors the model applies, with no new assumption: A1–A3 of each material group on its projection path
(MAT_STAGE − DECARB13), times the carbon-factor multiplier and L10's archetype multiplier m (the model applies m to
every item of a typology alike), plus L10's class terms (cement and steel classes at TL) in the group of their class
(each class belongs to one group, Building_factors.MATERIAL_GROUPS; the class paths add up to the group paths, 1e-12);
A4–A5 as the typology's A4–A5 path (with L9) times each material's 2025 share of it (the model scales A4–A5 as one
stage: its decarbonisation and L9 are one factor, and the case studies do not separate A4–A5 by process; the
projection's own split does the same); B2/B4 as the run's floor area by cohort times each material's event kernel,
with L10 on the A1–A3 component and the multiplier kB; soil as the run's soil. L1–L7 act through floor area, soil and
the stock and need no rule of their own. Checks (tests/test_materials.py): at no levers the split equals the
projection's to 1e-15 (summation order only), and a run without levers and multipliers shows the projection's split
itself; the materials add up to the run's annual carbon (1e-9 relative) for every menu run without L8 (single
levers, strategies, Pathways, TL at by2030/by2035/by2045) and for runs with multipliers, frozen technology, blends,
another scenario and another absorption timing. Not split: runs with L8. L8 lowers material carbon through one ratio
on the whole A1–A3 term (a Harrell–Davis quantile of case-study ratios, the best case at TL), for which the model has
no material composition; a split would need a new assumption (e.g. the composition of the cases near the quantile),
so these runs show the stage chart only and say why. The L8 presets (S2, the Pathways, TL) are therefore not split.
`levers.inputs` returns the L10 class terms it already applies (`info['l10_corr']`, PROVENANCE).

## D25. Your own carbon budget (Miletus option)

Besides AR and AtP (always computed, unchanged), `budget = 'user'` compares the run with a budget the user gives:
one total for 2026–2050 (`user_budget_total_kt`; LoE = the run's carbon 2026–2050 / the total, exactly; the annual
chart shows it spread evenly, T/25 a year, labelled "spread evenly") or a budget for every year 2026–2050
(`user_budget_kt`, from a CSV or Excel file with the columns year and budget_kt; template download). The file is
checked: every year once, numbers ≥ 0 and finite, not zero in every year; each problem is named with its line;
nothing is filled in, rounded or replaced. The values are part of the RunConfig (so the share link and the run record
repeat the run), and the record also keeps the uploaded file itself (name, SHA-256, base64). The run is marked
exploratory ("Miletus option: your own carbon budget"). A file holding the total spread evenly gives the same LoE as
the total (bit for bit where T/25 sums exactly, else to 1e-14; tests/test_user_budget.py). The Monte Carlo is not
affected (the budget enters only the LoE); its "within budget" share for your budget comes from the on-demand Monte
Carlo, whose per-draw carbon is compared with your fixed budget.

## D26. Reporting window

`RunConfig.window_end` (2030, 2035, 2040 or 2050, default 2050) sets the reporting window 2026–end. The model always
runs to 2050; the window only selects what is reported (`miletus/window.py`): for 2050 every number is the run's
published metric itself (tests/test_window.py: carbon, floor area, dwellings, both budgets, both LoE, the remaining
reductions and committed emissions, for the Reference and every preset); for a shorter window the carbon, floor area,
dwellings and the AR and AtP budgets are the sums of the run's annual values and LoE = carbon / budget (the paper's
cumulative LoE, Σ I / Σ B, over fewer years). Committed emissions after 2050 are shown only for the 2050 window. The
verdict, the cards, the summary bar and the cumulative chart use the window; the annual chart shades the years after
it. Uncertainty: the precomputed bands (published and Miletus menu) are 2026–2050 summaries and are used only for the
2050 window; the annual band (percentiles by year) is still drawn for a shorter window. For any window the on-demand
Monte Carlo gives the window total of every draw: carbon and floor area summed over the draw's years, and each draw's
AR and AtP budget over the window = its saved 2026–2050 budget (aesa/montecarlo_draw_budgets.csv) × the window's share
of it. That share follows from the draw's own population path: both budgets are proportional to the NZ population in
each year (Horup Eq. 1 with P_NZ(2025) shared by every draw; Hjalsted Eq. 6) and AR differs between draws only by one
further number (the draw's I_base), so B_draw(t) = B_Reference(t) × P_draw(t) / P_Reference(t) × constant; checked on the
AtP budget, whose constant is 1: the sum reproduces the saved per-draw AtP budget to 4e-16. For the 2050 window the
on-demand band is identical to the published method's summary (tests/test_mc.py). The window is a reporting choice, not
a model setting: it does not change the validated / exploratory label (approved 2026-12-10).

## D27. Model repository renamed

On 2026-12-10 the author renamed the model's GitHub repository to `GerasimosChristoforatos/housing-carbon-pathways-nz`.
Its history is unchanged: the source stays commit `f8d21fb7b47f6e764067f0774b7be8b3b3a786ca` (tag `model_v5.0.0`), so no
model code, data file, precomputed result or lock changes. Every reference in Miletus now uses the new name: the About
page link, README, `miletus/core/PROVENANCE.md` and the provenance first line of every core module, `docs/MODEL_MAP.md`,
the country pack (`packs/nz/README.md`, `settings.toml`, `sources.csv`), `app/palette.toml`, `requirements.txt`, the run
record (`miletus/record.py`, field `paper.repository`), and test and script docstrings. No script or CI step clones the
model repository. `tests/test_repo_name.py` fails if any tracked file still contains the old name. Run records saved
before this change name the old repository; GitHub redirects the old address to the new one.

## Step 4c decisions approved (2026-12-10)

1. D23: "never" (surplus not absorbed) is labelled validated for the Reference without levers, as by 2030 and by 2045
   (published sensitivity cases); with levers or another year the run is exploratory.
2. D26: the reporting window does not change the validated / exploratory label.
3. D24: runs with L8 (Moderate, Ambitious, TL presets included) show the life-cycle-stage chart only, with the reason;
   no material split of L8 is assumed.
4. D23: no uncertainty band for absorption timings other than by 2035 (the Monte Carlo setup and saved Reference draws
   are built with 2035); a rebuild per timing is not done.

## D28. The on-demand uncertainty run in a worker process; a switch for small hosts

Measured with a clean install from `requirements.txt`:

- Normal use peaks at about 250 MB.
- The full Monte Carlo on demand peaks at about 2.3 GB. Almost all of it is the paper's carbon-factor bootstrap (`pathways_mc.bootstrap_factors`): the event kernels are 4,000 replicates by case by year by year, 1.14 GB as float64.

The paper code stays as it is. Storing the kernels at lower precision would change the numbers.

Instead:

1. The job runs `mc.band` unchanged in a separate worker process (`miletus/mc_job.py`).
   - The memory goes back to the system when the job ends.
   - If the host has too little memory, only the worker is stopped. The app and all other sessions continue, and the user gets a plain message.
   - The worker's results were checked bit-identical to `mc.band` in the app process: the summary, the annual series and every window's draws, for the 2035 window.
2. `mc.n_draws` counts the saved draws from the draws file. Before, it built the whole setup, so the app process grew to 2.3 GB just by showing the button.
3. `MILETUS_ONDEMAND_MC=off` turns the full Monte Carlo off on hosts with less than about 2.5 GB.
   - The page then says plainly that it is not offered on that server.
   - No other value takes its place. The precomputed bands are shown as before.

## D29. The year the budget share is used up (Results headline)

The paper reports the level of exceedance over 2026–2050. It does not report a year in which the budget is used up. Miletus shows one, read from the run's own annual series and nothing else:

- **Definition:** the first year in which the carbon emitted since 2026 reaches NZ new housing's whole 2026–2050 share under that share principle. The share is the sum of the yearly AR or AtP budgets, which equals the published 2026–2050 budget. For your own budget, it is your 2026–2050 total.
- **Not used up:** shown as "not before 2050".
- **Reporting window:** the year does not depend on it, because it always compares with the 2026–2050 share.
- **Consistency:** a run with LoE below 1 never uses its share up (e.g. the Theoretical Limit under AR: LoE 0.94).

## D30. More results: per person, per new dwelling, reference values; no AR6 budget sensitivity

A collapsed section at the bottom of Results. It reads the run's annual series over the reporting window (miletus/more_results.py) and changes no model number.

- **Per person:** kg CO2e per person and year = Σ carbon / Σ population. Population = households × household size of the run, which equals the Stats NZ median projection the AESA budgets use (P_NZ).
- **Per new dwelling:** t CO2e = Σ carbon / Σ dwellings built (in scope), shown for the upfront part (A1–A5 and soil carbon) and for all carbon. In a single year, all carbon also holds B2/B4 of the dwellings built since 2026, so only the upfront part reads as one dwelling's footprint.
- **Per m²:** Σ (A1–A3 + A4–A5) / Σ floor area built, and Σ A4–A5 / Σ floor area. Soil carbon and B2/B4 are left out, as in the reference values. The floor area is the gross floor area of the case studies.
- **Reference values:** packs/nz/reference_values.csv, listed with its SHA-256 in packs/nz/sources.csv. It sits outside packs/nz/data so that the data version of runs (record.data_sha256) does not change. Contents:
  - LETI 2020 (band C) < 500 kg CO2e/m² and 2030 (band A) < 300, A1–A5, UK, GIA.
  - Denmark BR18 A4–A5 limit 1.5 kg CO2e/m²/yr over 50 years = 75 kg CO2e/m².
  - The EU note: Delegated Regulation (EU) 2026/52 sets no numeric limits, and whole-life limits include B6 and C, so they are not compared.
  - Every row is marked "to verify against the primary text" by the author.
  - The scope differences (country, GIA against GFA, items counted) are shown under each value.
- **Budget sensitivity with IPCC AR6 WG1 SPM.2 budgets: not done.** The paper's budget chain does not start from a global remaining budget. It starts from a static annual safe operating space (6.81 × 10¹² kg CO2e/yr for 2 °C; Bjørn & Hauschild 2015), shared down by AR (Horup et al. 2025) and AtP (Hjalsted et al. 2021). Putting SPM.2 budgets through that chain would need a new conversion step that the paper does not have.

## D31. Population projection variant (Stats NZ low/high): not offered

Step 4f asked for it only if the variant is a swap of the input series. It is not, so Miletus does not offer it. The vendored model (miletus/core, unchanged from the paper) shows why:

- **More than the population series changes.** pathways.py takes the median for several inputs: population (`PopTotal_50th`), growth (`PopGrowth_50th`), households (`households_forecast['50th']`) and the join information (`join_info['50th']`).
- **Household size changes with the population path.** projection.py builds the 5th/95th households with the Low/High household size of the same propensity (HH_SIZE_PAIRED, note N4), not the median size.
- **The budgets are tied to the median population.** The AR and AtP budgets come from aesa/annual.csv with the median P_NZ, and pathways.py stops a run whose population differs from it.
  - A variant would have to recompute the budgets with the variant population, or knowingly keep them on the median.
  - That is a scientific choice the paper does not make.
- **No published bands.** The Monte Carlo menu and the precomputed bands exist only for the median.

The paper's own population uncertainty is in its Monte Carlo (boundaries.py also reports the 5th/95th population paths).

## D32. Anonymous visit counts (GoatCounter)

- **Script and site:** count.js from gc.zgo.at, sending to gerasimos.goatcounter.com. It sets no cookies and writes no browser storage (except its own opt-out switch, the address #toggle-goatcounter). About, Privacy says so. `MILETUS_ANALYTICS=off` turns it off.
- **Counted:**
  - Page views: the page load as `/` and each tab as `/tab/<name>`.
  - Events: a published run (which scenario), a custom run, uncertainty run started and finished, Compare opened, share link copied, and a CSV download (which file).
- **Never sent:** settings, results, names. (Amended by D36: one event per run carries the ramp and the lever levels, `run_combo/<settings code>`; no other setting.) Paths are set explicitly, so the page address (which holds a share link's settings) is not used as the path. count.js always adds the page's query string; Miletus sends it empty through count.js's own `get_data` hook.
- **Frames:** `allow_frame: true`, because Posit Connect Cloud shows the app in a frame and count.js would otherwise count nothing there.
- **Checked:** with the app in a cross-origin frame on a non-local host name, all the counts above went out with empty query strings, no cookies were set and no other host was called. Counts were intercepted in the test; none reached GoatCounter. Not checked: the live Posit Connect Cloud page (it is not deployed yet).

## D33. Fitting the free host (Posit Connect Cloud, 1 CPU / 1 GB, 20 awake hours a month)

- **On-demand uncertainty is off when hosted** (`MILETUS_ONDEMAND_MC=off`): no button and no queue. Where no precomputed band exists, the page says: "Uncertainty band not available for this combination. Published scenarios and single-lever settings have precomputed bands." It stays on for local use.
- **Precomputed bands: nothing new computed.** The menu (D20) already holds 123 bands: every single lever and every strategy group (Avoid, Switch, Improve) at Moderate, Ambitious and TL with the others at the Reference, plus the pathways, each with the three ramps. The paper holds 8 more.
  - Bands for the published scenarios with absorption by 2030, by 2045 or never cannot be made with the published method. Its setup and the saved Reference draws it is checked against were built with absorption by 2035 (mc.method_allows). Making them would change the method, so they are not made.
  - The menu files are 0.53 MB. precomputed/ is 12 MB in total because it also holds the paper's own locked outputs (5.9 MB of pathway draws, for example), which stay unchanged.
- **Memory:** measured in the clean pinned environment, on-demand off. Resident memory per worker process: 0.23 GiB after start-up; 0.25 GiB at peak, with five sessions at once each running a 10-lever run, the exact Shapley split (1,024 runs) and Compare with 3 runs. Two workers fit in 1 GB, so nothing was changed to reduce memory.
- **Pause:**
  - **The page address** always holds the Model page settings, in the share-link encoding; GoatCounter still sends fixed paths and an empty query (D32).
  - **Idle:** after 3 minutes without input (`MILETUS_IDLE_MINUTES`), the page closes its session and shows a light overlay. The pause is skipped while an uncertainty run is going on.
  - **Lost connection:** when the server closes the connection, the same overlay replaces Shiny's grey screen.
  - **Resume:** a click reloads and restores the settings, and the run is redone. Saved runs are not restored; the overlay says so.

## D34. Reference values hidden for this release

The reference values of D30 (LETI, Danish BR18) are hidden from More results until their primary sources are verified. `MILETUS_REFERENCE_VALUES=on` shows them; the default is off. packs/nz/reference_values.csv and the display code are kept. When shown, a note says the comparison is indicative only: the scope (items counted, gross floor area against gross internal area, fittings and services) is narrower, so lower values mainly reflect that, not better performance. CHANGELOG.md lists the verification in its backlog.

## D35. Approximate uncertainty bands (relative-band transfer), fixed before validation

Runs without an exact band (paper or Monte Carlo menu, D20) can show an approximate band, scaled from the nearest exact band. This entry was written and committed before any validation result existed; the validation (below) decides per sub-case whether the approximation is shown.

**Exact bands used ("candidates").** The Reference, the Moderate and Ambitious Pathways and TL (paper, by 2035) and the 123 runs of the Monte Carlo menu (every single lever, strategy S1–S3, Pathway and TL at moderate, ambitious and tl, by 2030, 2035 and 2045). The paper's other bands (TL from 2027, L1 by age, L10 variants) use settings a lever level cannot express and are not candidates.

**When it applies.** Only where an exact band could be computed with the published method and every option the draws or the band set-up depend on is at its default: replacement, completion rate, completion lag, carbon-factor multipliers, decarbonisation and overbuild absorption timing (as `run.menu_band`). The ramp must be by 2030, 2035 or 2045 (the menu's); a custom ramp year gets no approximation. Otherwise the current "not available" note stays.

**Method for named levels.** For lever i, level ∈ {reference, moderate, ambitious, tl}. The nearest candidate is the one with the most of the ten levers at the same level (Reference counts as a level), among candidates with the run's ramp (the Reference is a candidate for every ramp: without levers the ramp has no effect). Ties, in order: (1) the candidate whose strategy group holds the most of the run's active levers (a single lever's or a strategy's group is its strategy S1, S2 or S3; a Pathway's or TL's group is all ten levers; the Reference has none); (2) the Reference; (3) added here because the brief's rule can still tie: the candidate whose deterministic carbon 2026–2050 is closest to the run's (smallest |ln(D/D_ref)|); (4) the fixed candidate order. With D(t) the run's deterministic result and D_ref(t) the candidate's (both from `run.run`, same inputs), every percentile shown (5, 25, 50, 75, 95) and the mean are Q_p(t) = D(t) × Q_p,ref(t) / D_ref(t): annual carbon by year, and carbon 2026–2050, floor area, LoE AR and LoE AtP, each with its own D and D_ref. The share of draws within budget is not transferred (it is not a scale quantity) and is not shown. If any D_ref ≤ 0, no approximation.

**Method for a custom slider value.** Exactly one lever at a custom value and the other nine at Reference: s is the slider's share (Reference → TL, D21; for L2 the paper's λ, Reference → Ambitious). The relative band R = Q_ref / D_ref is interpolated linearly in s between the exact bands of the slider's two ends (the Reference and that lever's TL, or Ambitious for L2, at the run's ramp): R(s) = (1 − s) R_lo + s R_hi, then Q_p = D × R(s). A custom value with other active levers, or more than one custom value, is not covered by the validation and gets no approximation.

**Validation (fixed now; offline, GitHub Actions, the full 5 000-draw Monte Carlo, `scripts/validate_approx_bands.py`).**
- Leave-one-out over every candidate: the band is approximated with that candidate removed and compared with its exact band (no new Monte Carlo).
- 20 random multi-lever combinations, seed 35: 10 with 2–4 active levers and 10 with 5–10, each lever's level drawn from moderate, ambitious, tl, the ramp from by 2030, 2035, 2045; a draw equal to a candidate is drawn again. Computed exactly.
- 10 custom slider values, one lever each, the others at Reference, by 2035: L1 0.25, L2 0.5 (λ), L3 0.75, L4 0.25, L5 0.5, L6 0.75, L7 0.25, L8 0.5, L9 0.75, L10 0.25. Computed exactly.
- Error of one edge = |approx − exact| / (exact p95 − exact p5), for the 5th and 95th percentile edges of carbon 2026–2050 ("cumulative") and of annual carbon in 2030 and 2050 ("annual"). Floor area, LoE AR and LoE AtP are reported with the same metric.

**Decision rule (fixed now).** A sub-case is shown only if the median error ≤ 5 % and the maximum error ≤ 15 % of band width, for cumulative and for annual separately. Sub-cases: named multi-lever runs with 2–4 active levers (the random 2–4 draws with the leave-one-out of S2 and S3), named multi-lever runs with 5–10 active levers (the random 5–10 draws with the leave-one-out of S1, the Pathways and TL), and custom single-lever values. A sub-case that fails is disabled alone; LoE and floor area bands are shown only where those quantities pass the same rule in that sub-case. Single named levers always have an exact band; their leave-one-out is reported for information. If every sub-case fails, nothing is shipped.

**Display.** Exact bands are unchanged. An approximate band has a dashed outline and a lighter fill, with the legend "Approximate band — scaled from the nearest computed band (validated: median error X %, max Y % of band width)", the sub-case's validated numbers. The CSV downloads carry band_type = exact | approximate | none, and run info names the band used.

**Outcome (validation run 48527054229, GitHub Actions, AVX-512 runner, 5 000 draws; precomputed/nz/validation/).** Every sub-case failed the rule, on the maximum annual error:

| Sub-case | Runs | Cumulative median / max | Annual median / max | Shown |
|---|---|---|---|---|
| Named levels, 2–4 levers | 28 | 0.3 % / 10.3 % | 0.2 % / 55.1 % | no |
| Named levels, 5–10 levers | 28 | 2.6 % / 39.2 % | 0.9 % / 153.6 % | no |
| One custom slider value | 10 | 0.1 % / 4.8 % | 0.1 % / 35.0 % | no |

(Leave-one-out of single levers, for information: 0.2 % / 28.2 % cumulative, 0.1 % / 53.7 % annual.) Typical errors are small, but the band is not proportional to the deterministic result where new building is pushed towards zero: the draws are clipped at zero, so the spread around a small deterministic value is wide and skewed. For example, random run 16 (L1 tl with six other levers, by 2035) has deterministic annual carbon of 35 kt in 2030 but an exact 5–95 % range of 0–395 kt; random run 14 was scaled from TL by 2030, whose 2050 band reaches 0. The method was not changed after the results. As the rule says, nothing is shipped: the app shows no approximate band and keeps the "not available" sentence (now only in the Uncertainty card); there is no band_type column and no About text on approximate bands. miletus/approx_band.py, scripts/validate_approx_bands.py, the workflow (now run by hand only) and the results stay in the repository as the record. A method for such runs would have to model the clipping (for example, by a Monte Carlo of the run itself, as the on-demand Monte Carlo does where the host allows it).

## D36. Extended Monte Carlo menu: lever pairs, within-strategy combinations, halfway slider values

**What.** More runs carry an exact band, computed once with the published method (D7, D20): the paper's 5 000 saved draws and the same inputs, `mc.simulate` on the run's lever levels and ramp. Every other option is at its default (as `run.menu_band`). All runs are by 2035, with the levers not named at Reference:
- every pair of the ten levers at moderate, ambitious or TL (45 × 9 = 405; the 3 pairs already in the menu as S3 are skipped: 402 runs);
- every combination of three or more levers within one strategy group at those levels: Avoid L1–L5 (915 runs), Switch L6–L8 (24 runs); Improve has only two levers, so its combinations are the pairs above. Combinations already in the menu (the strategies themselves) are skipped;
- each lever at a custom value s = 0.25, 0.5 or 0.75 (the share of the way from Reference to TL, D21; for L2 its λ from Reference to Ambitious): 30 runs. A custom run gets the band only if its value matches exactly; 0.26 gets none.

That is 1 371 runs. The 1 341 multi-lever runs also have their exact Shapley split (D20 method, `contributions.shapley`), as the first menu. The first menu's files are unchanged byte for byte.

**Lookup.** A run is keyed by a settings code: the ramp and each non-Reference lever with its level, for example `by2035.L1m.L3t`, `by2035.L4s0.25`, `by2035.L2x0.5` (`miletus/menu_ext.py`, `code` and its inverse `parse`). `run.menu_band` and `contributions.menu_shapley` look in the first menu, then in the extended one.

**Storage.** `precomputed/nz/data/pathways/menu_ext/`: `index.csv` (code, group, label, levers), and for each group a gzip CSV of the summary, the annual band and the Shapley split, plus `menu_ext.json` (runs, groups, workflow run, CPU and time per part). Gzip is written with a fixed time and no file name, so a rebuild is byte-identical. Only the index is read at start; a group's file is read the first time a run of that group needs it, then cached. Size and memory: see the Outcome below.

**Built on GitHub Actions** (workflow "Monte Carlo menu, extended", `.github/workflows/mc-menu-extended.yml`, `scripts/build_mc_menu.py --part ext-mc|ext-shapley --chunk i --chunks n`, then `--merge-ext`), 20 Monte Carlo chunks and 4 Shapley chunks in parallel; the merge job commits the files. `tests/test_mc.py` recomputes a sample of the new bands and checks them against the stored files.

**Usage-driven additions.** One GoatCounter event per finished run, `run_combo/<settings code>` (lever levels and ramp only; no other setting, no result; D32 amended). `scripts/missing_bands.py` reads a GoatCounter CSV export, counts the codes, keeps those with no band, and with `--write` appends the most-run ones to `menu_ext/requested.txt`; the same workflow, dispatched with groups `requested`, computes them into the `requested` group with the same method. A requested run carries a band only for its exact settings code, with every other option at its default.

**Outcome.** Workflow run 48651694350 (GitHub Actions, 24 jobs in parallel): 1 371 runs and 1 341 Shapley splits (18 120 deterministic runs). CPU time 3.85 h for the Monte Carlo (20 parts, 470–1 080 s each) and 0.15 h for the Shapley splits (4 parts); the CPU and time of every part are in `menu_ext.json`. Parts ext-mc-03, ext-mc-04 and ext-mc-15 ran on runners without AVX-512 (206 runs); as D18 says, their results agree with an AVX-512 computation to 1e-12, not bit for bit, and the test checks one of them so. The first build wrote one record for all four groups in `menu_ext.json` (`workflow_run`, `runs_by_group`, `parts`); `build_mc_menu.ext_info` reads it as the record of each group, and a later build of `requested` adds its own. Size: 2.6 MB in all (index 0.19 MB, the gzip parts 2.4 MB). Memory per worker (clean install, `MILETUS_ONDEMAND_MC=off`, as D33): 0.22 GiB at start (the index adds 1.4 MB), 0.26 GiB at the peak with every part loaded (the parts add about 26 MB), against the limit of 0.42 GB. The first menu's files are unchanged.

## D37. Colour system of the interface (1.2.0)

**Scope.** Interface colours only. The data colours (app/palette.toml, the published figures) and every chart are unchanged.

**Rules.**
- **Proportions 60-30-10.** About 60 % neutrals: the warm off-white page `#F5F3EE` (the logo's paper colour), white cards and navbar, ink `#1A1A1A` text, muted `#595959` secondary text. About 30 % the logo's navy `#22405F`: headings, links, the active-tab underline, focus rings, and the stripe of the value boxes and the verdict card. At most 10 % accent: the main action only, the Run button (navy, white text, play icon).
- **One colour, one meaning.** Data colours (strategies, runs, budgets, materials) mean only their data. No interface token equals a data colour (`tests/test_brand.py`). The one place the interface shows a data colour is the Model page's lever cards, where the strategy colour means that same strategy. The tab icons are now ink with a muted-grey fill; before, they used a navy and the data colour `one-at-a-time-low-end`. Red means the budget lines (charts) and errors only. Error text uses `#B02A37` instead of Bootstrap's `#DC3545`, which is 4.1:1 on the page background.
- **Navy.** The previous accent `#1F4E79` is replaced by the logo's own navy `#22405F`: 10.7:1 on white, 9.6:1 on the page, and white text on it is 10.7:1. The hover state is `#1B334C`. Other blue surfaces are removed: the light-blue scenario buttons, the blue card hover, and the navy toast (now ink).
- **Buttons.** The Run button is the only strong action on a page. The Published Scenario buttons, and every other secondary button, are neutral: white with ink text, a 1 px `#8A8A8A` border (3:1 for a component, WCAG 1.4.11), and a `#EFEFEF` hover.
- **Navbar.** White, with ink tab labels and icons. The active tab has a 3 px navy underline and semibold text, not a colour fill. "Navbar" in the brief's 30 % is read this way: a navy navbar would hide the ink logo and the ink tab icons the brief asks for.
- **Lever cards.** Each strategy group is tinted with its published colour at 10 % on white: Avoid `#C16131` → `#F9EFEA`, Switch `#8E5B7E` → `#F4EFF2`, Improve `#8197BC` → `#F2F5F8`. Each card has a 4 px left border in the full colour and ink text. Each group is headed by its name (Avoid (L1–L5), Switch (L6–L8), Improve (L9, L10)), so colour is never the only cue (WCAG 1.4.1). The left border is therefore not required to meet 3:1; Improve's border is 2.7:1 on the page, and this is reported as informational.
- **Value boxes and verdict card.** White, with a 4 px navy stripe on the left.
- **Light colour scheme only.** The page declares `color-scheme: light`, so the logo SVGs show their light-page variant even when the device is in dark mode. Their dark variant still serves dark browser tabs through the SVG favicon. This was checked in Chromium. Safari was not tested.
- **Controls and focus.** Radio buttons, checkboxes and inputs get a `#8A8A8A` border. Bootstrap's `#E0E0E0` is 1.3:1 and failed 1.4.11 before this change. Focus is a 2 px navy outline, 2 px away from the control, so it stays visible next to the navy Run button.

**Check.** `scripts/check_contrast.py` computes the WCAG 2.2 ratio of every text/background pair (4.5:1) and every component/background pair (3:1) the interface uses. Translucent colours are composited over their backdrop. The script exits 1 on any failure, and `tests/test_brand.py` runs it. It found two failures, both fixed: error text on the page (4.1:1, now 5.9:1) and the control borders (1.3:1, now ≥ 3.0:1).

## D38. Black, white and red interface (1.3.0)

**Scope.** Interface colours only; replaces the colour rules of D37 (navy, warm off-white page). The data colours (app/palette.toml, the published figures), every chart, every number and every text are unchanged.

**Rules.**
- **Page and cards.** Pure white `#FFFFFF`; no tinted page background. Pale neutral greys only for card borders and dividers (`#E5E5E5`) and hover (`#F4F4F4`).
- **Frame.** The navbar and the footer are the logo's black `#121315`, with the dark version of the logo, off-white `#F1EFE8` for the active tab and footer links, and grey `#B5B3AC` for the other tab labels, their icons and the footer text. A 2 px rule in the logo's red `#AA3026` runs under the navbar, the logo's baseline motif.
- **Ink.** Text `#1A1A1A`, secondary text `#595959`. Links are ink and underlined: the underline, not a colour, marks a link. Focus rings are 2 px ink, 2 px from the control; on the dark frame they are off-white.
- **Main action.** The Run button is the logo's black with white text and the play icon; its hover is `#333333`. The Published Scenario buttons and every other secondary button stay white with ink text and a `#8A8A8A` border (3:1, WCAG 1.4.11).
- **Red means the limit.** The logo, the budget lines of the charts (unchanged), the navbar rule and the active-tab underline. On the dark frame the underline uses the dark logo's red `#CE584C` (4.5:1 there; the logo red is 2.8:1 on the frame), and the active tab is also marked by its semibold off-white label, so colour is not the only cue. The only red text is error text, in the logo red (6.7:1 on white). Error boxes are white with ink text and a red border. No red buttons.
- **No blue.** The navy accent of D37 is removed everywhere: headings, links, the active tab, focus rings, checked radio buttons and sliders (now black), the spinner and the accent stripes. A script check of the computed colours of every page found blue only in the Improve strategy colour of the lever cards, which is a data colour with its meaning.
- **Lever cards.** Unchanged strategy tints (Avoid, Switch, Improve, about 10 % on white, 4 px left border, group names). On the pure white page they read as before; Improve's border is 3.0:1 on white and 2.7:1 on its tint, informational because the group name carries the meaning.
- **Value boxes and verdict card.** White, a `#E5E5E5` border and a thin (2 px) ink accent line on the left; no colour fill.
- **Colour scheme.** The forced `color-scheme: light` of D37 is removed: the page shows fixed-colour logo files (the dark version on the navbar, the light one on the About page and the loading screen), so a device in dark mode no longer changes them. The page stays light (Bootstrap's dark mode is not switched on). The SVG favicon still follows the browser's scheme, as the brand pack intends.

**Check.** `scripts/check_contrast.py` now covers 57 pairs, the navbar's text, icons, underline and focus ring on the dark frame included; 0 required pairs fail.

## D39. Typography (1.3.0)

**Scope.** Fonts, sizes, weights and line lengths only; no text, number or chart data changes.

**Typefaces.**
- **Headings: Source Serif 4.** Headings are page titles, section headings, card titles and the run name. The Miletus wordmark is set in Source Serif 4: weight about 600, optical size 20 (brand pack README and its `scripts/build_m.py`). The face is open-licensed (SIL OFL 1.1, Adobe, Reserved Font Name "Source"), so the headings use the logo's own face rather than a look-alike. One file is self-hosted: the Subhead optical size, Semibold, TrueType-flavoured WOFF2, 87.7 kB. Adobe made the Subhead size for text of about 20–40 px, which is the range of the headings and the size the wordmark was drawn at. The file comes unchanged from Adobe's npm package `source-serif` 4.5.1 (release 4.005), with its licence (`app/www/fonts/README.md`). The variable font (429 kB) was not used: one weight and one optical size are all the headings need.
- **Body, controls, tables, numbers, chart text: Inter 4.1**, as before. Numbers use tabular figures. Inter Medium (500, 114 kB, from the same official release) is added for labels; before, weight 500 fell back to 400.
- **"NZ" edition mark** in the navbar: Source Serif 4 at 25 px, on the wordmark's baseline.
- **Value-box labels stay in Inter.** At 13 px they are labels, not headings, and a 13 px semibold serif reads less clearly than Inter Medium.

**Scale.** The ratio is 1.25 from a 16 px body: 13 / 16 / 20 / 25 / 31 / 39 px for small text, body, h4, h3, h2 and h1.
- h5 (About's section headings) is 20 px, like h4, and h6 is 16 px.
- Page titles are h2. Glossary and Compare move from h3 to h2, so every page title is the same size.
- The run name is 25 px. Card titles and value-box numbers are 20 and 31 px.
- On phones, h1 and h2 step down one size (to 31 and 25 px), and the verdict sentence goes from 20 to 16 px.
- Every font size in the style rules is a step of the scale; `tests/test_brand.py` checks this.

**Weights and line height.** Body 400, labels 500 (form labels, buttons, tab labels, table headers, value-box labels), headings 600. Line height is 1.5 for body text and 1.2 for headings.

**Line length.** Body text is at most 30em wide. This was measured in Chromium at 1400 px on every page: the longest rendered line of any paragraph, list item or glossary entry is 74 characters (About), and the longest on the other pages is 65. The earlier `70ch` allowed 93–114 characters, because `ch` is the width of Inter's tabular "0", which is wider than an average letter.

**Charts.** Plotly text is Inter: titles 16 px, and ticks, legend, annotations, hover labels and the band subtitle 13 px. Before, the band subtitle was about 11 px and the annotations 11 px.

**Loading.** The fonts are served by the app and use the browser's default `font-display`. The loading screen now also waits for `document.fonts.ready` (at most 3 s), so the page is never shown in a fallback font. Locally the five files arrive about 0.6 s after the request.

## D40. What's new on the About page (1.3.1)

About lists one sentence per version: 1.0.0 first release; 1.1.0 the exact bands for lever pairs, within-strategy combinations and halfway slider values; 1.2.0–1.3.1 appearance, logo and wording with no change to results. Only changes to results or methods get detail there; versions that change neither share one line. The full detail stays in CHANGELOG.md, linked from the page. `tests/test_version.py` checks that every CHANGELOG version is listed, once.

## D41. Every result over the reporting window (1.3.1)

**Rule.** With a reporting window 2026–end shorter than 2050, the Results and Compare pages and the CSV downloads show the window's years and the window's totals only. The model still runs every year to 2050; the window is a reporting choice. With the 2050 window, every number is unchanged: the published metrics, the precomputed splits and bands.

**Shown for the window, and how.**
- **Annual charts** end at the window's last year: carbon with the Reference, budgets and annual uncertainty band; demand bands; life-cycle stages; materials; Compare's annual chart. Before, the later years were drawn and shaded.
- **Totals.** Value boxes, LoE, the verdict and the cumulative chart use window totals (D23's `window.view`). Per person and per dwelling, the band shares (the sum of the window's annual band values) and the All results table (`window.results`) do too.
- **The window's results use the paper's own definitions** (`pathways.metrics`), applied to the window's years:
  - sums of the annual values;
  - carbon without soil = carbon − soil;
  - mean dwelling size = floor area ÷ dwellings;
  - carbon per m² and per dwelling;
  - LoE = carbon ÷ budget;
  - stock vacancy and household size in the window's last year.
  
  `tests/test_window_outputs.py` checks that these formulas, applied to 2026–2050, give the published metrics (relative difference ≤ 1e-12).
- **Budget-use year.** The first year in which carbon since 2026 reaches the window's whole budget share. For a 2050 window this is D29 unchanged. For a shorter window it is that window's share: the sum of the yearly AR or AtP budgets, or your total budget × years ÷ 25. "Not by <end>" when it is not reached, which happens exactly when the window's LoE is below 1.
- **Lever contributions.** Each lever alone and the step-by-step waterfall are recomputed for the window. These are the same deterministic runs, read over the window's years.
- **The exact Shapley split** uses the paper's function on the window's values, computed on request as for custom runs (2ⁿ runs; about 22 s for ten levers). The precomputed splits cover 2026–2050 only, so for a shorter window they are not used.
- **Compare** waterfalls use the window on the Model page.
- **The acquired-rights note** gives the default and changed budgets for the window. The default budget is the Reference run's, checked equal to the flag's 2026–2050 value.

**Hidden for a shorter window, with the note "Available for 2026–2050 only."**
- **The uncertainty range of the window total, for precomputed bands.** The stored bands hold percentiles of the 2026–2050 totals and of each year, not the draws. Percentiles do not add over years, so a window total cannot be computed exactly from them. The annual band within the window is shown. The on-demand Monte Carlo, where offered, keeps every draw and gives the exact window band (D23).
- **Committed emissions after 2050.** They exist only after the full period.
- **Brownfield and replacement shares and households not formed.** They need quantities the annual table does not hold.
- **Model diagnostics.** These are the CSV-only fields.

**Downloads.** Every CSV (results, by year, demand bands, uncertainty band) starts with one line, beginning with `#`, that states the release, the run, the window and, for a shorter window, what is left out. Below that line, the annual tables hold the window's years only. Fields named after 2050 are named after the window's last year (e.g. `stock_vacancy_2035`, `floor_area_2027_2035_Mm2`). The run record's headline (`reporting_window`, carbon, LoE) and its own-budget part (`B_user_kt`, `LoE_user`) are for the window. The record still holds every setting, including your budget by year for 2026–2050, because it is an input needed to repeat the run. Two demand-band labels of the model's vocabulary name the whole period. 'Maintenance (B2, B4), 2026–2050' holds each year's maintenance, so for a shorter window it is labelled 2026–end. 'Surplus kept vacant (2050)' is booked in 2050 only (core bands.py, `rem[-1] = 1`) and is zero in every earlier year, so a shorter window leaves its rows out; `window.window_bands` checks that they are zero, so the window totals are unchanged. In the uncertainty-band CSV of a shorter window, the source column gives the run's own band source, because the annual percentiles shown are the run's precomputed ones (`precomputed_2050_only` is only the app's internal marker that no window-total band exists).

**Not a result.** The settings of a run (e.g. adoption "by2045" with a 2030 window) are shown as set.

## D42. "Where this run sits": floor area against carbon per m² (1.4.0)

**What it shows.** The new Results card plots each run as one point:
- x is the new floor area built in the reporting window, the sum of the annual `floor_area_Mm2` over 2026–end.
- y is the window's embodied carbon divided by that floor area. In kt ÷ Mm², this is kg CO2e per m².
- The carbon is the headline total (`window.view()['carbon_kt']`): materials (A1–A3), construction (A4–A5), soil carbon loss and maintenance (B2, B4) within the window. Committed emissions after 2050 are not included.
- So x × y is the window's total, and the faint rectangle from the origin to the point has that total as its area.
- For 2026–2050, y equals the model's own `carbon_per_m2_kg` metric (tests/test_where_it_sits.py).

**Budget curves.** Each budget curve is x × y = B, using the window budgets the value boxes and the annual chart use:
- acquired rights: solid red;
- ability to pay: dotted;
- your budget, if set: ink dash-dot.

Every point on a curve uses exactly that budget, so a point below a curve is within that budget.

**The Reference point.** It is the default Reference (no levers, default settings) over the same window. This is the same Reference line the annual chart shows.

**Compare.** The same chart shows one point per saved run, in the Compare colours:
- AR and AtP get one curve per distinct window budget. A changed completion rate, consent lag or carbon factors changes the AR budget (D3). When budgets differ, each curve names its runs.
- Your own budget is not drawn on Compare. The Compare table already gives its LoE.

**Numbers.** No new numbers: only the existing window values are combined. The tests check x × y against the headline total (relative 1e-9) and each curve against the budget the LoE uses.

## D43. The model diagram back on Getting Started, with the user's path marked (1.4.1)

**What.** Getting Started shows the detailed model diagram of 1.3.1 again, in place of the three steps of 1.4.0. The drawing is not redrawn. `model_svg()` still renders the 1.3.1 diagram byte for byte; this was checked against the 1.3.1 source. `model_svg(with_path=True)` moves that drawing down 40 units as one group and adds three things:
- a header line above the LEVERS column: "You choose: which levers, how far (Moderate → Theoretical Limit), how fast (full strength by 2030, 2035 or 2045)";
- under step 5, an arrow from step 5 to one result box (white, ink outline): "Result: embodied carbon 2026–2050 against the budget share you pick (LoE, budget-use year, uncertainty)";
- the strategy legend, moved to the new bottom.

The column headers and every other text are unchanged. `tests/test_start_text.py` checks this. Only the svg tag and the three legend entries of the 1.3.1 drawing are missing from the new one, and exactly one box and one arrow are added. The diagram's accessible name gives both added texts.

**Phones.** As in 1.4.0, below 948 px the diagram keeps 900 px, scrolls sideways in its box and shows "Scroll sideways to see the whole diagram.". Its 13-unit text is then about 9.6 px. Scaling the 1210-unit drawing down to a 375 px screen would make it about 3.5 px.

**Two ways to cut carbon.** The plot stays under the diagram with the same labels, caption and meaning. On desktop it is about 620 px wide, half the diagram. Its desktop layout is drawn in a 700-unit viewBox with text at 14–16 units, so that at that width every text is at least 12 px. Shrinking the 860-unit layout of 1.4.0 instead would give 9 px text. The label "Total carbon = floor area × carbon per m²" is set on three lines so that the budget curve does not cross it. The Avoid label sits 22 units above its arrow. In 1.4.0 the arrowhead touched that label, measured in Chromium against the exact arrowhead triangle. Phones keep the narrow layout, which has the key below the plot.

**About.** The copy of the diagram added in 1.4.0 is removed.

The results, the "Where this run sits" chart (D42) and every published number are unchanged.

## D44. Getting Started restored to the v1.3.1 version (1.4.2)

Getting Started is restored from git to its state at the v1.3.1 release (merge 6520ae9): the "How the model works" diagram with no additions. This replaces the Getting Started part of D43 and the explainers of 1.4.0: the three steps, the "You choose" line, the result box, the phone scroll hint and "Two ways to cut carbon". Restored means not redrawn: `model_svg`, the page markup, the styles and the Getting Started tests are the v1.3.1 source. The code, styles, contrast pairs and tests used only by the removed parts are deleted. About → How Miletus works is as in 1.3.1. The "Where this run sits" chart (D42) stays. The results and every published number are unchanged.

## D45. Reduction from Reference by driver: an LMDI split of floor area and carbon per m² (1.5.0)

**What.** Results and Compare split each run's change in embodied carbon from the Reference into two drivers:
- less floor area (sufficiency);
- less carbon per m² (efficiency).

The split is shown in kt CO2e for the reporting window, next to the floor area and carbon per m² scatter (D42; the card is now "Floor area and carbon intensity").

**Method.** The additive LMDI-I decomposition (Ang 2004) of C = A × I, where:
- A is the new floor area built in the reporting window (Mm²);
- I = C / A is its carbon per m²;
- C is the window's embodied carbon, the headline total.

The formulas:
- L = (C_run − C_ref) / (ln C_run − ln C_ref), with L = C_ref when C_run = C_ref;
- ΔC_A = L · ln(A_run / A_ref);
- ΔC_I = L · ln(I_run / I_ref).

Since ln(C_run / C_ref) = ln(A_run / A_ref) + ln(I_run / I_ref), ΔC_A + ΔC_I = C_run − C_ref exactly; LMDI-I leaves no residual, which is why Ang recommends it. The code is `miletus/decomposition.py`: a few lines on the window totals the app already shows, with no model code.

**Tests.** `tests/test_decomposition.py` checks that the two effects add up to the change within 1e-9 relative:
- for the four published scenarios, a custom run and a run with replacement High;
- for 2026–2050 and 2026–2030.

It also checks that the scatter and the bars use the same totals.

**Reference.** Both are the published Reference (`RunConfig()`) over the same window, the same point as the scatter shows. The lever contributions (single levers, waterfall, Shapley) start instead from the run's own settings with no levers. The two coincide for the published scenarios and for any run that changes only levers. For a run that also changes other options (replacement, carbon factors, completion rate and lag, absorption), the driver split also holds the effect of those options, while the lever contributions do not. This follows the brief, which asks for the scatter's totals.

**Reading the efficiency effect.** With a two-factor split of totals over a window, I is a cumulative intensity, so the efficiency effect also carries changes in when and what is built. Example, Avoid only at Ambitious (S1), 2026–2050:
- sufficiency −11 199.5 kt CO2e and efficiency +271.3 kt CO2e: carbon per m² rises from 241.87 to 245.26 kg CO2e/m².
- Timing gives about half of that rise. The Reference's own yearly intensities, weighted by this run's yearly floor area, give 243.60. Avoid builds proportionally more in the early years, when carbon per m² is higher: 2026 is 7.3 % of the window's floor area against 4.1 % in the Reference.
- Dwelling design gives the rest. From 2035 this run's yearly carbon per m² is about 1 % above the Reference's, because smaller dwellings carry more carbon per m².

Improve only at Ambitious (S3): sufficiency 0.0 exactly (L9 and L10 leave the floor area as it is) and efficiency −1 796.0 kt CO2e. The chart shows an effect that adds carbon as a grey bar left of zero, labelled with a plus sign, with "Increase in carbon" in the legend.

**Display.** On desktop the scatter and the bars each take half the card; on phones they are stacked, the scatter first. Each driver's or run's label sits on its own line above its bars, so the bars and their values keep the whole width on a phone. A Reference run shows a one-line note instead of the chart. The caption is "Split by LMDI decomposition (Ang 2004). The per-lever split is shown under Lever contributions." The y-axis tick labels of the scatter are moved 8 px left, so that the two 0 labels at the origin no longer touch; in 1.4.0 they did.

## D46. Formal wording across the interface (1.5.0)

**Rule.** Titles are descriptive noun phrases in sentence case. Body text is plain and neutral, with no second person and no questions; instructions are in direct form ("Select…", "Press Run…"). The budget the user enters is called the "user-defined budget" everywhere: in labels, charts, error messages, the settings table and the settings descriptions. Before this change it was called "your budget" in some places and "your own budget" in others. Scientific statements, numbers, citations and method text keep their content; only the wording changes. docs/TEXT_CHANGES.md (1.5.0, item 3) lists every change, before and after.

**Names kept.** The navigation page names (Getting Started, Model, Results, Compare, Glossary, About), "Policy Intervention Levers" and the scenario and level names are names, so they keep their capitals.

**Headings in About.** "How Miletus works" is now "Method". "How to cite" is now "Citation". The anchor #how-to-cite is kept, so links made before this change still open the section.

**Getting Started.** The page was restored to its v1.3.1 form in 1.4.2 (D44). Its headings and two labels in the diagram are now changed under this rule. The diagram itself, its layout and its colours are as in v1.3.1.
