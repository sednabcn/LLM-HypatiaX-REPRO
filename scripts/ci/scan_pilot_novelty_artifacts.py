#!/usr/bin/env python3
"""Offline, deterministic content screen for query-aware pilot novelty candidates.

Scans Git-tracked files in the current checkout and readable members of ZIP/TAR/GZIP
archives. This is a candidate-finding aid, not a symbolic-equivalence proof.
"""
from __future__ import annotations

import argparse
import gzip
import hashlib
import io
import json
import re
import subprocess
import tarfile
import zipfile
from pathlib import Path
from typing import Iterable

MAX_MEMBER_BYTES = 64 * 1024 * 1024
TEXT_SUFFIXES = {
    ".py", ".ipynb", ".json", ".jsonl", ".csv", ".tsv", ".txt", ".md",
    ".rst", ".tex", ".yaml", ".yml", ".toml", ".xml", ".html", ".log",
    ".out", ".dat", ".ini", ".cfg", ".sql", ".r", ".jl", ".m", ".sage",
}

PATTERNS = {
    "PHY-01_newton_cooling": [
        r"newton(?:ian)?[ _-]+cool(?:ing|ed)?", r"law[ _-]+of[ _-]+cooling",
        r"ambient.{0,40}temperature", r"exponential.{0,40}relaxation",
        r"T\s*\(\s*t\s*\)\s*=.{0,100}exp\s*\(",
    ],
    "PHY-05_archimedes_buoyancy": [
        r"archimedes", r"buoyan(?:cy|t)", r"displaced[ _-]+fluid",
        r"F\s*[_\{]?B\s*[\}\]]?\s*=.{0,100}(?:rho|ρ).{0,80}g",
    ],
    "PHY-06_centripetal_acceleration": [
        r"centripetal", r"radial[ _-]+acceleration",
        r"a\s*[_\{]?c\s*[\}\]]?\s*=.{0,80}v\s*\^?\s*2.{0,40}/.{0,20}r",
    ],
    "PHY-07_linear_thermal_expansion": [
        r"linear[ _-]+thermal[ _-]+expansion", r"coefficient[ _-]+of[ _-]+linear[ _-]+expansion",
        r"thermal[ _-]+expansion", r"Δ\s*L\s*=.{0,100}(?:alpha|α)",
    ],
    "SYN-01_exponential_polynomial": [
        r"exp\s*\([^)]*-[^)]*x[^)]*\).{0,100}x\s*\^?\s*2",
        r"exponential.{0,60}polynomial",
    ],
    "SYN-02_log_rational": [
        r"log\s*\(\s*1\s*\+.{0,100}/\s*\(\s*1\s*\+",
        r"logarithmic.{0,60}rational",
    ],
    "SYN-03_damped_oscillatory": [
        r"(?:damped|exponential).{0,60}(?:sin|sine|sinusoid)",
        r"exp\s*\([^)]*-[^)]*x[^)]*\).{0,100}sin\s*\(",
    ],
    "SYN-04_saturating_rational_polynomial": [
        r"x\s*/\s*\([^)]*\+\s*x\s*\).{0,100}x\s*\^?\s*2",
        r"saturating.{0,60}rational",
    ],
}
COMPILED = {key: [re.compile(p, re.IGNORECASE) for p in values]
            for key, values in PATTERNS.items()}


def _decode(data: bytes) -> str | None:
    if len(data) > MAX_MEMBER_BYTES or b"\x00" in data[:8192]:
        return None
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError:
        return None


def scan_text(text: str, source: str) -> list[dict]:
    hits = []
    lines = text.splitlines()
    for family, regexes in COMPILED.items():
        for line_no, line in enumerate(lines, 1):
            for pattern in regexes:
                match = pattern.search(line)
                if match:
                    hits.append({
                        "family": family,
                        "source": source,
                        "line": line_no,
                        "pattern": pattern.pattern,
                        "snippet": line[max(0, match.start()-100):match.end()+160][:400],
                    })
                    break
    return hits


def scan_bytes(data: bytes, source: str) -> tuple[list[dict], list[str]]:
    """Scan text or supported archives; return hits and explicit skip notes."""
    notes: list[str] = []
    text = _decode(data)
    if text is not None:
        return scan_text(text, source), notes

    hits: list[dict] = []
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            for item in sorted(archive.infolist(), key=lambda x: x.filename):
                if item.is_dir() or item.file_size > MAX_MEMBER_BYTES:
                    if item.file_size > MAX_MEMBER_BYTES:
                        notes.append(f"{source}!{item.filename}: member exceeds size limit")
                    continue
                member = archive.read(item)
                decoded = _decode(member)
                if decoded is not None:
                    hits.extend(scan_text(decoded, f"{source}!{item.filename}"))
            return hits, notes
    except (zipfile.BadZipFile, OSError, EOFError):
        pass

    try:
        with tarfile.open(fileobj=io.BytesIO(data), mode="r:*") as archive:
            members = sorted((m for m in archive.getmembers() if m.isfile()),
                             key=lambda x: x.name)
            for item in members:
                if item.size > MAX_MEMBER_BYTES:
                    notes.append(f"{source}!{item.name}: member exceeds size limit")
                    continue
                stream = archive.extractfile(item)
                if stream is None:
                    continue
                decoded = _decode(stream.read(MAX_MEMBER_BYTES + 1))
                if decoded is not None:
                    hits.extend(scan_text(decoded, f"{source}!{item.name}"))
            return hits, notes
    except (tarfile.TarError, OSError, EOFError):
        pass

    try:
        decoded = _decode(gzip.decompress(data))
        if decoded is not None:
            return scan_text(decoded, source + "!<gzip-member>"), notes
    except (OSError, EOFError):
        pass

    notes.append(f"{source}: binary, unsupported archive, or undecodable text")
    return hits, notes


def tracked_paths(root: Path) -> list[Path]:
    result = subprocess.run(
        ["git", "-C", str(root), "ls-files", "-z"],
        check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
    )
    return [root / item.decode("utf-8", "surrogateescape")
            for item in result.stdout.split(b"\0") if item]


def run_scan(root: Path, paths: Iterable[Path] | None = None) -> dict:
    root = root.resolve()
    selected = sorted(paths if paths is not None else tracked_paths(root),
                      key=lambda p: str(p))
    hits: list[dict] = []
    skipped: list[str] = []
    inventory: list[dict] = []
    for path in selected:
        try:
            resolved = path if path.is_absolute() else root / path
            data = resolved.read_bytes()
            rel = str(resolved.relative_to(root))
        except (OSError, ValueError) as exc:
            skipped.append(f"{path}: {type(exc).__name__}: {exc}")
            continue
        inventory.append({"path": rel, "bytes": len(data),
                          "sha256": hashlib.sha256(data).hexdigest()})
        found, notes = scan_bytes(data, rel)
        hits.extend(found)
        skipped.extend(notes)
    hits.sort(key=lambda h: (h["family"], h["source"], h["line"], h["pattern"]))
    return {
        "schema": "query_aware_pilot_artifact_scan_v1",
        "scan_mode": "current_checkout_git_tracked_files",
        "tracked_path_count_requested": len(selected),
        "files_read": len(inventory),
        "bytes_read": sum(item["bytes"] for item in inventory),
        "inventory": inventory,
        "hit_count": len(hits),
        "hits": hits,
        "skip_count": len(skipped),
        "skipped": sorted(skipped),
        "limitations": [
            "String and line-pattern screen only; not symbolic equivalence.",
            "Scans tracked files in this checkout only, not deleted blobs, other refs, unreachable commits, or external workflow artifacts.",
            "Archive members larger than the configured limit and binary/undecodable files are not content-scanned.",
            "A missing hit is not evidence of mathematical novelty.",
        ],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path.cwd())
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    report = run_scan(args.root)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n",
                           encoding="utf-8")
    print(f"SCANNED files={report['files_read']} bytes={report['bytes_read']} "
          f"hits={report['hit_count']} skipped={report['skip_count']}")
    print(f"REPORT {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
