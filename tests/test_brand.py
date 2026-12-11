"""The look (Step 4b): app/_brand.yml holds the colours, font and style rules; its data colours are the published
palette; text colours meet WCAG AA; the font is self-hosted (no web-font calls); logo and favicon are files."""
import re
import tomllib
from pathlib import Path

import pytest

APP = Path(__file__).resolve().parents[1] / 'app'
import brand_yml  # noqa: E402  (shiny[theme], requirements.txt)


@pytest.fixture(scope='module')
def brand():
    return brand_yml.Brand.from_yaml(APP / '_brand.yml')


def _lum(hex_colour):
    c = [int(hex_colour.lstrip('#')[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    c = [x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c]
    return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]


def contrast(a, b):
    la, lb = sorted((_lum(a), _lum(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def test_data_colours_are_the_published_palette(brand):
    pal = tomllib.loads((APP / 'palette.toml').read_text())
    want = {f'{sec.replace("_", "-")}-{k.replace("_", "-")}': v.upper()
            for sec, d in pal.items() if isinstance(d, dict) for k, v in d.items()
            if isinstance(v, str) and v.startswith('#')}
    got = {k: str(v).upper() for k, v in brand.color.palette.items()}
    assert {k: got.get(k) for k in want} == want


def test_text_contrast_wcag_aa(brand):
    p = brand.color.palette
    white = '#FFFFFF'
    for name in ('ink', 'muted', 'accent', 'error'):
        assert contrast(p[name], white) >= 4.5, name
    assert contrast(white, p['accent']) >= 4.5                    # button text on the accent
    assert contrast(p['muted'], p['surface']) >= 4.5              # muted text on the light surface
    for name in ('frame-text', 'frame-muted'):                    # navbar and footer text on the dark frame
        assert contrast(p[name], p['frame']) >= 4.5, name


def test_black_white_red(brand):
    # D38: the logo's black for the frame and the Run button, white page, the logo's red for the limit; no blue
    p = {k: str(v).upper() for k, v in brand.color.palette.items()}
    assert str(brand.color.primary).upper() == p['frame'] == p['accent'] == '#121315'
    assert str(brand.color.background).upper() == p['white'] == '#FFFFFF'
    assert p['red'] == p['error'] == '#AA3026' and p['red-on-dark'] == '#CE584C'
    assert 'navy' not in p and 'page' not in p
    rules = (APP / '_brand.yml').read_text(encoding='utf-8')
    rules = rules[rules.index('rules: |'):]
    assert not re.search(r'#22405F|#1B334C|#1F4E79|#F5F3EE', rules, re.I)


def test_contrast_of_every_ui_pair():
    import subprocess
    import sys
    out = subprocess.run([sys.executable, str(APP.parent / 'scripts' / 'check_contrast.py')], capture_output=True,
                         text=True)
    assert out.returncode == 0, out.stdout
    assert ', 0 required failing' in out.stdout


def test_ui_colours_are_not_data_colours(brand):
    # one colour, one meaning (D37, D38): no UI token equals a data colour of palette.toml
    p = {k: str(v).upper() for k, v in brand.color.palette.items()}
    pal = tomllib.loads((APP / 'palette.toml').read_text())
    data = {v.upper() for d in pal.values() if isinstance(d, dict) for v in d.values()
            if isinstance(v, str) and v.startswith('#')}
    for k in ('frame', 'frame-hover', 'frame-text', 'frame-muted', 'frame-line', 'red', 'red-on-dark', 'accent',
              'control-border', 'hover-grey', 'grid', 'error'):
        assert p[k] not in data, k


def test_self_hosted_font(brand):
    from shiny import ui
    fonts = brand.typography.fonts
    assert [f.family for f in fonts] == ['Inter'] and fonts[0].source == 'file'
    for f in fonts[0].files:
        assert (APP / str(f.path.root)).is_file()
    assert (APP / 'www' / 'fonts' / 'OFL-LICENSE.txt').is_file()
    css = ui.Theme.from_brand(APP / '_brand.yml').to_css()
    assert not re.search(r'fonts\.googleapis|fonts\.gstatic|@import\s+url', css)
    assert 'tabular-nums' in css


def test_logo_and_favicon_are_files(brand):
    for k in ('wordmark', 'icon'):
        assert (APP / str(brand.logo.images[k].path.root)).is_file()
