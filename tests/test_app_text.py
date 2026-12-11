"""Step 4b page text: the material message, neutral wording (no "paper" on the pages; provenance stays in the run
record and the CSV), the validated / exploratory labels."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'app'))
import content as T  # noqa: E402


def test_material_message():
    # Step 4c (D24): every run is split by material except runs with L8; the message says why
    assert T.MATERIAL_UNAVAILABLE.startswith('Material breakdown is not shown for runs with L8')
    assert 'carbon by life-cycle stage' in T.MATERIAL_UNAVAILABLE


def test_setting_labels():
    # Step 8 (docs/TEXT_CHANGES.md): a chip and one line; the exploratory line is the run's own reasons
    assert T.SETTING_LABEL == {
        'validated': ('Published', 'Matches the published analysis.'),
        'exploratory': ('Exploratory', None)}


def _has_paper(text):
    return 'paper' in text.lower()


def test_help_texts_are_neutral():
    """Every result label and help text shown on the pages, and every option help text, reads without "paper"."""
    import schema as S
    from miletus.config import RunConfig
    for k in S.fields():
        if S.shown(k):
            assert not _has_paper(S.label(k)) and not _has_paper(S.help_text(k)), k
    for k, f in RunConfig.model_fields.items():
        assert not _has_paper(T.neutral(f.description or '')), k


def test_choice_labels_and_glossary_are_neutral():
    import mapping as M
    assert M.RAMP_CHOICES['by2035'] == 'By 2035 (default)'
    for d in (M.RAMP_CHOICES, M.REPLACEMENT_CHOICES):
        assert not any(_has_paper(v) for v in d.values())
    assert not any(_has_paper(term + text) for term, text in T.GLOSSARY)
    assert [s for s, _ in T.GLOSSARY_SECTIONS] == ['Key terms', 'Policy Intervention Levers', 'Budgets and results',
                                                'Uncertainty and methods']
    import levers as LV
    assert [t for t, _ in T.GLOSSARY_SECTIONS[1][1]] == [f'{k} {n}' for k, n in LV.LEVER_NAMES.items()]


def test_provenance_kept_in_the_record():
    """The run record and the CSV keep their provenance fields and wording (unchanged by the page wording)."""
    import schema as S
    raw = S.fields()['outside_paper_range'].meaning
    assert 'paper' in raw                       # the documentation keeps its wording
    assert 'paper' not in S.help_text('outside_paper_range')


def test_about_texts():
    assert T.ACKNOWLEDGEMENTS == (
        'The authors acknowledge funding from two sources: the New Zealand Ministry of Business, Innovation and '
        'Employment, under the Āmiomio Aotearoa project – Circular Economy for the Wellbeing of New Zealand hosted by '
        'The University of Waikato (UOWX 2004), and the Building Research Levy.')
    assert T.LICENCE == "Code: MIT. Miletus's own outputs and derived data: CC BY 4.0. Third-party input data keep their original licences (listed in docs/MODEL_MAP.md)."
    assert 'Christoforatos & Pickering (in preparation)' in T.BASED_ON and 'under review' not in T.BASED_ON
    assert [u for _, u in T.ABOUT_LINKS][:2] == ['https://github.com/GerasimosChristoforatos/miletus',
                                                 'https://github.com/GerasimosChristoforatos/housing-carbon-pathways-nz']
    assert not _has_paper(T.ABOUT_WHAT + T.BASED_ON + T.REFERENCES_NOTE + T.LEVERS_HELP)


def test_how_to_cite_is_the_same_everywhere_and_matches_the_versions():
    """About, README and the fallback page give the same three citations; the versions and the model commit are the
    ones the run record states."""
    import miletus
    from miletus import record as REC
    root = Path(__file__).resolve().parents[1]
    readme = (root / 'README.md').read_text(encoding='utf-8')
    fallback = (root / 'docs' / 'fallback' / 'index.qmd').read_text(encoding='utf-8').replace('<', '').replace('>', '')
    assert len(T.HOW_TO_CITE) == 3
    for c in T.HOW_TO_CITE:
        assert f'* {c}' in readme and f'* {c}' in fallback, c
    notes = (root / 'docs' / 'release-notes' / f'v{miletus.__version__}.md').read_text(encoding='utf-8')
    for c in T.HOW_TO_CITE:
        assert f'* {c}' in notes, c
    assert f'Miletus NZ, version {miletus.__version__}.' in T.HOW_TO_CITE[0]
    # Miletus has one author, in the same form as the model; the paper keeps both authors
    assert T.HOW_TO_CITE[0].startswith('Miletus NZ: Christoforatos, G. (2026). Miletus NZ')
    assert T.HOW_TO_CITE[2].startswith('The paper: Christoforatos, G. & Pickering, K. (in preparation).')
    cff = (root / 'CITATION.cff').read_text(encoding='utf-8')
    top = cff[cff.index('\nauthors:'):cff.index('\nreferences:')]
    assert top.count('family-names:') == 1 and 'Christoforatos' in top and 'Pickering' not in top
    m = REC.PAPER
    assert f'version {m["version"]} (commit {m["commit"][:7]})' in T.HOW_TO_CITE[1]
    assert not any('Cite the paper model' in x for x in (readme, fallback, *T.HOW_TO_CITE))
