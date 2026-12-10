# Country pack: New Zealand (`nz`)

All New Zealand input data for Miletus. Copied unchanged from housing-carbon-pathways-nz
v5.0.0 (commit f8d21fb) `data/`: the frozen inputs of 22 November 2026.

* `data/` – the input files the model reads (same names and layout as the paper's `data/`).
* `sources.csv` – one row per file: source, licence, where it was copied from, SHA-256.
* `LICENSE-DATA` – CC BY 4.0 for the paper's derived data; third-party files keep their own terms (see `sources.csv`).
* `settings.toml` – the NZ-specific model settings (added step by step in Step 1).

The paper's `data/build_*.py` scripts, which rebuild `data/derived/` from `data/raw/`,
are not copied: Miletus uses the frozen derived files. Some raw files listed in
`data/raw/MANIFEST.csv` are not redistributed by the paper (licence), so they are not here either.
