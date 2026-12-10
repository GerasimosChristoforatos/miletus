"""Your own carbon budget from a file (Step 4c): a CSV or Excel table with the columns year and budget_kt, one row for
every year 2026-2050, numbers >= 0. parse() reads and checks it and says exactly what is wrong; nothing is filled in,
rounded or replaced. template_csv() is the file to start from."""
from __future__ import annotations

import base64
import hashlib
import io
import math

import pandas as pd

from miletus.config import USER_BUDGET_YEARS

COLUMNS = ('year', 'budget_kt')
YEARS = list(range(USER_BUDGET_YEARS[0], USER_BUDGET_YEARS[1] + 1))
MAX_BYTES = 1_000_000


def template_csv() -> str:
    """The template: every year 2026-2050 with an empty budget_kt column to fill in."""
    return 'year,budget_kt\n' + ''.join(f'{y},\n' for y in YEARS)


def _table(data: bytes, filename: str) -> pd.DataFrame:
    name = (filename or '').lower()
    if name.endswith(('.xlsx', '.xlsm')):
        try:
            return pd.read_excel(io.BytesIO(data), sheet_name=0, dtype=object, engine='openpyxl')
        except Exception as e:                          # noqa: BLE001 (any unreadable workbook)
            raise ValueError('The Excel file could not be read. Save it as .xlsx or CSV (see the template).')
    if name.endswith(('.csv', '.txt')):
        try:
            text = data.decode('utf-8-sig')
        except UnicodeDecodeError:
            raise ValueError('The CSV file is not UTF-8 text.')
        if not text.strip():
            raise ValueError('The file is empty. Use the template: the columns year and budget_kt, one line per year '
                             '2026–2050.')
        try:
            return pd.read_csv(io.StringIO(text), dtype=str, keep_default_na=False, skipinitialspace=True)
        except Exception:                               # noqa: BLE001 (any unreadable text)
            raise ValueError('The CSV file could not be read as a table. Use the template: the columns year and '
                             'budget_kt, separated by commas.')
    raise ValueError('Upload a .csv or .xlsx file.')


def _number(x):
    if isinstance(x, bool) or x is None:
        return None
    if isinstance(x, (int, float)):
        return float(x)
    t = str(x).strip()
    if not t:
        return None
    try:
        return float(t)
    except ValueError:
        return None


def parse(data: bytes, filename: str) -> dict:
    """{year: kt} for 2026-2050 from an uploaded file, or ValueError listing every problem found."""
    if len(data) > MAX_BYTES:
        raise ValueError(f'The file is larger than {MAX_BYTES // 1000} kB.')
    df = _table(data, filename)
    cols = {str(c).strip().lower(): c for c in df.columns}
    missing = [c for c in COLUMNS if c not in cols]
    if missing:
        raise ValueError(f'Column(s) missing: {", ".join(missing)}. The file needs the columns year and budget_kt '
                         '(see the template).')
    errors, out, seen = [], {}, set()
    for i, row in df.iterrows():
        line = i + 2                                    # the header is line 1
        y_raw, v_raw = row[cols['year']], row[cols['budget_kt']]
        if all(str(x).strip() in ('', 'nan', 'None') for x in (y_raw, v_raw)):
            continue                                    # an empty line
        y = _number(y_raw)
        if y is None or not float(y).is_integer():
            errors.append(f'line {line}: year "{y_raw}" is not a year')
            continue
        y = int(y)
        if y not in YEARS:
            errors.append(f'line {line}: year {y} is outside {YEARS[0]}-{YEARS[-1]}')
            continue
        if y in seen:
            errors.append(f'line {line}: year {y} appears twice')
            continue
        seen.add(y)
        v = _number(v_raw)
        if v is None or not math.isfinite(v):
            errors.append(f'line {line}: budget_kt "{v_raw}" for {y} is not a number')
            continue
        if v < 0:
            errors.append(f'line {line}: budget_kt for {y} is negative ({v:g})')
            continue
        out[y] = v
    absent = [y for y in YEARS if y not in seen]
    if absent:
        errors.append('years missing: ' + ', '.join(map(str, absent)))
    if not errors and sum(out.values()) <= 0:
        errors.append('the budget is zero in every year')
    if not errors and not math.isfinite(math.fsum(out.values())):
        errors.append('the total is too large to compute')
    if errors:
        shown = errors[:5] + ([f'and {len(errors) - 5} more'] if len(errors) > 5 else [])
        hint = (' Numbers need a decimal point, not a comma, and columns are separated by commas.'
                if any('is not a number' in x for x in errors) else '')
        raise ValueError('The budget file has problems: ' + '; '.join(shown) + '.' + hint)
    return {y: out[y] for y in YEARS}


def attachment(data: bytes, filename: str) -> dict:
    """The uploaded file as the run record keeps it: name, SHA-256 and the bytes (base64)."""
    return dict(filename=filename, sha256=hashlib.sha256(data).hexdigest(), bytes=len(data),
                content_base64=base64.b64encode(data).decode('ascii'))
