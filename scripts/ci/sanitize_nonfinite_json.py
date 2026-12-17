#!/usr/bin/env python3
"""Rewrite NaN/Infinity tokens as null in imported Exp2 result JSON files.

Benchmark writers already serialise non-finite floats as null. Files imported
from an earlier run (resume) may predate that or come from the checkpoint
writer, and the worker validator rejects non-standard JSON tokens. This turns
only the non-finite tokens into null (the same convention the writers use) and
reports each changed file; all other content is left untouched.
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

PATTERNS = ("protocol_core_extrap_*.json", "benchmark_results_extrap.json")


def _clean(obj, counter):
    if isinstance(obj, dict):
        return {k: _clean(v, counter) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_clean(v, counter) for v in obj]
    if isinstance(obj, float) and not math.isfinite(obj):
        counter[0] += 1
        return None
    return obj


def sanitize(directory: Path) -> int:
    changed = 0
    for pattern in PATTERNS:
        for path in sorted(directory.rglob(pattern)):
            data = json.loads(path.read_text(encoding="utf-8"))  # accepts NaN
            counter = [0]
            cleaned = _clean(data, counter)
            if counter[0]:
                path.write_text(
                    json.dumps(cleaned, indent=2, allow_nan=False) + "\n", encoding="utf-8"
                )
                print(f"sanitized {counter[0]} non-finite value(s) -> null in {path}")
                changed += 1
    print(f"sanitize_nonfinite_json: {changed} file(s) changed under {directory}")
    return changed


if __name__ == "__main__":
    sanitize(Path(sys.argv[1]))
