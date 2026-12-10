"""Words and the model diagram of the app (display only). Numbers quoted in the text are read from run() at start-up,
never typed in; the lever descriptions and sources are the paper's Table 1 (packs/nz/data/reports/LEVERS_TABLE_MAIN.*).
"""
from __future__ import annotations

import csv
import functools
import os
import re

import charts as CH

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TABLE = os.path.join(REPO, 'packs', 'nz', 'data', 'reports', 'LEVERS_TABLE_MAIN')
BASED_ON = ('the analysis in Christoforatos & Pickering (2027), “Keeping housing within a 2 °C carbon budget is '
            'challenging, even at the theoretical limit” (working title), currently under review.')


# ---------------------------------------------------------------- the paper's Table 1 ----
@functools.lru_cache(maxsize=1)
def lever_table():
    """{lever: dict(name, strategy, what, reference, ambitious, tl, sources)} from the paper's Table 1, and the
    footnotes {mark: text}."""
    rows = {}
    with open(TABLE + '.csv', newline='', encoding='utf-8') as f:
        for r in csv.DictReader(f):
            L, name = r['Lever'].split(' ', 1)
            tl_col = [k for k in r if k.startswith('Theoretical Limit')][0]
            rows[L] = dict(name=name, strategy=r['PAS 2080'], what=r['What it changes'],
                           reference=r['Reference (current practice held)'],
                           ambitious=r['Ambitious (documented frontier)'], tl=r[tl_col], sources=r['Sources'])
    notes = {}
    with open(TABLE + '.md', encoding='utf-8') as f:
        for line in f:
            m = re.match(r'^([⁰¹²³⁴⁵⁶⁷⁸⁹]+)\s+(.*)$', line.strip())
            if m:
                notes[m.group(1)] = m.group(2)
    return rows, notes


def level_meaning(L, level):
    """The Table 1 text of a level, its footnote marks given as numbered references."""
    rows, _ = lever_table()
    r = rows[L]
    return value_with_refs(L, level, {'reference': r['reference'], 'moderate': 'Midpoint of the Reference and Ambitious',
                                      'ambitious': r['ambitious'], 'tl': r['tl']}.get(level, ''))


# ---------------------------------------------------------------- numbered references ----
# The full entries and which level each source supports are in the pack (packs/<pack>/references.md, copied word for
# word from the model's reference list). Numbers: once per source, in order of first appearance (L1 ... L10, each
# lever's Sources column, then its footnotes); the same number everywhere. FOOTNOTE_SOURCES gives each Table 1
# footnote's source by its short form, as the footnote cites it (checked against the footnote text in the tests).
FOOTNOTE_SOURCES = {'⁸': ('Horup et al. 2025',), '⁹': ('OECD 2024',), '¹⁰': ('DCLG 2010',),
                    '¹¹': ('Kanafani et al. 2023',), '¹²': ('City of Oslo Climate Agency 2025',),
                    '¹³': ('IEA 2022', 'IEA 2023')}
MARK = re.compile(r'[⁰¹²³⁴⁵⁶⁷⁸⁹]+')
LEVEL_KEY = {'Reference': 'reference', 'Ambitious': 'ambitious', 'TL': 'tl'}


def _md_table(text, heading):
    part = text.split(heading, 1)[1].split('\n## ', 1)[0]
    rows = [l for l in part.splitlines() if l.startswith('|')]
    out = []
    for l in rows[2:]:
        out.append([c.strip() for c in l.strip().strip('|').split(' | ')])
    return out


@functools.lru_cache(maxsize=1)
def pack_references():
    """(entries {key: (short form, entry)}, levels {(lever, level): [keys]}) from packs/<pack>/references.md."""
    import miletus.core  # noqa: F401
    import _paths
    path = os.path.join(os.path.dirname(_paths.DATA_DIR), 'references.md')
    with open(path, encoding='utf-8') as f:
        text = f.read()
    entries = {k: (short, entry) for k, short, entry in _md_table(text, '## Entries')}
    levels = {(L, lv): keys.split() for L, lv, keys, _ in _md_table(text, '## Sources of each level')}
    return entries, levels


def _keys_of(short):
    """The entry keys of a short form (one short form can name two entries, e.g. 'IEA 2022')."""
    keys = [k for k, (s, _) in pack_references()[0].items() if s == short]
    if not keys:
        raise KeyError(f'no reference entry for "{short}" in the pack (packs/<pack>/references.md)')
    return keys


def _lever_sources(L):
    rows, _ = lever_table()
    return [x.strip() for x in rows[L]['sources'].split(';') if x.strip()]


@functools.lru_cache(maxsize=1)
def references():
    """[entry key] in reference-number order (number = index + 1)."""
    rows, _ = lever_table()
    out = []
    for L in rows:
        marks = MARK.findall(' '.join(rows[L][k] for k in ('reference', 'ambitious', 'tl')))
        shorts = _lever_sources(L) + [x for m in marks for x in FOOTNOTE_SOURCES.get(m, ())]
        for k in [k for x in shorts for k in _keys_of(x)] + [k for (L2, _), ks in pack_references()[1].items()
                                                              if L2 == L for k in ks]:
            if k not in out:
                out.append(k)
    return out


def reference_entries():
    """[(number, full entry)] for the About page."""
    e = pack_references()[0]
    return [(i, e[k][1]) for i, k in enumerate(references(), 1)]


def ref_no(key):
    return references().index(key) + 1


def cite_keys(keys):
    return ' '.join(f'[{n}]' for n in sorted({ref_no(k) for k in keys}))


def cite(shorts):
    return cite_keys([k for x in shorts for k in _keys_of(x)])


def level_refs(L, level):
    """'[n]' for the sources the pack names for this level (empty if none)."""
    return cite_keys(pack_references()[1].get((L, level), []))


def value_with_refs(L, level, text):
    """A Table 1 value without its footnote mark, followed by the numbered references of its level."""
    text = MARK.sub('', text).strip()
    refs = level_refs(L, level)
    return f'{text} {refs}' if refs else text


def lever_refs(L):
    """'[n] [m]' for the lever's Sources column."""
    return cite(_lever_sources(L))


def lever_notes(L):
    """[(levels, footnote text, refs)] for the footnoted values of a lever; a footnote shared by levels is given once."""
    rows, notes = lever_table()
    by = {}
    for k, name in (('reference', 'Reference'), ('ambitious', 'Ambitious'), ('tl', 'TL')):
        for m in MARK.findall(rows[L][k]):
            if m in notes:
                by.setdefault(m, []).append(name)
    return [(', '.join(v), notes[m], cite(FOOTNOTE_SOURCES.get(m, ()))) for m, v in by.items()]


# ---------------------------------------------------------------- neutral wording ----
# Help texts written for the documentation (docs/RESULTS_SCHEMA.md, the RunConfig field descriptions) say "the paper";
# on the pages they read neutrally. Exact phrases, applied in this order; the documentation, the run record and the
# CSV keep their wording (provenance). tests/test_app_text.py checks that no page text says "paper".
NEUTRAL = (
    ("The paper's name for the run where it is one of the paper's runs", "The run's name where it is one of the "
                                                                          "published reference runs"),
    ("Defaults are the paper's Reference", "Defaults are the Reference"),
    ("the paper's \"Unconsented additions\"", "\"Unconsented additions\""),
    ("(the paper scales all stages together)", "(all stages scaled together)"),
    ("the paper's Low, Reference, High and Very High paths", "the Low, Reference, High and Very High paths"),
    ("An option the paper does not have is on", "A Miletus option is on"),
    ("Outside the paper's tested range", "Outside the tested range"),
    ("the range the paper tested", "the tested range"),
    ("the paper's tested range", "the tested range"),
    ("the paper's default", "the default"),
    ("the paper's pathways/", "the published pathways/"),
    ("a Miletus option, not in the paper", "a Miletus option"),
    ("For scale: the paper's Low is", "For scale: Low is"),
    ("(paper: ", "(default: "),
    ("is the paper default", "is the default"),
    ("(the paper's lambda)", "(λ)"),
)


def neutral(text):
    """The page wording of a documentation text (NEUTRAL)."""
    for a, b in NEUTRAL:
        text = text.replace(a, b)
    return text


# ---------------------------------------------------------------- edition ----
@functools.lru_cache(maxsize=1)
def edition():
    """(code, name) of the edition, from the active pack's settings ([edition] in packs/<pack>/settings.toml)."""
    import miletus.core  # noqa: F401
    import _pack
    return _pack.get('edition.code'), _pack.get('edition.name')


def edition_title():
    return f'Miletus {edition()[0]}'


def edition_line():
    code, name = edition()
    return f'Miletus {code} — the {name} edition of Miletus.'


# ---------------------------------------------------------------- About ----
ABOUT_WHAT = ('Miletus is an open platform to explore how much embodied carbon new housing in New Zealand will cause '
              'from 2026 to 2050, and how policy levers can bring it within a fair-share carbon budget. It runs the '
              'published model unchanged and lets you change its options and levers; every setting outside the '
              'published analysis is marked as exploratory. The first layer covers New Zealand now; layers for the '
              'European Union and the world will follow.')
ABOUT_LINKS = (
    ('Miletus repository: GerasimosChristoforatos/miletus', 'https://github.com/GerasimosChristoforatos/miletus'),
    ('Model repository: GerasimosChristoforatos/housing-carbon-pathways-nz',
     'https://github.com/GerasimosChristoforatos/housing-carbon-pathways-nz'),
    ('Zenodo DOI: [placeholder]', None),
)
REFERENCES_NOTE = ('The sources of the lever levels, numbered in order of first appearance (L1 to L10); the same number '
                   'marks the same source on every page. Entries as in the model’s reference list (version 5.0.0).')
LICENCE = 'Code: MIT licence. Data and outputs: CC BY 4.0.'
ACKNOWLEDGEMENTS = ('The authors acknowledge funding from two sources: the New Zealand Ministry of Business, Innovation '
                    'and Employment, under the Āmiomio Aotearoa project – Circular Economy for the Wellbeing of New '
                    'Zealand hosted by The University of Waikato (UOWX 2004), and the Building Research Levy.')


# ---------------------------------------------------------------- levers ----
LEVERS_HELP = ('Set each lever to a named level, or to Custom: a share of the way from the Reference (0 %) to the '
               'Theoretical Limit (100 %), year by year. L2 (vacancy) is the exception: its Custom setting runs from '
               'the Reference to Ambitious. Custom settings between the named levels are exploratory.')


# ---------------------------------------------------------------- overbuild absorption ----
ABSORPTION_HELP = ('The size of the surplus is fixed by the census, stock and consent data (dwellings built since the '
                   '2023 census, or already in the consent pipeline, beyond household demand); this option only sets '
                   'when it is taken up. Each surplus dwelling taken up is '
                   'one new dwelling not built. The carbon budgets do not change (they are built from past building '
                   'only). A run with another timing than 2035 has no uncertainty band: the Monte Carlo was set up '
                   'with the 2035 rule. By 2030, by 2045 and never were published for the Reference without levers '
                   'only; with levers or another year the run is exploratory.')

# ---------------------------------------------------------------- your own budget ----
USER_BUDGET_HELP = ('Your own budget is a Miletus option: the run is marked exploratory. A total is spread evenly over '
                    'the 25 years on the annual chart (labelled so); a shorter reporting window takes its share of the '
                    'years. A file needs the columns year and budget_kt with a number of at least 0 for every year '
                    '2026–2050; it is checked, never filled in, and kept in the run record. The acquired-rights and '
                    'ability-to-pay budgets are still shown beside it.')

# ---------------------------------------------------------------- material chart ----
# Every run is split by material (miletus/materials.py, D24) except runs with L8, which have no material composition.
MATERIAL_UNAVAILABLE = ('Material breakdown is not shown for runs with L8 (material carbon): L8 lowers material carbon '
                        'through one ratio on all materials together (a quantile of case-study ratios), with no '
                        'material composition, so a split would need a new assumption. See carbon by life-cycle '
                        'stage.')


# ---------------------------------------------------------------- setting flag ----
SETTING_LABEL = {
    'validated': 'Validated setting (matches the published reference analysis)',
    'exploratory': 'Exploratory setting (outside the tested range / Miletus option)',
}


# ---------------------------------------------------------------- glossary ----
GLOSSARY = [
    ('Embodied carbon', 'The greenhouse gases released to make the materials of new homes (A1–A3), to transport them '
     'and build (A4–A5), by the soil disturbed on the site, and by maintenance and replacement of parts (B2, B4) up '
     'to 2050. In kt CO2e (thousand tonnes of CO2 equivalent).'),
    ('Carbon budget', 'The share of the global 2 °C carbon budget allotted to new housing in New Zealand, 2026–2050, '
     'by an absolute environmental sustainability assessment (AESA).'),
    ('AR, acquired rights', 'A way of sharing the global budget: each sector keeps the share of emissions it had in '
     'the past (grandfathering).'),
    ('AtP, ability to pay', 'A way of sharing the global budget by wealth: richer countries get a smaller share. It '
     'gives New Zealand a much smaller budget than AR.'),
    ('LoE, level of exceedance', 'Carbon divided by the budget. 1 means the budget is used exactly; 2.6 means 2.6 '
     'times the budget. Below 1 is within the budget.'),
    ('Further cut needed', 'How much more carbon must fall to meet the budget: 1 − 1/LoE.'),
    ('Reference', 'Current practice held: the projection with no lever applied.'),
    ('Moderate / Ambitious', 'Ambitious is a documented frontier (a value achieved somewhere, an official projection '
     'or a published scenario); Moderate is half-way between the Reference and Ambitious.'),
    ('TL, Theoretical Limit', 'The most extreme value of each lever that is physically possible while the housing '
     'system still works. A thought experiment, not a target.'),
    ('λ (lambda)', 'A lever setting between the Reference (0) and Ambitious (1); used by the Custom setting of L2.'),
    ('Custom (Reference → TL)', 'A lever setting a share of the way from the Reference (0 %) to the Theoretical '
     'Limit (100 %), year by year; every lever except L2. Settings between the named levels are exploratory.'),
    ('Avoid / Switch / Improve', 'The PAS 2080 strategies: Avoid building floor area (L1–L5), Switch to lower-carbon '
     'land and materials (L6–L8), Improve construction and production (L9, L10).'),
    ('Adoption ramp', 'How fast the levers reach full strength: by 2030, by 2035 (the default) or by 2045, or a year you '
     'choose. Before that year a lever acts only in part.'),
    ('Demand bands', 'Why new floor area is built: population growth, household-size change, extra space beyond what '
     'occupants need, vacancy, net replacement of existing dwellings and market balance. Maintenance is carbon only.'),
    ('Committed emissions', 'Carbon that the homes built in 2026–2050 will cause after 2050 (later maintenance and end '
     'of life). Shown as a range beside the total, not added to it.'),
    ('Monte Carlo band', 'The spread of results when the uncertain inputs (population, dwelling size, completion rate, '
     'carbon factors, replacement) vary together over 5,000 draws; the band shows the 5–95 % and 25–75 % ranges.'),
    ('Shapley split', 'An order-free way to share the carbon saved among levers that act together: each lever gets '
     'its average contribution over every order in which the levers could be added.'),
]


# ---------------------------------------------------------------- the model diagram ----
def _box(x, y, w, h, title, lines, fill, stroke, title_col='#1A1A1A', size=15):
    out = [f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="10" fill="{fill}" stroke="{stroke}" stroke-width="1.5"/>',
           f'<text x="{x + 14}" y="{y + 24}" font-size="{size}" font-weight="700" fill="{title_col}">{title}</text>']
    for i, t in enumerate(lines):
        out.append(f'<text x="{x + 14}" y="{y + 45 + 18 * i}" font-size="13" fill="#3A3A3A">{t}</text>')
    return '\n'.join(out)


def _arrow(x1, y1, x2, y2, col='#6E6E6E'):
    return (f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{col}" stroke-width="2" '
            f'marker-end="url(#arr)"/>')


def _chip(x, y, text, fill, w=None):
    w = w or 14 + 7.6 * len(text)
    r, g, b = (int(fill.lstrip('#')[i:i + 2], 16) / 255 for i in (0, 2, 4))
    lin = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in (r, g, b)]
    dark = 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2] < 0.25     # white text where it reads better
    return (f'<rect x="{x}" y="{y}" width="{w:.0f}" height="26" rx="13" fill="{fill}"/>'
            f'<text x="{x + 10}" y="{y + 18}" font-size="13" font-weight="600" '
            f'fill="{"#FFFFFF" if dark else "#1A1A1A"}">{text}</text>'), w


def model_svg():
    """Inputs (five groups) -> five stages -> results, with the ten levers where they act."""
    p = CH.palette()
    st = p['strategies']
    W, H = 1250, 625
    ink, muted = CH.INK, CH.MUTED
    inputs = [('People and households', ['population projection', 'living arrangements']),
              ('Existing stock', ['dwellings, vacancy', 'demolition, replacement']),
              ('Construction', ['consents, completion', 'dwelling size, design']),
              ('Carbon per m²', ['NZ case-study LCAs', 'decarbonisation paths']),
              ('Budget', ['global 2 °C budget', 'shared to NZ housing (AESA)'])]
    stages = [('1  Households', ['people ÷ household size']),
              ('2  Dwellings to build', ['households + vacancy', '+ replacement − stock']),
              ('3  New floor area', ['dwellings × size per dwelling']),
              ('4  Embodied carbon', ['floor area × carbon per m²', '+ soil, maintenance']),
              ('5  Boundary check', ['carbon ÷ budget = LoE'])]
    levers = [[('L1 Household size', st['avoid'])],
              [('L2 Vacancy', st['avoid']), ('L3 Building lifetime', st['avoid'])],
              [('L4 Extra space', st['avoid']), ('L5 Occupancy density', st['avoid'])],
              [('L6 Brownfield', st['switch']), ('L7 Soil', st['switch']), ('L8 Materials', st['switch']),
               ('L9 Construction', st['improve']), ('L10 Production', st['improve'])],
              []]
    y0, dy, h = 52, 104, 78
    xi, wi, xs, ws, xl = 20, 250, 340, 300, 690
    out = [f'<svg viewBox="0 0 {W} {H}" width="100%" role="img" aria-label="How the model works" '
           f'xmlns="http://www.w3.org/2000/svg" style="max-width:{W}px;font-family:Arial,Helvetica,sans-serif">',
           '<defs><marker id="arr" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" '
           f'orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" fill="{muted}"/></marker></defs>',
           f'<text x="{xi}" y="30" font-size="14" font-weight="700" fill="{muted}">INPUTS (published data)</text>',
           f'<text x="{xs}" y="30" font-size="14" font-weight="700" fill="{muted}">THE MODEL, YEAR BY YEAR 2026–2050</text>',
           f'<text x="{xl}" y="30" font-size="14" font-weight="700" fill="{muted}">LEVERS (where each acts)</text>']
    for i, (t, ls) in enumerate(inputs):
        y = y0 + i * dy
        out.append(_box(xi, y, wi, h, t, ls, '#F4F4F4', '#BDBDBD'))
        out.append(_arrow(xi + wi + 4, y + h / 2, xs - 6, y + h / 2))
    for i, (t, ls) in enumerate(stages):
        y = y0 + i * dy
        out.append(_box(xs, y, ws, h, t, ls, '#FFFFFF', ink))
        if i < len(stages) - 1:
            out.append(_arrow(xs + ws / 2, y + h + 2, xs + ws / 2, y + dy - 4))
        x = xl
        row_y = y + h / 2 - 13 if len(levers[i]) <= 2 else y + 4
        for j, (lab, col) in enumerate(levers[i]):
            if len(levers[i]) > 2 and j == 3:
                x, row_y = xl, row_y + 36
            chip, w = _chip(x, row_y, lab, col)
            out.append(chip)
            x += w + 8
        if levers[i]:
            out.append(f'<line x1="{xs + ws}" y1="{y + h / 2}" x2="{xl - 6}" y2="{y + h / 2}" stroke="{muted}" '
                       f'stroke-width="1.5" stroke-dasharray="4 4"/>')
    # boundary check: the AR / AtP choice, then the results
    y = y0 + 4 * dy
    pb = p['boundaries']
    c1, w1 = _chip(xl, y + h / 2 - 13, 'AR  acquired rights', pb['acquired_rights'])
    c2, _ = _chip(xl + w1 + 8, y + h / 2 - 13, 'AtP  ability to pay', pb['ability_to_pay'])
    out += [f'<line x1="{xs + ws}" y1="{y + h / 2}" x2="{xl - 6}" y2="{y + h / 2}" stroke="{muted}" '
            f'stroke-width="1.5" stroke-dasharray="4 4"/>', c1, c2,
            f'<text x="{xl}" y="{y + h / 2 - 22}" font-size="12" fill="{muted}">your choice of budget</text>']
    xr, wr, yr = 1050, 185, y0 + 2 * dy - 30
    out.append(_box(xr, yr, wr, 190, 'Results', ['carbon 2026–2050', 'LoE against AR, AtP', 'floor area, dwellings',
                                                  'by demand band', 'each lever’s share', 'uncertainty band'],
                    '#FFF7EC', CH.run_colour('pathway-ambitious')))
    out.append(f'<path d="M{xs + ws / 2},{y + h + 2} L{xs + ws / 2},{y + h + 22} L{xr + wr / 2},{y + h + 22} '
               f'L{xr + wr / 2},{yr + 196}" fill="none" stroke="{muted}" stroke-width="2" marker-end="url(#arr)"/>')
    leg = [('Avoid', st['avoid']), ('Switch', st['switch']), ('Improve', st['improve'])]
    x = xl
    for lab, col in leg:
        out.append(f'<rect x="{x}" y="{H - 18}" width="14" height="14" rx="3" fill="{col}"/>'
                   f'<text x="{x + 20}" y="{H - 6}" font-size="12" fill="{ink}">{lab}</text>')
        x += 90
    out.append('</svg>')
    return '\n'.join(out)


# ---------------------------------------------------------------- the verdict ----
BUDGET_NAME = {'AR': 'acquired-rights', 'AtP': 'ability-to-pay', 'user': 'your own'}


def verdict(r, budget, band=None, name=None):
    """One or two plain sentences built from the run's numbers over its reporting window (miletus/window.py), for
    the budget view `budget` ('AR', 'AtP' or 'user'); with the Monte Carlo band `band` for that window (any source),
    the share of draws within the budget. `name`: the run's display name."""
    from miletus import window as WV
    v = WV.view(r)
    if v['B_kt'].get(budget) is None:
        budget = r.config.budget
    loe, b = v['LoE'][budget], v['B_kt'][budget]
    cut = v['remaining_reduction'][budget]
    what = name
    if what is None:
        what = 'This run' if r.run_label.startswith('custom') else {
            'REF': 'The Reference', 'TL': 'The Theoretical Limit'}.get(r.run_label, 'This run')
        if r.run_label.startswith('pathway-'):
            what = 'This pathway'
    s = f'{what} emits {v["carbon_kt"]:,.0f} kt CO2e in {v["years"]}, '
    label = BUDGET_NAME[budget] + ' budget'
    if loe is None:
        return s + f'and {label} is zero in this window.'
    if loe > 1:
        s += f'{loe:.1f} times {"the " if budget != "user" else ""}{label} ({b:,.0f} kt). To fit, carbon must fall a ' \
             f'further {100 * cut:.0f} %.'
    else:
        s += (f'{100 * loe:.0f} % of {"the " if budget != "user" else ""}{label} ({b:,.0f} kt): within the budget, '
              f'with {b - v["carbon_kt"]:,.0f} kt to spare.')
    band = band or {}
    q = band.get(f'LoE_{budget}')
    if q and q.get('probability_LoE_at_most_1') is not None:
        pr = q['probability_LoE_at_most_1']
        s += f' Across the uncertainty, it is within the budget in {100 * pr:.0f} % of 5,000 draws.'
    return s


# ---------------------------------------------------------------- run names and settings (Step 4c) ----
LEVEL_TITLE = {'moderate': 'Moderate', 'ambitious': 'Ambitious', 'tl': 'TL', 'reference': 'Reference'}
SCENARIO_TITLE = {'LOW': 'low replacement', 'HIGH': 'high replacement', 'VHIGH': 'very high replacement'}


def published_name(label):
    """The display name of a published run from its run label: 'REF' -> 'Reference', 'pathway-moderate-by2045' ->
    'Moderate Pathway, by 2045', 'S1-tl' -> 'S1 Avoid, TL', 'L4-tl' -> 'L4 Dwelling size, TL', 'TL' -> 'Theoretical
    Limit (TL)'."""
    import levers as LV
    if label == 'REF':
        return 'Reference'
    if label in SCENARIO_TITLE:
        return f'Reference, {SCENARIO_TITLE[label]}'
    parts = label.split('-')
    ramp = next((p for p in parts if p.startswith('by')), None)
    parts = [p for p in parts if not p.startswith('by')]
    tail = f', by {ramp[2:]}' if ramp else ''
    if parts == ['TL']:
        return 'Theoretical Limit (TL)' + tail
    what, level = parts[0], LEVEL_TITLE.get(parts[1], parts[1]) if len(parts) > 1 else ''
    if what == 'pathway':
        return ('Theoretical Limit (TL)' if parts[1] == 'tl' else f'{level} Pathway') + tail
    if what in LV.STRATEGY_NAMES:
        return f'{what} {LV.STRATEGY_NAMES[what].split()[0]}, {level}{tail}'
    if what in LV.LEVER_NAMES:
        return f'{what} {LV.LEVER_NAMES[what]}, {level}{tail}'
    return label


def _level_text(L, x):
    if isinstance(x, str):
        return LEVEL_TITLE[x]
    if isinstance(x, dict) or hasattr(x, 'tl_share'):
        s = x['tl_share'] if isinstance(x, dict) else x.tl_share
        return f'Custom: {100 * s:.4g} % of the way to TL'
    return f'Custom: λ = {float(x):.4g} (Reference to Ambitious)'


def settings_rows(cfg):
    """[(setting, value)]: the levers that are on and every option not at its default (compact; for the (i) of a
    run). Empty: the Reference settings."""
    import levers as LV
    from miletus.config import RunConfig
    d = RunConfig()
    rows = []
    levels = cfg.lever_levels()
    raw = dict(cfg.levers)
    for L, x in levels.items():
        rows.append((f'{L} {LV.LEVER_NAMES[L]}', _level_text(L, raw.get(L, x))))
    if levels and cfg.ramp_name() is not None:
        r = cfg.ramp if isinstance(cfg.ramp, str) else f'by{cfg.ramp}'
        rows.append(('Levers at full strength', f'by {r[2:]}'))
    if cfg.replacement != d.replacement:
        rows.append(('Replacement', 'constant rate ' + str(cfg.constant_rate_pct) + ' %/yr'
                     if cfg.replacement == 'CONST' else SCENARIO_TITLE[cfg.replacement]))
    if cfg.completion_rate != d.completion_rate:
        rows.append(('Completion rate', f'{cfg.completion_rate:g}'))
    if cfg.completion_lag_months != d.completion_lag_months:
        rows.append(('Months to completion', f'{cfg.completion_lag_months}'))
    for t, m in cfg.factor_multipliers.items():
        if not m.is_default():
            rows.append((f'Carbon factors, {t}', f'A1–A3 ×{m.a1_a3:g}, A4–A5 ×{m.a4_a5:g}, B2/B4 ×{m.b2_b4:g}'))
    if not cfg.decarbonisation:
        rows.append(('Decarbonisation', 'off (2025 technology)'))
    if not cfg.absorption_is_default():
        a = cfg.absorption_name()
        rows.append(('Overbuild taken up', 'never' if a == 'never' else f'by {a[2:]}'))
    if cfg.budget != d.budget:
        rows.append(('Budget', {'AtP': 'ability to pay', 'user': 'your own'}[cfg.budget]))
    if cfg.user_budget_total_kt is not None:
        rows.append(('Your budget', f'{cfg.user_budget_total_kt:,.0f} kt 2026–2050, spread evenly'))
    if cfg.user_budget_kt is not None:
        rows.append(('Your budget', f'by year, {sum(cfg.user_budget_kt.values()):,.0f} kt 2026–2050'))
    if cfg.window_end != d.window_end:
        rows.append(('Reporting window', f'2026–{cfg.window_end}'))
    return rows
