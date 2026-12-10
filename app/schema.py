"""Labels and help text for result fields, read from docs/RESULTS_SCHEMA.md (the one source of field meanings).

Every table row `| `field` (, `field2` ...) | label (/ label2 ...) | unit | meaning |` becomes
{field: Field(label, unit, meaning, section, shown)}. A field is shown in the app unless its meaning is marked
*Paper diagnostic* or its section heading is marked *(CSV only)* (the rule stated in the schema's conventions)."""
from __future__ import annotations

import functools
import os
import re
from dataclasses import dataclass

SCHEMA = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'docs', 'RESULTS_SCHEMA.md')


@dataclass(frozen=True)
class Field:
    name: str
    label: str
    unit: str
    meaning: str
    section: str
    shown: bool


def _plain(text):
    """Markdown -> plain text: code spans, bold and italics dropped."""
    text = re.sub(r'`([^`]*)`', r'\1', text)
    text = re.sub(r'\*\*([^*]+)\*\*', r'\1', text)
    return re.sub(r'\*([^*]+)\*', r'\1', text).strip()


@functools.lru_cache(maxsize=1)
def fields() -> dict:
    out, section, csv_only = {}, '', False
    with open(SCHEMA, encoding='utf-8') as fh:
        for line in fh:
            if line.startswith('#'):
                csv_only = '(CSV only)' in line
                section = _plain(line.lstrip('#').replace('*(CSV only)*', ''))
                continue
            if not line.startswith('| `'):
                continue
            cells = [c.strip() for c in line.strip().strip('|').split('|')]
            if len(cells) != 4:
                raise ValueError(f'RESULTS_SCHEMA.md: a field row needs 4 columns: {line.strip()[:80]}')
            names = re.findall(r'`([^`]+)`', cells[0])
            labels = [x.strip() for x in cells[1].split(' / ')]
            if len(labels) != len(names):
                raise ValueError(f'RESULTS_SCHEMA.md: {len(names)} fields but {len(labels)} labels: {cells[0]}')
            shown = not csv_only and 'Paper diagnostic' not in cells[3]
            for n, lab in zip(names, labels):
                out.setdefault(n, Field(n, lab, _plain(cells[2]), _plain(cells[3]), section, shown))
    return out


def label(name):
    """The page label (neutral wording, content.neutral)."""
    from content import neutral
    f = fields().get(name)
    return name if f is None else neutral(f.label)


def help_text(name):
    """The page help text (neutral wording, content.neutral); the schema document keeps its own wording."""
    from content import neutral
    f = fields().get(name)
    return '' if f is None else neutral(f.meaning)


def unit(name):
    f = fields().get(name)
    return '' if f is None else f.unit


def shown(name):
    f = fields().get(name)
    return f is not None and f.shown


THIN = '\u202f'


def tnum(v, digits=0):
    """A number as the pages show it: the thousands separated by a narrow no-break space (U+202F, a thin space that
    never breaks a number across lines). CSV downloads keep plain numbers (miletus/record.py)."""
    return f'{v:,.{digits}f}'.replace(',', THIN)
