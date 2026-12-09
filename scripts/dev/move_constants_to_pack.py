"""Development tool (Step 1): move paper constants from a core module into packs/nz/settings.toml.

For each named top-level constant it
  1. reads the ORIGINAL literal from the unchanged paper copy (git commit given by --from),
  2. appends it to packs/nz/settings.toml under [<section>] with the paper line and comment,
  3. replaces the assignment in miletus/core/<module> by `NAME = _pack.get('<section>.NAME')`,
  4. records repr(original value) in tests/fixtures/paper_v5.0.0/moved_constants.json, which
     tests/test_pack.py compares with repr(_pack.get(...)) (same value AND same Python type).
Only literals are moved (ast.literal_eval); anything else is refused.

Usage: python scripts/dev/move_constants_to_pack.py --from 347b6b5 MODULE SECTION NAME [NAME ...]
"""
import argparse
import ast
import json
import os
import subprocess

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
TOML = os.path.join(REPO, 'packs', 'nz', 'settings.toml')
FIX = os.path.join(REPO, 'tests', 'fixtures', 'paper_v5.0.0', 'moved_constants.json')


def toml_value(v):
    if v is None:
        return '"<none>"'
    if isinstance(v, bool):
        return 'true' if v else 'false'
    if isinstance(v, (int, float)):
        r = repr(v)
        assert float(r) == v
        return r
    if isinstance(v, str):
        assert v != '<none>'
        return json.dumps(v)
    if isinstance(v, tuple):
        return '[' + ', '.join(toml_value(x) for x in v) + ']'
    if isinstance(v, dict):
        return '{ ' + ', '.join(f'{json.dumps(k)} = {toml_value(x)}' for k, x in v.items()) + ' }'
    raise TypeError(f'cannot move {type(v).__name__}: {v!r}')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--from', dest='rev', required=True)
    ap.add_argument('module')
    ap.add_argument('section')
    ap.add_argument('names', nargs='+')
    a = ap.parse_args()
    rel = f'miletus/core/{a.module}'
    orig_src = subprocess.run(['git', 'show', f'{a.rev}:{rel}'], cwd=REPO, check=True,
                              capture_output=True, text=True).stdout
    orig_lines = orig_src.splitlines()
    orig = {}
    for n in ast.parse(orig_src).body:
        if isinstance(n, ast.Assign) and len(n.targets) == 1 and isinstance(n.targets[0], ast.Name):
            orig[n.targets[0].id] = n
    path = os.path.join(REPO, rel)
    src = open(path).read()
    cur = {n.targets[0].id: n for n in ast.parse(src).body
           if isinstance(n, ast.Assign) and len(n.targets) == 1 and isinstance(n.targets[0], ast.Name)}
    lines = src.splitlines(keepends=True)
    fix = json.load(open(FIX)) if os.path.exists(FIX) else {}
    toml_out = [] if os.path.exists(TOML) and f'[{a.section}]' in open(TOML).read() else [f'\n[{a.section}]\n']
    edits = []
    for name in a.names:
        o = orig[name]
        v = ast.literal_eval(o.value)
        stmt = orig_lines[o.lineno - 1:o.end_lineno]
        cmt = stmt[-1].split('#', 1)[1].strip() if '#' in stmt[-1] and not stmt[-1].strip().startswith('#') else ''
        toml_out.append(f'# paper {a.module}:{o.lineno}' + (f'  ({cmt})' if cmt else '') + '\n')
        toml_out.append(f'{name} = {toml_value(v)}\n')
        fix[f'{a.section}.{name}'] = repr(v)
        c = cur[name]
        edits.append((c.lineno, c.end_lineno, f"{name} = _pack.get('{a.section}.{name}')  "
                      f"# MILETUS: value in packs/<pack>/settings.toml [{a.section}]" + (f"; paper: {cmt}" if cmt else "") + "\n"))
    for lo, hi, new in sorted(edits, reverse=True):
        lines[lo - 1:hi] = [new]
    src = ''.join(lines)
    if 'import _pack' not in src:
        # after the last top-level import that precedes the first moved constant
        first = min(cur[n].lineno for n in a.names)
        tree = ast.parse(src)
        last = max(n.end_lineno for n in tree.body if isinstance(n, (ast.Import, ast.ImportFrom)) and n.lineno < first)
        ls = src.splitlines(keepends=True)
        ls.insert(last, 'import _pack  # noqa: E402  # MILETUS: country-pack settings\n')
        src = ''.join(ls)
    open(path, 'w').write(src)
    with open(TOML, 'a') as f:
        f.writelines(toml_out)
    with open(FIX, 'w') as f:
        json.dump(fix, f, indent=1, sort_keys=True)
        f.write('\n')
    print(f'moved {len(a.names)} constants from {rel} to [{a.section}]')


if __name__ == '__main__':
    main()
