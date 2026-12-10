"""Shareable links: a run's settings in the page URL, and back (Step 4, D).

encode(cfg) gives the settings that differ from the defaults (record.settings: every RunConfig field as RunConfig takes
it back; JSON, so numbers keep their shortest exact form and the constant rate stays the text entered), compact JSON,
base64url without padding, prefixed with the format version. decode(text) gives the RunConfig back; RunConfig checks
every value again, so a link cannot carry anything a user could not set. A round trip gives an equal RunConfig and
therefore the same run (tests/test_share.py).
"""
from __future__ import annotations

import base64
import json

from miletus.config import RunConfig
from miletus.record import settings

VERSION = '1'
PARAM = 's'                                   # the URL query parameter: ?s=<encode(cfg)>


def encode(cfg: RunConfig) -> str:
    d, base = settings(cfg), settings(RunConfig())
    diff = {k: v for k, v in d.items() if base.get(k, object()) != v}
    if diff.get('preset', cfg.preset) != 'none' and 'preset_level' in d:
        diff['preset_level'] = d['preset_level']                   # a preset always travels with its level
    raw = json.dumps(diff, separators=(',', ':'), sort_keys=True, ensure_ascii=False).encode()
    return VERSION + base64.urlsafe_b64encode(raw).decode().rstrip('=')


def decode(text: str) -> RunConfig:
    if not text or text[0] != VERSION:
        raise ValueError('This link was made by another version of Miletus or is incomplete.')
    body = text[1:]
    try:
        raw = base64.urlsafe_b64decode(body + '=' * (-len(body) % 4))
        d = json.loads(raw.decode())
    except (ValueError, UnicodeDecodeError):       # binascii.Error and JSONDecodeError are ValueErrors
        raise ValueError('This link is damaged or incomplete: it could not be read. Copy the whole link again.')
    if not isinstance(d, dict):
        raise ValueError('This link does not hold settings.')
    return RunConfig(**d)
