# Miletus addition (not paper code).
"""Reader for the active country pack's settings (``packs/<pack>/settings.toml``).

The paper kept its New Zealand settings as Python literals in the modules; Miletus
moves them to the pack and the modules read them back here, so the values the
model sees are the same Python values as before:

* TOML arrays are returned as tuples (every moved paper literal was a tuple);
* the string ``"<none>"`` is returned as ``None`` (TOML has no null);
* integers stay ``int`` and floats stay ``float`` (TOML keeps the distinction;
  floats are parsed with ``float()``, so a decimal literal gives the same double).

Each call returns a fresh copy, so a module that mutates its constant cannot
change what the next ``importlib.reload`` sees (the paper reloads projection.py
between runs).
"""
import copy
import functools
import os
import tomllib

import _paths

NONE = '<none>'


@functools.lru_cache(maxsize=None)
def _load(path):
    with open(path, 'rb') as f:
        return tomllib.load(f)


def _py(v):
    if isinstance(v, list):
        return tuple(_py(x) for x in v)
    if isinstance(v, dict):
        return {k: _py(x) for k, x in v.items()}
    if v == NONE:
        return None
    return v


def settings_path():
    return os.path.join(_paths.PACK_DIR, 'settings.toml')


def get(key):
    """Value of ``section.NAME`` from the active pack, e.g. ``get('projection.COMPLETION_RATE')``."""
    section, name = key.split('.', 1)
    data = _load(settings_path())
    try:
        v = data[section][name]
    except KeyError:
        raise KeyError(f'{key} is not set in {settings_path()}') from None
    return _py(copy.deepcopy(v))
