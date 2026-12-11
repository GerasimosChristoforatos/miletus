"""WCAG 2.2 contrast of every UI colour pair of Miletus (D37).

Text needs 4.5:1 (1.4.3); UI components, their states and focus rings need 3:1 (1.4.11). Pairs marked
"informational" are decorative or redundant with a text cue and are reported, not required.

The ratio is the WCAG 2.2 definition: (L1 + 0.05) / (L2 + 0.05), L the relative luminance of sRGB colours.
A translucent colour is first composited over the backdrop named with it.

    python scripts/check_contrast.py            # prints the table, exits 1 on any required failure
    python scripts/check_contrast.py --markdown # the same as a Markdown table
"""
import os
import sys

from ruamel.yaml import YAML

HERE = os.path.dirname(os.path.abspath(__file__))
BRAND = os.path.join(HERE, '..', 'app', '_brand.yml')

TEXT, UI, INFO = 4.5, 3.0, None

# Bootstrap 5.3 colours the app uses as they are (alerts and error text), from bootstrap.css 5.3.
BS = {'success-text': '#0A3622', 'success-bg': '#D1E7DD', 'warning-text': '#664D03', 'warning-bg': '#FFF3CD',
      'danger-text': '#58151C', 'danger-bg': '#F8D7DA', 'danger-border': '#DC3545'}
# The strategy tints of the lever cards: the published strategy colour at 10 % over white (_brand.yml rules).
TINT = {'avoid': ('#C16131', '#F9EFEA'), 'switch': ('#8E5B7E', '#F4EFF2'), 'improve': ('#8197BC', '#F2F5F8')}


def palette():
    with open(BRAND) as f:
        return YAML(typ='safe').load(f)['color']['palette']


def luminance(hex_colour):
    h = hex_colour.lstrip('#')
    c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    c = [x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c]
    return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]


def ratio(a, b):
    la, lb = sorted((luminance(a), luminance(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def over(hex_colour, alpha, backdrop):
    """A colour with opacity alpha composited over an opaque backdrop."""
    f, b = hex_colour.lstrip('#'), backdrop.lstrip('#')
    return '#' + ''.join(f'{round(int(f[i:i + 2], 16) * alpha + int(b[i:i + 2], 16) * (1 - alpha)):02X}'
                         for i in (0, 2, 4))


def pairs():
    p = palette()
    ink, muted, navy, navy_dark = p['ink'], p['muted'], p['navy'], p['navy-dark']
    white, page, border, hover = p['white'], p['page'], p['control-border'], p['hover-grey']
    overlay = over(page, 0.88, white)          # the pause overlay over a white card (its lightest backdrop)
    rows = [
        # (what, foreground, background, need)
        ('Body text on cards', ink, white, TEXT),
        ('Body text on the page', ink, page, TEXT),
        ('Secondary text on cards', muted, white, TEXT),
        ('Secondary text on the page (run bar, footer)', muted, page, TEXT),
        ('Headings and links on cards', navy, white, TEXT),
        ('Headings and links on the page', navy, page, TEXT),
        ('Run button: white text on navy', white, navy, TEXT),
        ('Run button hover: white text on dark navy', white, navy_dark, TEXT),
        ('Neutral button: ink text on white', ink, white, TEXT),
        ('Neutral button hover: ink text on light grey', ink, hover, TEXT),
        ('Toast: white text on ink', white, ink, TEXT),
        ('Pause overlay note: secondary text on the overlay', muted, overlay, TEXT),
        ('Validated flag: text on green', BS['success-text'], BS['success-bg'], TEXT),
        ('Exploratory flag and stale note: text on amber', BS['warning-text'], BS['warning-bg'], TEXT),
        ('Error box: text on red', BS['danger-text'], BS['danger-bg'], TEXT),
        ('Error text on cards', p['error'], white, TEXT),
        ('Error text on the page (run bar)', p['error'], page, TEXT),
    ]
    for s, (full, tint) in TINT.items():
        rows += [(f'Lever card ({s}): ink text on the tint', ink, tint, TEXT),
                 (f'Lever card ({s}): secondary text on the tint', muted, tint, TEXT),
                 (f'Lever card ({s}): radio border on the tint', border, tint, UI),
                 (f'Lever card ({s}): checked radio (navy) on the tint', navy, tint, UI),
                 (f'Lever card ({s}): focus ring on the tint', navy, tint, UI),
                 (f'Lever card ({s}): left border on the page (the group label names it)', full, page, INFO),
                 (f'Lever card ({s}): left border on the tint (the group label names it)', full, tint, INFO)]
    rows += [
        ('Neutral button border on white', border, white, UI),
        ('Neutral button border on the page', border, page, UI),
        ('Form control border on white', border, white, UI),
        ('Invalid form control border (red) on white', BS['danger-border'], white, UI),
        ('Checked radio and checkbox (navy) on white', navy, white, UI),
        ('Active tab underline (navy) on the white navbar', navy, white, UI),
        ('Focus ring (navy) on white', navy, white, UI),
        ('Focus ring (navy) on the page', navy, page, UI),
        ('Run button (navy) on the page', navy, page, UI),
        ('Value box and verdict stripe (navy) on white', navy, white, INFO),
        ('Card border on the page', p['grid'], page, INFO),
    ]
    return rows


def main(argv):
    md = '--markdown' in argv
    fail = 0
    out = []
    for what, fg, bg, need in pairs():
        r = ratio(fg, bg)
        ok = need is None or r >= need
        fail += not ok
        res = 'informational' if need is None else ('pass' if ok else 'FAIL')
        out.append((what, fg, bg, f'{r:.2f}:1', '—' if need is None else f'{need:g}:1', res))
    if md:
        print('| Pair | Foreground | Background | Ratio | Needs | Result |\n|---|---|---|---|---|---|')
        for row in out:
            print('| ' + ' | '.join(row) + ' |')
    else:
        for row in out:
            print(f'{row[0]:<72} {row[1]} on {row[2]}  {row[3]:>8}  needs {row[4]:>5}  {row[5]}')
    print(f'\n{len(out)} pairs, {fail} required failing')
    return 1 if fail else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
