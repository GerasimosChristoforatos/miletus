# Miletus

Miletus is an open platform for exploring how much carbon new housing will cause, and how far that carbon can be
cut. It is built on the model of the paper by Christoforatos (housing-carbon-pathways-nz, model v5.0.0). That model projects the
new residential floor area New Zealand will build from 2026 to 2050 and its embodied carbon: materials and
construction (A1-A5), soil carbon loss, and maintenance (B2/B4). It compares that carbon with a 2 °C carbon budget
for the sector, under two ways of sharing the global budget:

* **AR**: acquired rights, where the sector keeps its past share;
* **AtP**: ability to pay.

The result is the **level of exceedance (LoE)**: how many times the budget is used. Ten levers (L1-L10), from smaller
homes to cleaner cement, can be set at Reference, Moderate, Ambitious or the Theoretical Limit.

With every option at its default, Miletus reproduces the paper exactly. The tests check this on every push.

## Layers and tiers

| | |
|---|---|
| **Layer 1** | New Zealand (now) |
| **Layer 2** | European Union, from Eurostat (later) |
| **Layer 3** | Rest of the world (later) |
| **Tier 1** | Explore: change the options below and see the result |
| **Tier 2** | Adjust: bring your own data (later) |
| **Tier 3** | Full study: the complete offline model, including Monte Carlo |

Each country is a **country pack** (`packs/nz/`): its input data, where each file comes from and its licence, and its
settings. The model code (`miletus/core/`) holds no New Zealand values.

## Options (beta)

All other data stay fixed.

1. **Replacement** of existing dwellings: Low, Reference, High, Very high (sensitivity, not adopted), or a constant
   rate you set (0-1 % per year; a Miletus option, not in the paper).
2. **Completion**: the share of consented floor area that gets built and the months from consent to completion.
   **Adoption speed**: when the levers reach full strength (2030, 2035 = default, 2045, or any year 2028-2050).
3. **Carbon factors**: multipliers by house type (detached, townhouse, apartment) and stage (A1-A3, A4-A5, B2/B4).
   **Decarbonisation** on (the paper) or off (factors held at 2025 technology).
4. **Levers**: each lever at Reference, Moderate, Ambitious, TL, or a number between 0 (Reference) and 1 (Ambitious).
   The ready-made runs are also available: S1 Avoid, S2 Switch, S3 Improve, the Moderate and Ambitious Pathways,
   and TL.
5. **Budget view**: AR or AtP.

Changing the completion rate, the completion lag or the carbon factors also changes the AR budget, by the paper's
rule. The result then says so, and gives the old and the new budget.

Every result carries `flags`: whether the AR budget changed, every option set outside the range the paper tested,
whether a precomputed Monte Carlo band exists for the run, and whether a Miletus option (not in the paper) is on.
The Reference, the Moderate and Ambitious Pathways and TL come with their Monte Carlo band (`mc_band`). Every field
is described in [docs/RESULTS_SCHEMA.md](docs/RESULTS_SCHEMA.md).

```python
from miletus.run import run
r = run({'preset': 'pathway', 'preset_level': 'ambitious', 'ramp': 2040})
print(r.metrics['carbon_kt'], r.loe, r.flags)
```

One run takes about 3 s the first time (it builds the projection) and about 20 ms for each further lever setting.

## Run the app

The app has three pages: **Model and levers** (every option, with ready-made runs), **Results** (the flags, the
charts, each lever's effect and the downloads) and **About**. It calls the same `run(config)` as above, so its numbers
are the model's numbers.

### In the browser, with GitHub Codespaces (nothing to install)

A codespace is a computer in the cloud that GitHub lends you. Free accounts get a monthly allowance of hours.

1. Open https://github.com/GerasimosChristoforatos/miletus and sign in to GitHub.
2. Click the green **Code** button, open the **Codespaces** tab, and click **Create codespace on main**.
3. Wait until the setup finishes (a few minutes the first time: it installs Python and the pinned packages). The
   window looks like a code editor, with a **Terminal** panel at the bottom.
4. Click in the Terminal panel, type this one command and press Enter:

   ```bash
   python -m shiny run app/app.py --port 8000
   ```

5. A message offers to open the app in the browser: click **Open in Browser**. If you miss it, open the **Ports**
   tab next to the Terminal, find the row labelled **Miletus app** and click the globe icon. The first result
   appears after a few seconds.
6. When you have finished, stop the codespace so it does not use your hours: press Ctrl+C in the Terminal, then go
   to https://github.com/codespaces, click the **…** next to your codespace and choose **Stop codespace**. Your
   codespace is kept; next time, open it from the same page and start again at step 4. Choose **Delete** instead if
   you no longer need it.

### On your own computer

With Python 3.11 installed (as in [Run the tests](#run-the-tests)):

```bash
python3.11 -m venv .venv
```

```bash
.venv/bin/pip install -r requirements.txt
```

```bash
.venv/bin/python -m shiny run app/app.py --port 8000
```

Then open http://localhost:8000 in your browser. Press Ctrl+C in the terminal to stop the app.

## Deploy (Posit Connect Cloud)

The app deploys from this GitHub repository as it is; nothing else needs to be added.

- **Primary file:** `app/app.py`.
- **Python:** 3.11 (the default in the Python version menu at deployment).
- **Dependencies:** `requirements.txt` at the repository root; Connect Cloud reads it from there.

Steps:

1. Sign in at connect.posit.cloud and press **Publish**, then choose **Shiny**.
2. Choose this repository and the branch `main`.
3. Choose `app/app.py` as the primary file and Python 3.11, then press **Publish**.

Memory, measured with a clean install from `requirements.txt`:

| What | Memory (resident, per worker process) |
|---|---|
| The app started, no session (`MILETUS_ONDEMAND_MC=off`) | 0.22 GiB |
| Five sessions at once, each with a 10-lever run, the exact Shapley split (1,024 runs) and Compare with 3 runs | 0.24 GiB |
| Peak: then five more sessions, each with a run of the extended menu (a pair, Avoid, Switch, two custom values), so that every file of the extended menu is loaded (about 26 MB of it) | 0.26 GiB |
| The full uncertainty run on demand (5,000 draws, about 1 min) | about 2.3 GB, in a separate worker process that ends with the run |

Settings to choose in the content settings:

- **On-demand uncertainty: on locally, off when deployed.** When you run Miletus on your own computer it is on (the default). On the hosted app (Posit Connect Cloud, 1 GB), set `MILETUS_ONDEMAND_MC=off`. The page then shows no button and no queue. The precomputed bands are still shown (see "Which runs carry an exact band" below). For any other combination the Uncertainty card says that no band is available and which runs have one.
- **With 3 GB or more**, leave it on. Only one uncertainty run goes at a time on the host, across all sessions and worker processes (`miletus/mc_queue.py`). Others wait in line, see their place and an estimate, and start by themselves.
- **Max worker processes:** each worker process needs about 0.25 GiB. On the 1 GB plan, 2 workers fit (about 0.5 GiB together); they keep pages responsive while one session computes, but share the one CPU. With 4 GB, keep it at 4 or fewer, so that the one uncertainty run (about 2.3 GB) always fits beside them. The default is 10.
- The queue keeps its files in the system temporary folder. To use another folder, set `MILETUS_QUEUE_DIR`.
- **Visit counts:** the app counts anonymous visits and feature use with GoatCounter (site `gerasimos`; no cookies, no personal data; see About, Privacy). Each run also sends one event `run_combo/<settings code>`: the ramp and the lever levels only (for example `run_combo/by2035.L1m.L3t`), nothing else (D36). To turn this off, for example on a fork or a test server, set `MILETUS_ANALYTICS=off`. Visits from localhost are never counted.
- **Pause when idle:** after 3 minutes without input the page closes its session and shows "Paused to save resources — click to continue". With no session open, Posit stops the app after its idle timeout (5 s), so an open but unused tab costs no awake time. The same overlay replaces the grey screen when the server closes the connection (timeout, redeploy). A click reloads the page: the page address always holds the current settings, in the share-link encoding. Saved runs for Compare live in the session and are not restored; the overlay says so. Set `MILETUS_IDLE_MINUTES` to change the 3 minutes; 0 turns the pause off.
- **Reference values** (More results) are hidden until their primary sources are verified (CHANGELOG backlog). `MILETUS_REFERENCE_VALUES=on` shows them, with a note that the comparison is indicative only.

The app shows no Python error text to users. Errors go to the server log.

### Approximate uncertainty bands (tested, not shown)

Runs without an exact band could take a band scaled from the nearest exact one (D35). The method, the validation set and the decision rule were fixed before validation; the validation on GitHub Actions (`scripts/validate_approx_bands.py`, `.github/workflows/approx-bands.yml`, the full 5 000-draw Monte Carlo) failed the rule in every sub-case, so the app shows no approximate band. The results are in `precomputed/nz/validation/VALIDATION.md`.

### Which runs carry an exact band

Every band is the Monte Carlo of the published model, with its method and its 5 000 draws (D7, D20, D36). With every option other than the levers, the ramp and the budget view at its default:

- the published scenarios (Reference, Moderate and Ambitious Pathways, TL): the paper's own bands;
- every single lever, strategy group (Avoid L1–L5, Switch L6–L8, Improve L9–L10) and Pathway at moderate, ambitious or TL, with the levers at full strength by 2030, 2035 or 2045 (the first menu, 123 runs; D20);
- by 2035, with the other levers at Reference (the extended menu, 1 371 runs; D36):
  - every pair of levers at moderate, ambitious or TL (402 runs not already above);
  - every combination of three or more levers within one strategy group at those levels (939 runs);
  - each lever at a custom value of 0.25, 0.5 or 0.75 (the share of the way from Reference to TL; for L2 its Reference-to-Ambitious λ), only when the value matches exactly (30 runs).

Multi-lever runs among these also have their exact Shapley split precomputed. Any other run shows no band on the hosted app; run Miletus locally for a band on demand. The extended menu is stored compactly (`precomputed/nz/data/pathways/menu_ext/`: an index and one gzip CSV per group and kind), and a part is read only when a run first needs it.

### Bands for the combinations people run

Each run sends the anonymous event `run_combo/<settings code>` (the ramp and the lever levels only; `miletus/menu_ext.py`, `code()`). To give the most-run combinations without a band an exact one:

1. In GoatCounter (site `gerasimos`), Settings → Export → CSV, and download the export.
2. List the top ones without an exact band (it runs each to check): `python scripts/missing_bands.py export.csv --top 50`. Add `--write` to append them to `precomputed/nz/data/pathways/menu_ext/requested.txt`, then commit that file to a branch.
3. On that branch: Actions → **Monte Carlo menu, extended** → Run workflow, groups `requested`. It computes only those runs (the paper's method, 5 000 draws, with their Shapley split), keeps every other band as it is, and commits the new files to the branch. Open a pull request from it.

### Static fallback page

`docs/fallback/index.qmd` is a one-page summary for when the hosted app is paused: the four published scenarios (key numbers and two figures), what Miletus does, and how to cite it. Every number comes from the model's locked outputs: `scripts/build_fallback.py` checks their SHA-256 and refuses to write anything if one differs.

The page says the tool has used its free monthly hosting time and is back at the start of the next monthly period (the 10th of each month); there is no date to update.

- **Publish on Posit Connect Cloud:** New content → GitHub → this repository and branch → primary file `docs/fallback/index.qmd`. Connect Cloud renders the page with its own Quarto (1.8). The page has no code cells (`engine: markdown`): it uses only the committed `_numbers.md` and the two SVG figures, so no Python runs at render time. `docs/fallback/requirements.txt` holds no packages; it is there so Connect Cloud does not install the app's environment from the root `requirements.txt` for a static page. The Connect Cloud documentation does not say whether a requirements file is needed for a document without code, so this was not tested on the host.
- **Render locally (optional):** `quarto render docs/fallback/index.qmd` writes one self-contained HTML file (`docs/fallback/index.html`, not committed).
- **Rebuild the numbers and figures (only if the locked outputs change):** `python scripts/build_fallback.py`.

## Run the tests

Python 3.11 with the pinned versions:

```bash
python3.11 -m venv .venv
```

```bash
.venv/bin/pip install -r requirements.txt
```

```bash
.venv/bin/python -m pytest tests -q
```

The suite (about 1.5 minutes) checks:

* every published run that the options can express, and the lambda sweep, give exactly the paper's numbers;
* each option changes only the outputs it should, and matches the paper's own sensitivity results;
* invalid inputs are refused with a clear message;
* a byte-level lock: the paper's pipeline steps, run from Miletus, write files identical to the paper's, checked
  against the paper's own lock;
* the time of one full run.

The exact locks need an x86-64 CPU with AVX-512 (most recent Intel server CPUs). On other CPUs numpy adds numbers
in a different order, and some results differ in the last binary digit (at most 3e-14 relative), so the exact
locks fail there. The first line of the test output says whether your CPU is at that level (decision D18).

The precomputed inputs (carbon factors, the Reference Monte Carlo, AESA budgets and the pathway Monte Carlo bands)
are rebuilt offline, and checked byte for byte against the paper's published files, with:

```bash
.venv/bin/python scripts/build_precomputed_nz.py
```

The exact Shapley split of the Moderate and Ambitious Pathways and TL, which the app shows at once, is precomputed
with Miletus and checked line by line against the paper's `shapley.csv` (about 75 s):

```bash
.venv/bin/python scripts/build_shapley_nz.py
```

## How to cite

* Miletus NZ: Christoforatos, G. (2026). Miletus NZ, version 1.3.1. https://github.com/GerasimosChristoforatos/miletus (DOI to follow).
* The model: Christoforatos, G. (2026). housing-carbon-pathways-nz, version 5.0.0 (commit f8d21fb). https://github.com/GerasimosChristoforatos/housing-carbon-pathways-nz (Zenodo archive in preparation).
* The paper: Christoforatos, G. & Pickering, K. (in preparation). "Keeping housing within a 2 °C carbon budget is challenging, even at the theoretical limit" (working title).

The same in `CITATION.cff` (Miletus NZ, with the model and the paper as references).

## Records

* `docs/MODEL_MAP.md`: how the paper model works and what Miletus takes from it.
* `docs/DECISIONS.md`: every decision, dated.
* `miletus/core/PROVENANCE.md`: where the model code comes from and each change made to it.
* `packs/nz/sources.csv`: source and licence of every input file.

## Licence

Code: MIT. Miletus's own outputs and derived data: CC BY 4.0. Third-party input data keep their original licences (listed in docs/MODEL_MAP.md).

* `LICENSE`: MIT. The model code in `miletus/core/` keeps its own MIT notice (`miletus/core/LICENSE`).
* `LICENSE-DATA`: CC BY 4.0 for Miletus's own outputs and derived data (what it covers is listed there).
* Files copied unchanged from the model keep the model's data licence (`packs/nz/LICENSE-DATA`,
  `precomputed/nz/LICENSE-DATA`). Third-party input data, file by file: `packs/nz/sources.csv`.
