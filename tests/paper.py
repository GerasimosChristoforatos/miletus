"""Helpers for comparing Miletus results with the paper's published files (tests/fixtures/paper_v5.0.0)."""
import io
import json
import os

import pandas as pd

from conftest import FIX, REPO


def read(rel):
    """A paper CSV, read exactly (D10: float_precision='round_trip')."""
    return pd.read_csv(os.path.join(FIX, rel), float_precision='round_trip')


def as_written(metrics, columns):
    """The metrics as the paper's CSV writer would write and read them back (pandas to_csv -> read_csv round_trip):
    the comparison is then exact for numbers and equal for empty fields."""
    buf = io.StringIO()
    pd.DataFrame([{c: metrics[c] for c in columns}]).to_csv(buf, index=False)
    buf.seek(0)
    return pd.read_csv(buf, float_precision='round_trip').iloc[0]


def differences(row, metrics, columns):
    got = as_written(metrics, columns)
    out = []
    for c in columns:
        a, b = got[c], row[c]
        if not ((pd.isna(a) and pd.isna(b)) or a == b):
            out.append((c, a, b))
    return out


def aesa_results():
    with open(os.path.join(REPO, 'precomputed', 'nz', 'data', 'aesa', 'results.json')) as f:
        return json.load(f)


def as_table(df, columns):
    """A results table as the paper's CSV writer would write and read it back (pandas to_csv -> read_csv
    round_trip), so the comparison is exact (D10)."""
    buf = io.StringIO()
    df[list(columns)].to_csv(buf, index=False)
    buf.seek(0)
    return pd.read_csv(buf, float_precision='round_trip')
