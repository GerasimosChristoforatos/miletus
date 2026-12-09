"""Step 4b page text: the material message, neutral wording (no "paper" on the pages; provenance stays in the run
record and the CSV), the validated / exploratory labels."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'app'))
import content as T  # noqa: E402


def test_material_message():
    assert T.MATERIAL_UNAVAILABLE == ('Material breakdown is available for runs without levers or carbon-factor '
                                      'changes. For other runs, see carbon by life-cycle stage.')


def test_setting_labels():
    assert T.SETTING_LABEL == {
        'validated': 'Validated setting (matches the published reference analysis)',
        'exploratory': 'Exploratory setting (outside the tested range / Miletus option)'}


def _has_paper(text):
    return 'paper' in text.replace('Pathway-Paper', '').lower()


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


def test_provenance_kept_in_the_record():
    """The run record and the CSV keep their provenance fields and wording (unchanged by the page wording)."""
    import schema as S
    raw = S.fields()['outside_paper_range'].meaning
    assert 'paper' in raw                       # the documentation keeps its wording
    assert 'paper' not in S.help_text('outside_paper_range')


def test_references_numbered_once():
    refs = T.references()
    assert len(refs) == len(set(refs))
    rows, notes = T.lever_table()
    for L in rows:                                   # every source of the table has a number
        for src in T._lever_sources(L):
            assert f'[{T.ref_no(src)}]' in T.lever_refs(L)


def test_footnote_sources_match_the_footnote_text():
    """FOOTNOTE_SOURCES (written out) names the source the footnote itself cites: its first word and year."""
    _, notes = T.lever_table()
    for mark, sources in T.FOOTNOTE_SOURCES.items():
        for src in sources:
            first, year = src.split()[0].rstrip(','), src.split()[-1]
            assert first in notes[mark] and year in notes[mark], (mark, src)


def test_values_carry_numbered_references():
    assert T.level_meaning('L2', 'tl') == f'Lowest internationally (Switzerland) [{T.ref_no("OECD 2024")}]'
    assert not T.MARK.search(' '.join(T.level_meaning(L, lv) for L in T.lever_table()[0]
                                      for lv in ('reference', 'ambitious', 'tl')))


def test_about_texts():
    assert T.ACKNOWLEDGEMENTS == (
        'The authors acknowledge funding from two sources: the New Zealand Ministry of Business, Innovation and '
        'Employment, under the Āmiomio Aotearoa project – Circular Economy for the Wellbeing of New Zealand hosted by '
        'The University of Waikato (UOWX 2004), and the Building Research Levy.')
    assert T.LICENCE == 'Code: MIT licence. Data and outputs: CC BY 4.0.'
    assert 'Christoforatos & Pickering (2027)' in T.BASED_ON and 'under review' in T.BASED_ON
    assert [u for _, u in T.ABOUT_LINKS][:2] == ['https://github.com/GerasimosChristoforatos/miletus',
                                                 'https://github.com/GerasimosChristoforatos/Pathway-Paper']
    assert not _has_paper(T.ABOUT_WHAT + T.BASED_ON + T.REFERENCES_NOTE + T.LEVERS_HELP)
