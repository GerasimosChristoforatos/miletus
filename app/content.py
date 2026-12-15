"""Words and the model diagram of the app (display only). Numbers quoted in the text are read from run() at start-up,
never typed in; the lever descriptions and sources are the paper's Table 1 (packs/nz/data/reports/LEVERS_TABLE_MAIN.*).
"""
from __future__ import annotations

import csv
import functools
import os
import re

import charts as CH
from schema import tnum

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TABLE = os.path.join(REPO, 'packs', 'nz', 'data', 'reports', 'LEVERS_TABLE_MAIN')
BASED_ON = ('the analysis in Christoforatos & Pickering (in preparation), “Keeping housing within a 2 °C carbon budget '
            'is challenging, even at the theoretical limit” (working title).')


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
)
# Which runs carry an exact precomputed band (D20, D36); the Uncertainty card and About say the same.
BAND_COVERAGE = ('Exact precomputed bands: the published scenarios; every single lever, strategy group (Avoid, Switch, '
                 'Improve) and Pathway at moderate, ambitious or TL, with the levers at full strength by 2030, 2035 or '
                 '2045; and, by 2035 with the other levers at Reference, every pair of levers and every combination '
                 'within one strategy group at those levels, and each lever at a custom value of 0.25, 0.5 or 0.75 '
                 '(exactly). Every other option must be at its default.')
HOW_IT_WORKS = (
    ('The model chain', 'Population (the Stats NZ median projection) and household size give the households to house. '
     'Vacancy, the replacement of demolished dwellings and market balance turn households into dwellings to build. '
     'Dwelling size and floor area per occupant turn dwellings into floor area. Carbon factors from 16 New Zealand '
     'case studies turn floor area into embodied carbon, year by year from 2026 to 2050. The carbon is set against '
     'New Zealand new housing\u2019s share of a global 2\u00a0\u00b0C carbon budget.'),
    ('Levers', 'Ten levers change one step of the chain each, from the Reference (current practice) to Moderate, '
     'Ambitious or the Theoretical Limit, or to a custom share of the way. They follow the PAS 2080 strategies: Avoid '
     'building floor area (L1\u2013L5), Switch to lower-carbon land and materials (L6\u2013L8), and Improve '
     'construction and production (L9, L10). An adoption ramp sets how fast they reach full strength.'),
    ('Budgets: AR and AtP', 'The global budget is shared down to New Zealand new housing in two ways (an absolute '
     'environmental sustainability assessment). Acquired rights (AR) keeps the share of emissions the sector had in '
     'the past; ability to pay (AtP) shares by wealth and gives a much smaller budget. The level of exceedance (LoE) '
     'is the carbon divided by the budget: below 1 is within it.'),
    ('Uncertainty', 'A Monte Carlo analysis varies the uncertain inputs together (population, dwelling size, completion '
     'rate, carbon factors, replacement) over 5\u202f000 draws. ' + BAND_COVERAGE + ' Other combinations show no '
     'band; a full Monte Carlo on demand is available when you run Miletus locally (see the README).'),
    ('What it covers, and what not', 'Covered: materials (A1\u2013A3), transport and construction (A4\u2013A5), soil '
     'carbon lost on the site, and maintenance and replacement (B2, B4) up to 2050. Not covered: operational energy '
     '(B6) and benefits beyond the system (D). End of life (C) is not in the totals; it appears only in the range of '
     'emissions committed after 2050. The budget is a fixed yearly share of a 2\u00a0\u00b0C budget, not a '
     'remaining-budget path.'),
)
PAPER_LINK = ('The paper: Christoforatos & Pickering (in preparation); the model and its documentation are in the '
              'model repository.', 'https://github.com/GerasimosChristoforatos/housing-carbon-pathways-nz')
FEEDBACK = ('Found a problem or have an idea? Open an issue on GitHub.',
            'https://github.com/GerasimosChristoforatos/miletus/issues')
PRIVACY = ('Miletus uses no cookies and collects no personal data. We count anonymous visits and feature use '
           '(GoatCounter) to improve the tool. For each run we also count which lever levels and adoption timing were '
           'used, so that the combinations people run most can get exact uncertainty bands; no other setting, result '
           'or name is sent.')


CHANGELOG_URL = 'https://github.com/GerasimosChristoforatos/miletus/blob/main/CHANGELOG.md'
# About, What's new: one sentence per version (versions that change nothing in the results share one line). Detail only
# for changes to results or methods; the full detail stays in CHANGELOG.md. Every CHANGELOG version is listed here
# (tests/test_version.py).
WHATS_NEW = (
    (('1.4.1',), "Full model diagram restored on Getting Started with the user's choices and result marked; no change to results."),
    (('1.4.0',), 'Explainer diagrams on Getting Started; new “Where this run sits” chart; no change to results.'),
    (('1.2.0', '1.3.0', '1.3.1'), 'Appearance, logo and wording; no change to results.'),
    (('1.1.0',), 'Exact uncertainty bands for lever pairs, within-strategy combinations and halfway slider values.'),
    (('1.0.0',), 'First release.'),
)


HOW_TO_CITE = (   # the same three items in README.md (How to cite) and docs/fallback/index.qmd (tests/test_app_text.py)
    'Miletus NZ: Christoforatos, G. (2026). Miletus NZ, version 1.4.1. https://github.com/GerasimosChristoforatos/miletus (DOI to follow).',
    'The model: Christoforatos, G. (2026). housing-carbon-pathways-nz, version 5.0.0 (commit f8d21fb). https://github.com/GerasimosChristoforatos/housing-carbon-pathways-nz (Zenodo archive in preparation).',
    'The paper: Christoforatos, G. & Pickering, K. (in preparation). "Keeping housing within a 2 °C carbon budget is challenging, even at the theoretical limit" (working title).',
)


REFERENCES_NOTE = ('The sources of the lever levels, numbered in order of first appearance (L1 to L10); the same number '
                   'marks the same source on every page. Entries as in the model’s reference list (version 5.0.0).')
LICENCE = ('Code: MIT. Miletus\'s own outputs and derived data: CC BY 4.0. Third-party input data keep their original '
           'licences (listed in docs/MODEL_MAP.md).')
ACKNOWLEDGEMENTS = ('The authors acknowledge funding from two sources: the New Zealand Ministry of Business, Innovation '
                    'and Employment, under the Āmiomio Aotearoa project – Circular Economy for the Wellbeing of New '
                    'Zealand hosted by The University of Waikato (UOWX 2004), and the Building Research Levy.')


# ---------------------------------------------------------------- levers ----
LEVERS_HELP = 'Choose a level for each lever, or Custom for a value in between (exploratory).'


# ---------------------------------------------------------------- option notes (Model page) ----
# Short notes for the Model page. The RunConfig field descriptions stay the documentation of each field
# (docs/RESULTS_SCHEMA.md, the run record, the tooltips of "Settings of this run").
MODEL_HELP = {
    'overbuild_absorption': ('When the dwellings built in 2026 beyond demand are taken up; each one taken up is one new '
                             'dwelling not built.'),
    'ramp': 'Default by 2035 (RECC); another year (2028–2050) uses the same S-curve, ending that year.',
    'replacement': ('Low: the long-run rate (1991–2023). Reference: the recent rate returns to the long-run rate '
                    '(half-life 10 years). High: the 2018–2023 rate stays. Very high (sensitivity, not adopted): the '
                    'census-interval trend continues.'),
    'constant_rate_pct': 'For scale: Low is 0.059 %/yr, High 0.173 %/yr.',
    'completion': ('Defaults: 0.945 (tested 0.93–0.96) and 17 months (tested 0, 15, 19). Changing either also changes '
                   'the AR budget.'),
    'decarbonisation': ('On: material and construction carbon fall over time (Horup et al. 2025 item paths; Resch et al. '
                        'A4–A5). Off: held at 2025 technology.'),
    'factor_multipliers': ('Scale the present-day carbon factors by typology and stage; changing them also changes the '
                           'AR budget.'),
    'window_end': ('Every result shown covers this window only; results that exist only for 2026–2050 are hidden '
                   'with a note.'),
    'budget': 'AR keeps the sector’s past share; AtP shares by wealth and is much smaller.',
}


# ---------------------------------------------------------------- where this run sits ----
SITS_NOTE = ('Floor area: new floor area built in the reporting window. Carbon per m²: the window\u2019s embodied '
             'carbon (materials, construction, soil carbon loss, maintenance; the headline total) divided by that floor '
             'area, so each rectangle\u2019s area is the total. Each budget curve joins every combination that uses '
             'exactly that budget.')

# ---------------------------------------------------------------- overbuild absorption ----
ABSORPTION_HELP = ('The carbon budgets do not change. Other timings have no uncertainty band; with levers on they are '
                   'exploratory, and another year always is.')

# ---------------------------------------------------------------- your own budget ----
USER_BUDGET_HELP = ('A total is spread evenly over 2026–2050. A file needs the columns year and budget_kt, with a '
                    'value of at least 0 for every year 2026–2050 (see the template).')

# ---------------------------------------------------------------- material chart ----
# Every run is split by material (miletus/materials.py, D24) except runs with L8, which have no material composition.
MATERIAL_UNAVAILABLE = ('Material breakdown is not shown for runs with L8 (material carbon); see carbon by life-cycle '
                        'stage.')


# ---------------------------------------------------------------- setting flag ----
SETTING_LABEL = {   # the status chip of a run (Results, Settings of this run) and its one-line explanation
    'validated': ('Published', 'Matches the published analysis.'),
    'exploratory': ('Exploratory', None),        # None: the run's own reasons (run.setting_reasons)
}


# ---------------------------------------------------------------- glossary ----
# Four sections for policy readers who are not LCA specialists. Every entry is taken from the model's own
# definitions (docs/MODEL_MAP.md, docs/DECISIONS.md, docs/RESULTS_SCHEMA.md, Table 1 in
# packs/nz/data/reports/LEVERS_TABLE_MAIN.md, miletus/core/levers.py and naming.py); docs/GLOSSARY_CHANGES.md lists
# each new or changed entry with its source.
GLOSSARY_SECTIONS = (
    ('Key terms', (
        ('Embodied carbon', 'The greenhouse gases released to make the materials of new homes, to transport them and '
         'build, from the soil disturbed on greenfield sites, and from maintenance and replacement of parts up to '
         '2050. It does not include the energy used to run the homes.'),
        ('kt CO2e', 'Thousand tonnes of carbon dioxide equivalent: other greenhouse gases are counted as the amount of '
         'CO2 with the same warming effect.'),
        ('Life cycle stages', 'A1–A3: making the materials. A4–A5: transport to site and construction. B2, B4: '
         'maintenance and replacement of parts. C (C1–C4): end of life. The model counts A1–A5, soil carbon and '
         'B2, B4 up to 2050; C appears only in the committed emissions after 2050.'),
        ('Floor area', 'The floor area of the new dwellings built, in million m² (Mm²). Carbon is worked out per m² '
         'of floor area.'),
        ('Building consents', 'Permits to build new dwellings, as reported each month by Stats NZ by typology '
         '(detached houses, townhouses, apartments) and retirement villages. The model uses the floor area '
         'consented.'),
        ('Completions', 'Dwellings actually built. Not every consent is built, and building takes time, so the model '
         'turns consents into completions with a completion rate and a lag.'),
        ('Completion rate and consent lag', 'The completion rate is the share of consented floor area that is '
         'actually built (0.945, tested 0.93–0.96); the lag is the time from consent to completion (17 months, '
         'tested 0, 15 and 19). Changing either also changes the AR budget.'),
        ('Vacancy', 'The share of dwellings that stand empty. More vacancy means more dwellings are needed for the '
         'same number of households.'),
        ('Household size', 'The number of people per household: population divided by households. Larger households '
         'mean fewer dwellings for the same population.'),
        ('Occupancy density', 'How much floor area a design gives each occupant. A denser design houses the same '
         'people in less floor area.'),
        ('Brownfield / greenfield', 'Brownfield land has been developed before; greenfield land has not. Building on '
         'brownfield land (including rebuilt sites) causes no soil carbon loss.'),
        ('Soil carbon', 'Carbon released from the soil when greenfield land is built on. How much depends on the type '
         'of soil.'),
        ('Decarbonisation', 'Material and construction carbon falling over time as industry and energy change '
         '(material paths of Horup et al. 2025; construction paths of Resch et al. 2021). It applies in every run; '
         'the option Off holds 2025 technology.'),
        ('Overbuild absorption', 'In 2026 more dwellings stand than households need. Absorption is when that surplus '
         'is taken up: each surplus dwelling taken up is one new dwelling not built. The default is by 2035; '
         '"never" keeps the surplus empty.'),
        ('Reference / Moderate / Ambitious / Theoretical Limit', 'The four levels of each lever. Reference holds '
         'current practice; Ambitious is the best value already achieved or documented somewhere (an observed '
         'value, an official projection or a published scenario); Moderate is exactly half-way between the two; '
         'the Theoretical Limit is the most extreme value physically possible while the housing system still '
         'works, a thought experiment rather than a target.'),
        ('Pathway', 'Every lever at the same level: the Moderate Pathway, the Ambitious Pathway, or every lever at '
         'its Theoretical Limit.'),
        ('Ramp (adoption)', 'How fast the levers reach full strength: an S-shaped path from 2026 to the chosen year (by 2035 by '
         'default, as in the RECC model; by 2030 and by 2045 are tested; or a year you choose). Before that year a lever acts only in '
         'part. Production decarbonisation (L10) follows its own path.'),
        ('Avoid / Switch / Improve (PAS 2080)', 'The carbon reduction hierarchy of the PAS 2080 standard, used to '
         'group the levers. Avoid: build less floor area (L1–L5). Switch: build on lower-carbon land and with '
         'lower-carbon materials (L6–L8). Improve: cleaner construction and production of the same materials '
         '(L9, L10).'),
        ('Custom (Reference → TL)', 'A lever setting a share of the way from the Reference (0 %) to the Theoretical '
         'Limit (100 %), year by year; every lever except L2. Settings between the named levels are exploratory.'),
        ('λ (lambda)', 'A lever setting between the Reference (0) and Ambitious (1); used by the Custom setting of '
         'L2.'),
    )),
    ('Policy Intervention Levers', (
        ('L1 Household size', 'Changes how many people live in each household, and so how many households, and '
         'dwellings, are needed. Reference holds the living arrangements of 2023; Ambitious lets them keep changing '
         'as they did over 2001–2023 (the Stats NZ official projection); the Theoretical Limit is the lowest '
         'household formation observed at each age in the 2013–2023 censuses, approached no faster than any census '
         'interval.'),
        ('L2 Vacancy rate', 'Changes the share of dwellings left empty, and so the dwellings needed. Reference is the '
         '2023 census rate; Ambitious is the lowest rate observed in New Zealand (1996 census); the Theoretical Limit '
         'is the lowest rate observed internationally (Switzerland, 1.31 % in 2022, OECD), which is frictional '
         'market vacancy only.'),
        ('L3 Building lifetime', 'Changes how many existing dwellings are demolished and rebuilt. Reference holds '
         'current demolition and replacement; Ambitious has 40 % fewer demolitions and rebuilds (a national scenario, '
         'Pellan et al. 2024); the Theoretical Limit is no demolition and no rebuild wave.'),
        ('L4 Extra space', 'Changes the floor area built beyond what the occupants need. Reference holds the current '
         'size of new dwellings; Ambitious is the smallest mean size of new dwellings consented in New Zealand since '
         '1990; the Theoretical Limit is no space beyond the occupied area.'),
        ('L5 Occupancy density', 'Changes the floor area per occupant in the design of new dwellings. Reference is the '
         'median New Zealand design; Ambitious is the densest 15 % of the New Zealand case-study designs (the top-15 % '
         'convention of the EU Taxonomy); the Theoretical Limit is the densest case-study design of each typology.'),
        ('L6 Brownfield-first development', 'Changes the share of new floor area built on previously developed land, '
         'which causes no soil carbon loss. Reference counts rebuilt sites only; Ambitious is the share achieved in '
         'England (DLUHC 2022); the Theoretical Limit is England’s peak share, 80 % of new dwellings on '
         'previously developed land in 2008–2009 (DCLG 2010).'),
        ('L7 Soil-aware planning', 'Changes the soil carbon lost per m² of new building footprint by steering growth '
         'to lower-carbon soils. Reference is the soil mix of the land zoned for growth; Ambitious is a soil-aware '
         'allocation of that growth; the Theoretical Limit is the lowest-carbon soil order.'),
        ('L8 Material carbon efficiency', 'Changes the material carbon (A1–A3) per m² of new dwellings. Reference is the pooled New Zealand factor for each typology; Ambitious is the best 15 % of '
         'the New Zealand case studies; the Theoretical Limit is the lowest-carbon New Zealand case study.'),
        ('L9 Construction-stage carbon', 'Changes the transport and site carbon (A4–A5) per m². Reference is a '
         'generic 1 % per year decline; Ambitious is zero-emission site machinery, as in Oslo, where about 85 % of '
         'municipal site work used zero-emission machinery in 2024; the Theoretical Limit is zero-emission sites and '
         'transport.'),
        ('L10 Production decarbonisation', 'Changes how fast the production of materials (A1–A3) decarbonises. '
         'Reference is the average of nine future scenarios (three socio-economic pathways × three climate-policy '
         'settings; Horup et al. 2025); Ambitious is the lowest of the nine in each year; the Theoretical Limit is near-zero-emission cement and steel (IEA 2022, 2023).'),
    )),
    ('Budgets and results', (
        ('Carbon budget', 'The share of the safe operating space allotted to new housing in New Zealand, summed over '
         'the reporting window. The model compares the carbon of new housing with this budget.'),
        ('Safe operating space', 'The global greenhouse gas emissions per year compatible with limiting warming to '
         '2 °C (6.81 × 10¹² kg CO2e per year; Bjørn & Hauschild 2015). It is shared down to countries and sectors to '
         'give a budget.'),
        ('Absolute environmental sustainability assessment (AESA)', 'A method that judges emissions against a share '
         'of the safe operating space.'),
        ('AR, acquired rights', 'A way of sharing the safe operating space: new housing keeps the share of emissions '
         'it had in the past (grandfathering; Horup et al. 2025).'),
        ('AtP, ability to pay', 'A way of sharing the safe operating space by wealth: countries with a higher income '
         'per person get a smaller share (Hjalsted et al. 2021). It gives New Zealand a much smaller budget than AR.'),
        ('LoE, level of exceedance', 'Carbon divided by the budget. 1 means the budget is used exactly; 2.6 means 2.6 '
         'times the budget. Below 1 is within the budget.'),
        ('Further cut needed', 'How much more carbon must fall to meet the budget: 1 − 1/LoE.'),
        ('Reporting window', 'The years the results cover: 2026–2030, 2026–2035, 2026–2040 or 2026–2050. With a '
         'shorter window every result shown is for those years only; results that exist only for 2026–2050 are '
         'hidden with a note.'),
        ('Demand bands', 'Why new floor area is built: population growth, household-size change, extra space beyond '
         'what occupants need, vacancy, net replacement of existing dwellings and market balance. Maintenance is '
         'carbon only.'),
        ('Committed emissions after 2050', 'Carbon that the homes built in 2026–2050 will cause after 2050 '
         '(maintenance and replacement of parts, and end of life). Shown as a low–high range beside the total, not '
         'added to it, and only when the window runs to 2050.'),
    )),
    ('Uncertainty and methods', (
        ('Monte Carlo', 'Running the model many times (5 000 draws), each time with the uncertain inputs '
         '(population, dwelling size, completion rate, carbon factors, replacement) drawn together at random, to see '
         'how much the result could vary.'),
        ('Uncertainty band (percentiles)', 'The spread of the Monte Carlo results. The 5th–95th percentile band holds '
         'the middle 90 % of the draws and the 25th–75th the middle 50 %; the median is the 50th percentile.'),
        ('Shapley split', 'An order-free way to share the carbon saved among levers that act together: each lever gets '
         'its average contribution over every order in which the levers could be added.'),
        ('Published vs exploratory run', 'A published run matches a setting of the published analysis. An '
         'exploratory run uses settings outside it: the same model computes it, but its result has not been '
         'published, and the app lists why it is exploratory.'),
    )),
)
GLOSSARY = [entry for _, entries in GLOSSARY_SECTIONS for entry in entries]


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


# ---------------------------------------------------------------- Getting Started explainer (1.4.0) ----
# The schematic "Two ways to cut carbon", shown under the model diagram.


CUT_TITLE = 'Two ways to cut carbon'
CUT_LABELS = dict(
    y='Carbon per m² built', y_sub='materials, construction, site soil, maintenance',
    x='Floor area built, 2026–2050', area='Total carbon = floor area × carbon per m²',
    budget='Budget share: every combination on this line uses exactly the budget', within='within the budget',
    avoid='Avoid — build less floor area (L1–L5)',
    switch='Switch and Improve — build with less carbon per m² (L6–L10)',
    note='Illustration, not to scale')
CUT_SENTENCE = 'Levers shrink the rectangle; the aim is to bring its corner below the red line.'


def _wrap(text, n):
    out, line = [], ''
    for w in text.split():
        if line and len(line) + 1 + len(w) > n:
            out.append(line)
            line = w
        else:
            line = f'{line} {w}'.strip()
    return out + [line]


def cut_svg(narrow=False):
    """'Two ways to cut carbon': a schematic (not to scale) of floor area x carbon per m2 = total carbon, the budget as
    the curve of constant area, and the two directions the levers move the corner. narrow: the phone layout (the labels
    of the arrows and the curve in a key below the plot). Every text is also in the SVG's title and desc."""
    import html
    L, p = CUT_LABELS, CH.palette()
    ink, muted, red = CH.INK, '#595959', p['boundaries']['acquired_rights']
    avoid, switch, improve = (p['strategies'][k] for k in ('avoid', 'switch', 'improve'))
    v = 'n' if narrow else 'w'                                  # ids unique per variant (both are in the page)
    if narrow:
        W, H, ox, oy, xr, yt, rw, rh, xmax = 360, 590, 30, 330, 340, 60, 230, 200, 310
    else:
        W, H, ox, oy, xr, yt, rw, rh, xmax = 700, 380, 60, 330, 490, 80, 300, 220, 430     # shown at about 620 px
    B = 0.28 * rw * rh                                           # the budget: a constant area below the rectangle's
    w0 = B / (oy - yt - 10)
    curve = [(ox + w, oy - B / w) for w in [w0 + (xmax - w0) * i / 79 for i in range(80)]]
    path = 'M' + ' L'.join(f'{x:.1f},{y:.1f}' for x, y in curve)
    shade = (f'M{ox},{curve[0][1]:.1f} L' + ' L'.join(f'{x:.1f},{y:.1f}' for x, y in curve)
             + f' L{xr},{oy} L{ox},{oy} Z')
    e = html.escape
    desc = (f'{L["y"]} ({L["y_sub"]}) against {L["x"]}. A rectangle from the origin: {L["area"]}. '
            f'A red dashed curve: {L["budget"]}; below and left of it is {L["within"]}. Arrows: {L["avoid"]}; '
            f'{L["switch"]}. {L["note"]}.')
    o = [f'<svg viewBox="0 0 {W} {H}" width="100%" role="img" aria-labelledby="cut-t-{v} cut-d-{v}" '
         f'class="cut-svg cut-{v}" style="font-family: Inter, system-ui, Arial, sans-serif; max-width: {W}px">',
         f'<title id="cut-t-{v}">{e(CUT_TITLE)}</title><desc id="cut-d-{v}">{e(desc)}</desc><defs>']
    for name, col in (('ax', ink), ('av', avoid), ('sw', switch)):
        o.append(f'<marker id="m{name}-{v}" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="7" markerHeight="7" '
                 f'orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" fill="{col}"/></marker>')
    o.append('</defs><g aria-hidden="true">')
    fs, fsub = (15, 12) if narrow else (16, 14)
    o += [f'<text x="{ox - 14}" y="24" font-size="{fs}" font-weight="600" fill="{ink}">{e(L["y"])}</text>',
          f'<text x="{ox - 14}" y="{42 if narrow else 44}" font-size="{fsub}" fill="{muted}">{e(L["y_sub"])}</text>']
    # rectangle (the total), the area within the budget, the budget curve
    o += [f'<rect x="{ox}" y="{oy - rh}" width="{rw}" height="{rh}" fill="#E4E4E4" stroke="{ink}" stroke-width="1.5"/>',
          f'<path d="{shade}" fill="#FFFFFF" fill-opacity="0.72"/>',
          f'<path d="{path}" fill="none" stroke="{red}" stroke-width="2.5" stroke-dasharray="7 5"/>',
          f'<circle cx="{ox + rw}" cy="{oy - rh}" r="5" fill="{ink}"/>']
    # axes
    o += [f'<line x1="{ox}" y1="{oy}" x2="{xr}" y2="{oy}" stroke="{ink}" stroke-width="1.5" marker-end="url(#max-{v})"/>',
          f'<line x1="{ox}" y1="{oy}" x2="{ox}" y2="{yt - 10}" stroke="{ink}" stroke-width="1.5" '
          f'marker-end="url(#max-{v})"/>',
          f'<text x="{(ox + xr) / 2:.0f}" y="{oy + 30}" font-size="{fs}" font-weight="600" fill="{ink}" '
          f'text-anchor="middle">{e(L["x"])}</text>',
          f'<text x="{ox + 10}" y="{oy - 12}" font-size="{fsub}" font-style="italic" fill="{muted}">'
          f'{e(L["within"])}</text>']
    # the rectangle's label
    cx, cy = (ox + 0.70 * rw, oy - rh + 26) if narrow else (ox + 0.70 * rw, oy - rh + 40)    # above the budget curve
    lines = _wrap(L['area'], 16)
    o += [f'<text x="{cx:.0f}" y="{cy + (18 if narrow else 20) * i:.0f}" font-size="{13 if narrow else 16}" font-weight="600" fill="{ink}" '
          f'text-anchor="middle">{e(t)}</text>' for i, t in enumerate(lines)]
    # the two arrows: Avoid shrinks the width, Switch and Improve lower the height
    ay = oy - rh - 16
    o.append(f'<line x1="{ox + rw}" y1="{ay}" x2="{ox + rw - (70 if narrow else 100)}" y2="{ay}" stroke="{avoid}" '
             f'stroke-width="4" marker-end="url(#mav-{v})"/>')
    vx = ox + rw + 16
    o += [f'<line x1="{vx}" y1="{oy - rh}" x2="{vx}" y2="{oy - rh + (70 if narrow else 80)}" stroke="{switch}" '
          f'stroke-width="4" marker-end="url(#msw-{v})"/>',
          f'<line x1="{vx + 6}" y1="{oy - rh}" x2="{vx + 6}" y2="{oy - rh + (56 if narrow else 66)}" stroke="{improve}" '
          f'stroke-width="3"/>']
    if not narrow:
        o.append(f'<text x="{ox + rw}" y="{ay - 22}" font-size="16" fill="{ink}" text-anchor="end">'
                 f'{e(L["avoid"])}</text>')
        for i, t in enumerate(_wrap(L['switch'], 32)):
            o.append(f'<text x="{vx + 18}" y="{oy - rh + 16 + 20 * i}" font-size="16" fill="{ink}">{e(t)}</text>')
        for i, t in enumerate(_wrap(L['budget'], 34)):
            o.append(f'<text x="{vx + 18}" y="{oy - 110 + 19 * i}" font-size="15" fill="{red}">{e(t)}</text>')
        o.append(f'<text x="{W - 10}" y="24" font-size="14" font-style="italic" fill="{muted}" text-anchor="end">'
                 f'{e(L["note"])}</text>')
    else:                                                        # the key below the plot
        y = oy + 66
        for sym, text, col in (('budget', L['budget'], red), ('avoid', L['avoid'], ink), ('switch', L['switch'], ink)):
            if sym == 'budget':
                o.append(f'<line x1="14" y1="{y - 5}" x2="40" y2="{y - 5}" stroke="{red}" stroke-width="2.5" '
                         'stroke-dasharray="7 5"/>')
            elif sym == 'avoid':
                o.append(f'<line x1="40" y1="{y - 5}" x2="16" y2="{y - 5}" stroke="{avoid}" stroke-width="4" '
                         f'marker-end="url(#mav-{v})"/>')
            else:
                o.append(f'<line x1="27" y1="{y - 16}" x2="27" y2="{y + 4}" stroke="{switch}" stroke-width="4" '
                         f'marker-end="url(#msw-{v})"/>')
            for i, t in enumerate(_wrap(text, 38)):
                o.append(f'<text x="50" y="{y + 18 * i}" font-size="13" fill="{col}">{e(t)}</text>')
            y += 18 * len(_wrap(text, 38)) + 16
        o.append(f'<text x="14" y="{y + 4}" font-size="12" font-style="italic" fill="{muted}">{e(L["note"])}</text>')
    o.append('</g></svg>')
    return '\n'.join(o)


# Where each lever acts (checked against the model code, miletus/core/levers.py: L1 household size -> households;
# L2 vacancy and L3 demolition/replacement -> dwellings to build; L4 dwelling size and L5 floor area per occupant ->
# floor area; L6 brownfield share and L7 soil-aware allocation -> soil carbon, L8 and L10 material carbon (A1-A3),
# L9 construction carbon (A4-A5) -> embodied carbon). The chips use the app's lever names (levers.LEVER_NAMES).
LEVER_STAGE = (('L1',), ('L2', 'L3'), ('L4', 'L5'), ('L6', 'L7', 'L8', 'L9', 'L10'), ())


MODEL_PATH_CHOOSE = ('You choose: which levers, how far (Moderate \u2192 Theoretical Limit), how fast (full strength by '
                     '2030, 2035 or 2045)')
MODEL_PATH_CHOOSE_LINES = ('You choose: which levers, how far (Moderate \u2192 Theoretical Limit),',
                           'how fast (full strength by 2030, 2035 or 2045)')
MODEL_PATH_RESULT = ('Result: embodied carbon 2026\u20132050 against the budget share you pick (LoE, budget-use year, '
                     'uncertainty)')
MODEL_PATH_RESULT_LINES = ('embodied carbon 2026\u20132050 against the', 'budget share you pick (LoE, budget-use',
                           'year, uncertainty)')


def model_svg(with_path=False):
    """Inputs (five groups) -> five stages, with the ten levers (full names) where they act. with_path (Getting
    Started, 1.4.1): the v1.3.1 drawing unchanged, moved down as one group, with the user's path added: a header line
    above the LEVERS column (MODEL_PATH_CHOOSE) and a result box in ink under step 5 (MODEL_PATH_RESULT)."""
    import levers as LV
    p = CH.palette()
    st = p['strategies']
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
    xi, wi, xs, ws, xl, xmax = 20, 250, 340, 300, 690, 1190
    h, chip_h, gap = 78, 26, 8
    # lay the chips out first: each stage row is as tall as its chips need
    rows = []
    for ids in LEVER_STAGE:
        placed, x, line = [], xl, 0
        for L in ids:
            label = f'{L} {LV.LEVER_NAMES[L]}'
            w = 14 + 7.6 * len(label)
            if x > xl and x + w > xmax:
                x, line = xl, line + 1
            placed.append((x, line, label, st[{'L6': 'switch', 'L7': 'switch', 'L8': 'switch', 'L9': 'improve',
                                               'L10': 'improve'}.get(L, 'avoid')], w))
            x += w + gap
        rows.append((placed, line + 1 if placed else 0))
    heights = [max(h, n * (chip_h + gap) + gap) for _, n in rows]
    y0, space = 52, 26
    ys = [y0]
    for hh in heights[:-1]:
        ys.append(ys[-1] + hh + space)
    W, H = xmax + 20, ys[-1] + heights[-1] + 50
    dy, res_h = (40, 96) if with_path else (0, 0)       # room for the header line above; for the result box below
    H = H + dy + (res_h + 26 if with_path else 0)
    label = ('How the model works. ' + MODEL_PATH_CHOOSE + '. ' + MODEL_PATH_RESULT + '.') if with_path \
        else 'How the model works'
    out = [f'<svg viewBox="0 0 {W} {H:.0f}" width="100%" role="img" aria-label="{label}" '
           f'xmlns="http://www.w3.org/2000/svg" style="max-width:{W}px;font-family:Arial,Helvetica,sans-serif">',
           '<defs><marker id="arr" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" '
           f'orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" fill="{muted}"/></marker></defs>',
           *([f'<g transform="translate(0,{dy})">'] if with_path else []),
           f'<text x="{xi}" y="30" font-size="14" font-weight="700" fill="{muted}">INPUTS (published data)</text>',
           f'<text x="{xs}" y="30" font-size="14" font-weight="700" fill="{muted}">THE MODEL, YEAR BY YEAR 2026–2050</text>',
           f'<text x="{xl}" y="30" font-size="14" font-weight="700" fill="{muted}">LEVERS (where each acts)</text>']
    for i, ((t, ls), (si, sl)) in enumerate(zip(inputs, stages)):
        y, hh = ys[i], heights[i]
        mid = y + hh / 2
        out.append(_box(xi, y, wi, hh, t, ls, '#F4F4F4', '#BDBDBD'))
        out.append(_arrow(xi + wi + 4, mid, xs - 6, mid))
        out.append(_box(xs, y, ws, hh, si, sl, '#FFFFFF', ink))
        if i < len(stages) - 1:
            out.append(_arrow(xs + ws / 2, y + hh + 2, xs + ws / 2, ys[i + 1] - 4))
        placed, n = rows[i]
        top = mid - (n * (chip_h + gap) - gap) / 2
        for x, line, label, col, w in placed:
            chip, _ = _chip(x, top + line * (chip_h + gap), label, col, w)
            out.append(chip)
        if placed:
            out.append(f'<line x1="{xs + ws}" y1="{mid}" x2="{xl - 6}" y2="{mid}" stroke="{muted}" '
                       f'stroke-width="1.5" stroke-dasharray="4 4"/>')
    # boundary check: the budget choice, then the results
    y, hh = ys[4], heights[4]
    mid = y + hh / 2
    pb = p['boundaries']
    c1, w1 = _chip(xl, mid - 13, 'AR  acquired rights', pb['acquired_rights'])
    c2, w2 = _chip(xl + w1 + 8, mid - 13, 'AtP  ability to pay', pb['ability_to_pay'])
    c3, _ = _chip(xl + w1 + w2 + 16, mid - 13, 'your own budget', '#F4F4F4')
    out += [f'<line x1="{xs + ws}" y1="{mid}" x2="{xl - 6}" y2="{mid}" stroke="{muted}" '
            f'stroke-width="1.5" stroke-dasharray="4 4"/>', c1, c2, c3,
            f'<text x="{xl}" y="{mid - 22}" font-size="12" fill="{muted}">your choice of budget</text>']
    if with_path:     # the result of a run: under step 5, in ink, with an arrow from it
        ry = ys[4] + heights[4] + 26
        out.append(_arrow(xs + ws / 2, ys[4] + heights[4] + 2, xs + ws / 2, ry - 4))
        lines = MODEL_PATH_RESULT_LINES
        out.append(f'<rect x="{xs}" y="{ry}" width="{ws}" height="{res_h}" rx="10" fill="#FFFFFF" stroke="{ink}" '
                   f'stroke-width="2.5"/>')
        out.append(f'<text x="{xs + 14}" y="{ry + 24}" font-size="15" font-weight="700" fill="{ink}">Result:</text>')
        for i, t in enumerate(lines):
            out.append(f'<text x="{xs + 14}" y="{ry + 45 + 18 * i}" font-size="13" fill="#3A3A3A">{t}</text>')
    if with_path:
        out.append('</g>')
    if with_path:     # the user's choices: a header line above the LEVERS column
        for i, t in enumerate(MODEL_PATH_CHOOSE_LINES):
            out.append(f'<text x="{xl}" y="{22 + 17 * i}" font-size="13" fill="{ink}">'
                       + (f'<tspan font-weight="700">You choose:</tspan>{t[len("You choose:"):]}' if i == 0 else t)
                       + '</text>')
    leg = [('Avoid', st['avoid']), ('Switch', st['switch']), ('Improve', st['improve'])]
    x = xl
    for lab, col in leg:
        out.append(f'<rect x="{x}" y="{H - 18:.0f}" width="14" height="14" rx="3" fill="{col}"/>'
                   f'<text x="{x + 20}" y="{H - 6:.0f}" font-size="12" fill="{ink}">{lab}</text>')
        x += 90
    out.append('</svg>')
    return '\n'.join(out)


# ---------------------------------------------------------------- Getting Started ----
START_TITLE = ('Carbon emissions from New Zealand\'s newly built housing stock to 2050 and pathways to mitigate them')
START_TEXT = ('Miletus NZ projects the whole-life embodied carbon of new residential construction in New Zealand from '
              '2026 to 2050 and tests it against a fair-share 2 °C carbon budget. Population is translated into '
              'households, dwellings, floor area and embodied carbon (materials, construction, maintenance and soil '
              'carbon), using New Zealand case-study data. Ten policy levers act on these stages to build mitigation '
              'pathways. Under current trends, new housing exceeds its acquired-rights budget almost sixfold; even the '
              'theoretical limit only just fits.')
START_STEPS = (
    ('Choose.', 'On the Model page, set the Policy Intervention Levers that shape the stock\'s trajectory — household size, vacancy, '
                'building lifetime, dwelling size, brownfield development, materials and decarbonisation — plus '
                'adoption speed, replacement and the carbon budget.'),
    ('Results.', 'Press Run, then open the Results page to see emissions, the budget gap and what each lever '
                 'contributes.'),
    ('Compare & Share.', 'Save up to four runs and compare them side by side; share any run with a link.'),
)


# ---------------------------------------------------------------- published scenarios ----
SCENARIOS_HELP = 'Each button resets every setting to the published scenario and runs it.'
# key -> (name, lever level of every lever, or None for no lever); every other setting at its default
SCENARIOS = {'reference': ('Reference', None), 'moderate': ('Moderate Pathway', 'moderate'),
             'ambitious': ('Ambitious Pathway', 'ambitious'), 'tl': ('Theoretical Limit', 'tl')}


def scenario_config(key, window_end=2050):
    """The RunConfig of a published scenario (every setting at the scenario's value) with this reporting window."""
    from miletus.config import LEVERS, RunConfig
    level = SCENARIOS[key][1]
    return RunConfig(levers={L: level for L in LEVERS} if level else {}, window_end=window_end)


def settings_key(cfg):
    """Every setting of a run except the reporting window, with the levers as the levels in force."""
    from miletus import record as REC
    d = REC.settings(cfg)
    for k in ('window_end', 'preset', 'preset_level', 'levers'):
        d.pop(k, None)
    d['levels'] = {L: (x if isinstance(x, str) else repr(x)) for L, x in sorted(cfg.lever_levels().items())}
    return repr(sorted(d.items(), key=lambda kv: kv[0]))


@functools.lru_cache(maxsize=1)
def _scenario_keys():
    return {settings_key(scenario_config(k)): name for k, (name, _) in SCENARIOS.items()}


def scenario_name(cfg):
    """'Reference', 'Moderate Pathway', 'Ambitious Pathway' or 'Theoretical Limit' when every setting (levers,
    adoption, replacement, overbuild absorption, completion rate and lag, carbon multipliers, decarbonisation, budget)
    equals that published scenario; the reporting window does not count. None otherwise."""
    return _scenario_keys().get(settings_key(cfg))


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
    s = f'{what} emits {tnum(v["carbon_kt"])} kt CO2e in {v["years"]}, '
    label = BUDGET_NAME[budget] + ' budget'
    if loe is None:
        return s + f'and {label} is zero in this window.'
    if loe > 1:
        s += f'{loe:.1f} times {"the " if budget != "user" else ""}{label} ({tnum(b)} kt). To fit, carbon must fall a ' \
             f'further {100 * cut:.0f} %.'
    else:
        s += (f'{100 * loe:.0f} % of {"the " if budget != "user" else ""}{label} ({tnum(b)} kt): within the budget, '
              f'with {tnum(b - v["carbon_kt"])} kt to spare.')
    band = band or {}
    q = band.get(f'LoE_{budget}')
    if q and q.get('probability_LoE_at_most_1') is not None:
        pr = q['probability_LoE_at_most_1']
        s += f' Across the uncertainty, it is within the budget in {100 * pr:.0f} % of 5\u202f000 draws.'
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
    """[(setting, value)]: every lever with its level (those not set: Reference), then every other option not at its
    default (for the (i) of a run)."""
    import levers as LV
    from miletus.config import RunConfig
    d = RunConfig()
    rows = []
    levels = cfg.lever_levels()
    raw = dict(cfg.levers)
    for L in LV.LEVER_NAMES:
        x = levels.get(L)
        rows.append((f'{L} {LV.LEVER_NAMES[L]}', 'Reference' if x is None else _level_text(L, raw.get(L, x))))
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
        rows.append(('Your budget', f'{tnum(cfg.user_budget_total_kt)} kt 2026–2050, spread evenly'))
    if cfg.user_budget_kt is not None:
        rows.append(('Your budget', f'by year, {tnum(sum(cfg.user_budget_kt.values()))} kt 2026–2050'))
    if cfg.window_end != d.window_end:
        rows.append(('Reporting window', f'2026–{cfg.window_end}'))
    return rows
