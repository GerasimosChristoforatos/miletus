"""References of the edition (packs/nz/references.md): every entry is word for word the model's reference list
(docs/REFERENCES.md at tag model_v5.0.0, kept unchanged in the pack); every source Table 1 cites has an entry; one
number per source everywhere; each level's [n] comes from the pack's level table; the edition comes from the pack."""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'app'))
import content as T  # noqa: E402

SOURCE = (ROOT / 'packs' / 'nz' / 'REFERENCES_model_v5.0.0.md').read_text(encoding='utf-8')


def _flat(text):
    return re.sub(r'\s+', ' ', text)


def test_entries_are_word_for_word_the_model_list():
    entries, _ = T.pack_references()
    flat = _flat(SOURCE)
    for key, (_, entry) in entries.items():
        assert '- ' + entry in flat, key


def test_every_cited_source_has_an_entry():
    rows, _ = T.lever_table()
    for L in rows:
        for short in T._lever_sources(L):
            assert T._keys_of(short)
    for sources in T.FOOTNOTE_SOURCES.values():
        for short in sources:
            assert T._keys_of(short)


def test_footnote_sources_match_the_footnote_text():
    _, notes = T.lever_table()
    for mark, sources in T.FOOTNOTE_SOURCES.items():
        for src in sources:
            first, year = src.split()[0].rstrip(','), src.split()[-1]
            assert first in notes[mark] and year in notes[mark], (mark, src)


def test_one_number_per_source():
    refs = T.references()
    entries, levels = T.pack_references()
    assert len(refs) == len(set(refs)) and set(refs) == set(entries)
    assert all(k in entries for ks in levels.values() for k in ks)
    assert [n for n, _ in T.reference_entries()] == list(range(1, len(refs) + 1))


def test_values_carry_their_level_references():
    oecd = T.ref_no('oecd2024')
    assert T.level_meaning('L2', 'tl') == f'Lowest internationally (Switzerland) [{oecd}]'
    assert T.level_meaning('L3', 'tl') == 'No demolition and no rebuild wave'          # no source of its own
    text = ' '.join(T.level_meaning(L, lv) for L in T.lever_table()[0] for lv in ('reference', 'ambitious', 'tl'))
    assert not T.MARK.search(text)


def test_edition_from_the_pack():
    assert T.edition() == ('NZ', 'New Zealand')
    assert T.edition_title() == 'Miletus NZ'
    assert T.edition_line() == 'Miletus NZ — the New Zealand edition of Miletus.'
