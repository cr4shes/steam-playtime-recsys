"""Future JSON artifacts: deterministic UTF-8 bytes, one final LF, no text translation.

Readers and SHA-256 checks remain byte-exact. This does not normalize or migrate
historical files, and does not redefine numerical/configuration hash contracts.
"""
from __future__ import annotations

import json
from pathlib import Path


def json_bytes(value, *, indent=2, separators=None, sort_keys=True):
    return (json.dumps(value, ensure_ascii=True, allow_nan=False, indent=indent,
                       separators=separators, sort_keys=sort_keys)+'\n').encode('utf-8')


def write_json(path, value, *, exclusive=False, indent=2, separators=None, sort_keys=True):
    # Serialize first: a nonfinite value must not leave an apparent result file.
    raw = json_bytes(value, indent=indent, separators=separators, sort_keys=sort_keys)
    with Path(path).open('xb' if exclusive else 'wb') as stream:
        stream.write(raw)
