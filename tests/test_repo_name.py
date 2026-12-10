"""D27: the model repository was renamed to GerasimosChristoforatos/housing-carbon-pathways-nz.

No file tracked by git may still contain the old name. The old name is assembled from two parts here so that this file
does not itself contain it. Every tracked file is read as bytes (text and binary alike), and the match ignores case.
"""
import pathlib
import subprocess

ROOT = pathlib.Path(__file__).resolve().parents[1]
OLD = ('Pathway' + '-Paper').lower().encode()
NEW = 'GerasimosChristoforatos/housing-carbon-pathways-nz'


def _tracked():
    out = subprocess.run(['git', 'ls-files', '-z'], cwd=ROOT, capture_output=True, check=True).stdout
    return [ROOT / p.decode() for p in out.split(b'\0') if p]


def test_no_file_names_the_old_repository():
    files = _tracked()
    assert len(files) > 100                      # the listing worked
    hits = [str(p.relative_to(ROOT)) for p in files if p.is_file() and OLD in p.read_bytes().lower()]
    assert hits == []


def test_the_new_name_is_used_where_the_repository_is_cited():
    from miletus import record
    assert record.PAPER['repository'] == NEW
    for rel in ('README.md', 'app/content.py', 'miletus/core/PROVENANCE.md', 'docs/MODEL_MAP.md'):
        assert NEW in (ROOT / rel).read_text(encoding='utf-8'), rel


def test_the_source_is_cited_by_tag_and_commit():
    """D1 closed: tag model_v5.0.0 points to commit f8d21fb; both are cited."""
    from miletus import record
    assert record.PAPER['tag'] == 'model_v5.0.0'
    assert record.PAPER['commit'] == 'f8d21fb7b47f6e764067f0774b7be8b3b3a786ca'
    prov = (ROOT / 'miletus/core/PROVENANCE.md').read_text(encoding='utf-8')
    assert 'tag `model_v5.0.0`' in prov and 'f8d21fb7b47f6e764067f0774b7be8b3b3a786ca' in prov
