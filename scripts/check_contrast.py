"""WCAG 2.2 contrast of every UI colour pair of Miletus (D37, D38).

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
    ink, muted, white, grid = p['ink'], p['muted'], p['white'], p['grid']
    border, hover = p['control-border'], p['hover-grey']
    frame, frame_hover, frame_text, frame_muted = p['frame'], p['frame-hover'], p['frame-text'], p['frame-muted']
    frame_line = p['frame-line']
    red, red_dark, error = p['red'], p['red-on-dark'], p['error']
    overlay = over(white, 0.9, ink)            # the pause overlay over ink text (its darkest backdrop)
    rows = [
        # (what, foreground, background, need)
        ('Body text on the page and cards', ink, white, TEXT),
        ('Secondary text on the page and cards', muted, white, TEXT),
        ('Headings and links (ink) on white', ink, white, TEXT),
        ('Neutral button hover: ink text on light grey', ink, hover, TEXT),
        ('Secondary text on light grey (hover, surface)', muted, hover, TEXT),
        ('Run button: white text on the logo black', white, frame, TEXT),
        ('Run button hover: white text on dark grey', white, frame_hover, TEXT),
        ('Published Scenario button: white text on dark grey', white, p['scenario'], TEXT),
        ('Published Scenario button hover: white text on lighter grey', white, p['scenario-hover'], TEXT),
        ('Navbar: active tab label on the frame', frame_text, frame, TEXT),
        ('Navbar: inactive tab label on the frame', frame_muted, frame, TEXT),
        ('Navbar: edition code and beta badge on the frame', frame_text, frame, TEXT),
        ('Footer: text on the frame', frame_muted, frame, TEXT),
        ('Footer: link on the frame', frame_text, frame, TEXT),
        ('Toast: white text on the logo black', white, frame, TEXT),
        ('Pause overlay: card text on white', ink, white, TEXT),
        ('Pause overlay note: secondary text on the overlay', muted, overlay, TEXT),
        ('Published status chip: text on green', BS['success-text'], BS['success-bg'], TEXT),
        ('Exploratory status chip and stale note: text on amber', BS['warning-text'], BS['warning-bg'], TEXT),
        ('Error text (logo red) on white', error, white, TEXT),
        ('Error box: ink text on white', ink, white, TEXT),
        # Getting Started, "Two ways to cut carbon" (1.4.0): the rectangle #E4E4E4, the area within the budget white at
        # 72 % over it; the budget curve and its label in the AR red; arrows in the strategy colours
        ('Explainer: ink label on the rectangle', ink, '#E4E4E4', TEXT),
        ('Explainer: secondary label on the area within the budget', muted, over(white, 0.72, '#E4E4E4'), TEXT),
        ('Explainer: budget label (AR red) on white', '#C9483F', white, TEXT),
        ('Explainer: budget curve (AR red) on the rectangle', '#C9483F', '#E4E4E4', UI),
        ('Explainer: Avoid arrow on white', TINT['avoid'][0], white, UI),
        ('Explainer: Switch arrow on white', TINT['switch'][0], white, UI),
        ('Explainer: Improve stripe beside the Switch arrow (the label names it)', TINT['improve'][0], white, INFO),
        ('Getting Started: step number, white on ink', white, ink, TEXT),
    ]
    for s, (full, tint) in TINT.items():
        rows += [(f'Lever card ({s}): ink text on the tint', ink, tint, TEXT),
                 (f'Lever card ({s}): secondary text on the tint', muted, tint, TEXT),
                 (f'Lever card ({s}): radio border on the tint', border, tint, UI),
                 (f'Lever card ({s}): checked radio (black) on the tint', frame, tint, UI),
                 (f'Lever card ({s}): focus ring (ink) on the tint', ink, tint, UI),
                 (f'Lever card ({s}): left border on white (the group label names it)', full, white, INFO),
                 (f'Lever card ({s}): left border on the tint (the group label names it)', full, tint, INFO)]
    rows += [
        ('Neutral button border on white', border, white, UI),
        ('Form control border on white', border, white, UI),
        ('Invalid form control border (logo red) on white', error, white, UI),
        ('Error box border (logo red) on white', error, white, UI),
        ('Checked radio and checkbox (black) on white', frame, white, UI),
        ('Run button (black) on white', frame, white, UI),
        ('Published Scenario button (dark grey) on white', p['scenario'], white, UI),
        ('Focus ring (ink) on white', ink, white, UI),
        ('Focus ring on the frame (off-white)', frame_text, frame, UI),
        ('Navbar: tab icon strokes (as the label) on the frame', frame_muted, frame, UI),
        ('Navbar: tab icon fill on the frame (the label names the tab)', frame_line, frame, INFO),
        ('Navbar: active-tab underline (dark logo red) on the frame', red_dark, frame, UI),
        ('Navbar: menu button border on the frame', frame_muted, frame, UI),
        ('Navbar rule (logo red) on white', red, white, INFO),
        ('Navbar rule (logo red) on the frame', red, frame, INFO),
        ('Navbar: beta badge border and tab hover underline on the frame', frame_line, frame, INFO),
        ('Value box and verdict accent line (ink) on white', ink, white, INFO),
        ('Card border on white', grid, white, INFO),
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
