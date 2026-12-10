# Validation of the approximate uncertainty bands (D35)

Written by scripts/validate_approx_bands.py on GitHub Actions. Error = |approx − exact| / exact band width (p95 − p5), at the 5th and 95th percentile edges. Cumulative: carbon 2026–2050. Annual: annual carbon in 2030 and 2050. Rule (fixed before validation): median ≤ 5 % and max ≤ 15 %, for cumulative and annual.

Exact runs: the full Monte Carlo (5,000 draws), seed 35, 3.8 min, AVX-512 CPU: True.

| Sub-case | Runs | Cumulative median | Cumulative max | Annual median | Annual max | Shown |
|---|---|---|---|---|---|---|
| named levels, 2–4 levers | 28 | 0.3 % | 10.3 % | 0.2 % | 55.1 % | no (disabled) |
| named levels, 5–10 levers | 28 | 2.6 % | 39.2 % | 0.9 % | 153.6 % | no (disabled) |
| one custom slider value | 10 | 0.1 % | 4.8 % | 0.1 % | 35.0 % | no (disabled) |

Other quantities (median / max), shown only where they pass the same rule:

| Sub-case | Floor area | LoE AR | LoE AtP |
|---|---|---|---|
| named levels, 2–4 levers | 0.0 % / 10.5 % (not shown) | 0.3 % / 12.1 % (not shown) | 0.3 % / 11.8 % (not shown) |
| named levels, 5–10 levers | 1.4 % / 91.4 % (not shown) | 3.2 % / 51.1 % (not shown) | 2.2 % / 46.8 % (not shown) |
| one custom slider value | 0.0 % / 5.3 % (not shown) | 0.2 % / 7.3 % (not shown) | 0.1 % / 6.9 % (not shown) |

By group (cumulative median / max; annual median / max):

| Group | Cumulative | Annual |
|---|---|---|
| Leave-one-out, single levers (information) | 0.2 % / 28.2 % | 0.1 % / 53.7 % |
| Leave-one-out, multi-lever | 0.4 % / 29.4 % | 0.2 % / 39.5 % |
| Random multi-lever (20) | 1.5 % / 39.2 % | 1.4 % / 153.6 % |
| Custom slider values (10) | 0.1 % / 4.8 % | 0.1 % / 35.0 % |
