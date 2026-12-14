#!/usr/bin/env python3
"""Merge independently validated Exp2 Feynman extrapolation domain shards."""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import sys
from pathlib import Path

from validate_exp2_extrap_worker import validate_worker_outputs


def _read_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def aggregate(shards_root: Path, output_dir: Path, expected_domains: list[str]) -> dict:
    expected_domains = [item for item in expected_domains if item]
    if len(expected_domains) != 11 or len(set(expected_domains)) != 11:
        raise ValueError("the complete Exp2 extrapolation campaign requires 11 unique Feynman domains")

    artifacts = sorted(
        path for path in shards_root.glob("results-exp2_feynman_extrap-shard*")
        if path.is_dir()
    )
    by_shard: dict[int, Path] = {}
    for artifact in artifacts:
        match = re.fullmatch(r"results-exp2_feynman_extrap-shard(\d+)", artifact.name)
        if not match:
            continue
        shard = int(match.group(1))
        if shard in by_shard:
            raise ValueError(f"duplicate artifact for shard {shard}")
        by_shard[shard] = artifact

    output_dir.mkdir(parents=True, exist_ok=True)
    worker_root = output_dir / "worker_shards"
    # A resumed run may legitimately omit domains already completed in a
    # prior campaign. Reuse their committed, validated worker directories.
    for shard in range(len(expected_domains)):
        if shard not in by_shard:
            committed = worker_root / f"shard{shard}"
            if committed.is_dir():
                by_shard[shard] = committed

    expected_shards = set(range(len(expected_domains)))
    if set(by_shard) != expected_shards:
        raise ValueError(
            f"expected artifacts or committed checkpoints for shards {sorted(expected_shards)}, "
            f"found {sorted(by_shard)}"
        )
    previous = output_dir / "_previous_runs"
    previous.mkdir(exist_ok=True)
    stale_patterns = (
        "protocol_core_extrap_*.json", "benchmark_results_extrap*.json",
        "discovery_reports_extrap.json", "exp2_gate_diagnostics.json",
        "exp2_extrap_summary.json", ".exp2_extrap_aggregate_start",
    )
    old_files = [p for pattern in stale_patterns for p in output_dir.glob(pattern) if p.is_file()]
    if old_files:
        backup = previous / "pre-run"
        backup.mkdir(parents=True, exist_ok=True)
        for path in old_files:
            shutil.move(str(path), str(backup / path.name))

    worker_root.mkdir(parents=True, exist_ok=True)

    marker = output_dir / ".exp2_extrap_aggregate_start"
    marker.touch()

    benchmark_rows: list[dict] = []
    for shard, artifact in sorted(by_shard.items()):
        domain = expected_domains[shard]
        summary_path = artifact / "exp2_extrap_summary.json"
        benchmark_path = artifact / "benchmark_results_extrap.json"
        if not summary_path.is_file() or not benchmark_path.is_file():
            raise ValueError(
                f"shard {shard} ({domain}) is incomplete: summary={summary_path.is_file()}, "
                f"benchmark={benchmark_path.is_file()}"
            )
        summary = _read_json(summary_path)
        protocol_manifest = summary.get("protocol_files")
        if not isinstance(protocol_manifest, list) or len(protocol_manifest) != 1:
            raise ValueError(f"shard {shard} ({domain}) summary must identify exactly one current protocol file")
        protocol_name = protocol_manifest[0].get("file") if isinstance(protocol_manifest[0], dict) else None
        protocol_files = [artifact / protocol_name] if isinstance(protocol_name, str) else []
        if len(protocol_files) != 1 or not protocol_files[0].is_file():
            raise ValueError(f"shard {shard} ({domain}) current protocol file is missing")
        protocol_meta = protocol_manifest[0]
        protocol_digest = hashlib.sha256(protocol_files[0].read_bytes()).hexdigest()
        if protocol_meta.get("sha256") != protocol_digest:
            raise ValueError(f"shard {shard} ({domain}) protocol checksum mismatch")
        benchmark_meta = summary.get("benchmark_file", {})
        benchmark_digest = hashlib.sha256(benchmark_path.read_bytes()).hexdigest()
        if not isinstance(benchmark_meta, dict) or benchmark_meta.get("sha256") != benchmark_digest:
            raise ValueError(f"shard {shard} ({domain}) benchmark checksum mismatch")
        if summary.get("worker_outputs_complete") is not True or summary.get("status") != "complete":
            raise ValueError(f"shard {shard} ({domain}) is not marked complete")
        if summary.get("expected_domains") != [domain]:
            raise ValueError(
                f"shard {shard} expected domain {domain!r}, "
                f"summary reports {summary.get('expected_domains')!r}"
            )
        rows = _read_json(benchmark_path)
        if not isinstance(rows, list) or not rows:
            raise ValueError(f"shard {shard} ({domain}) has no benchmark rows")
        if {str(row.get("domain") or "") for row in rows if isinstance(row, dict)} != {domain}:
            raise ValueError(f"shard {shard} benchmark rows do not belong exclusively to {domain}")
        benchmark_rows.extend(rows)

        destination = worker_root / f"shard{shard}"
        if artifact.resolve() != destination.resolve():
            if destination.exists():
                shutil.rmtree(destination)
            shutil.copytree(artifact, destination)
        protocol_destination = output_dir / f"protocol_core_extrap_shard{shard}_{protocol_files[0].name}"
        shutil.copyfile(protocol_files[0], protocol_destination)
        protocol_destination.touch()

    (output_dir / "benchmark_results_extrap.json").write_text(
        json.dumps(benchmark_rows, indent=2, allow_nan=False) + "\n",
        encoding="utf-8",
    )
    summary = validate_worker_outputs(output_dir, marker, expected_domains)
    summary["worker_shard_count"] = len(by_shard)
    summary["worker_artifacts"] = [
        {"shard": shard, "artifact": artifact.name, "domain": expected_domains[shard]}
        for shard, artifact in sorted(by_shard.items())
    ]
    summary_path = output_dir / "exp2_extrap_summary.json"
    summary_path.write_text(json.dumps(summary, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    print(
        f"[exp2-extrap-aggregate] complete: {len(by_shard)} shards, "
        f"{summary['equation_count']} equations, {summary['expected_method_equation_rows']} method/equation rows"
    )
    return summary


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--shards-root", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--expected-domains", required=True)
    args = parser.parse_args()
    aggregate(args.shards_root, args.output_dir, args.expected_domains.split())
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        raise SystemExit(f"::error::Exp2 extrapolation shard aggregation failed: {exc}")
