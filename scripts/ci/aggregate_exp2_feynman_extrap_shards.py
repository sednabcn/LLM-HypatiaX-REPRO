#!/usr/bin/env python3
"""Validate and combine isolated Exp2 Feynman extrapolation worker artifacts."""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import sys
from pathlib import Path

EXPECTED_DOMAINS = [
    "feynman_biology", "feynman_chemistry", "feynman_electrochemistry",
    "feynman_electromagnetism", "feynman_electrostatics", "feynman_magnetism",
    "feynman_mechanics", "feynman_optics", "feynman_probability",
    "feynman_quantum", "feynman_thermodynamics",
]


def _reject_nonfinite(token: str) -> None:
    raise ValueError(f"non-standard JSON numeric token: {token}")


def _finite_float(token: str) -> float:
    value = float(token)
    if not __import__("math").isfinite(value):
        raise ValueError(f"non-finite JSON numeric value: {token}")
    return value


def _load(path: Path):
    return json.loads(
        path.read_text(encoding="utf-8"),
        parse_constant=_reject_nonfinite,
        parse_float=_finite_float,
    )


def aggregate(artifacts_dir: Path, output_dir: Path, marker: Path) -> dict:
    artifacts_dir = artifacts_dir.resolve()
    output_dir.mkdir(parents=True, exist_ok=True)
    marker.parent.mkdir(parents=True, exist_ok=True)
    marker.touch()

    shard_dirs = sorted(
        path for path in artifacts_dir.glob("results-exp2_feynman_extrap-shard*")
        if path.is_dir()
    )
    if len(shard_dirs) != 3:
        raise ValueError(f"expected exactly 3 worker artifacts, found {len(shard_dirs)}")
    shard_numbers = [
        int(path.name.rsplit("shard", 1)[-1])
        for path in shard_dirs
        if path.name.rsplit("shard", 1)[-1].isdigit()
    ]
    if len(shard_numbers) != 3 or set(shard_numbers) != {0, 1, 2}:
        raise ValueError(f"expected worker shard IDs 0, 1, 2; found {sorted(shard_numbers)}")

    seen_domains: set[str] = set()
    benchmark_rows: list[dict] = []
    protocol_sources: list[tuple[Path, int]] = []
    shard_summaries = []
    expected_run_identity: tuple[str, str, str] | None = None
    for shard_dir in shard_dirs:
        suffix = shard_dir.name.rsplit("shard", 1)[-1]
        if not suffix.isdigit():
            raise ValueError(f"invalid shard artifact name: {shard_dir.name}")
        shard = int(suffix)
        summary_path = shard_dir / "exp2_extrap_summary.json"
        benchmark_path = shard_dir / "benchmark_results_extrap.json"
        if not summary_path.is_file() or not benchmark_path.is_file():
            raise ValueError(f"{shard_dir.name} is missing its summary or benchmark JSON")
        summary = _load(summary_path)
        if not isinstance(summary, dict):
            raise ValueError(f"{shard_dir.name} summary must be a JSON object")
        if summary.get("step") != "exp2_feynman_extrap":
            raise ValueError(f"{shard_dir.name} summary has an unexpected step identity")
        if summary.get("worker_outputs_complete") is not True or summary.get("status") != "complete":
            raise ValueError(f"{shard_dir.name} is not marked complete")

        # A three-artifact bundle is only one run when every worker proves the
        # same Actions run, attempt, and source revision. Never combine shards
        # recovered from different runs or commits.
        summary_shard = summary.get("shard")
        if summary_shard is not None and str(summary_shard) != str(shard):
            raise ValueError(
                f"{shard_dir.name} summary shard identity {summary_shard!r} "
                f"does not match artifact shard {shard}"
            )
        run_identity = (
            summary.get("run_id"),
            summary.get("run_attempt"),
            summary.get("git_sha"),
        )
        if any(not isinstance(value, str) or not value.strip() for value in run_identity):
            raise ValueError(
                f"{shard_dir.name} summary must record run_id, run_attempt, and git_sha"
            )
        if expected_run_identity is None:
            expected_run_identity = run_identity
        elif run_identity != expected_run_identity:
            raise ValueError(
                "worker artifacts do not belong to the same Actions run/attempt/commit: "
                f"expected={expected_run_identity}, found={run_identity} in {shard_dir.name}"
            )

        domains = summary.get("expected_domains")
        if (
            not isinstance(domains, list) or not domains
            or any(not isinstance(domain, str) or domain not in EXPECTED_DOMAINS for domain in domains)
            or len(domains) != len(set(domains))
        ):
            raise ValueError(f"{shard_dir.name} has an invalid expected_domains manifest")
        overlap = seen_domains.intersection(domains)
        if overlap:
            raise ValueError(f"duplicate domain ownership across workers: {sorted(overlap)}")
        seen_domains.update(domains)

        rows = _load(benchmark_path)
        if not isinstance(rows, list) or not rows:
            raise ValueError(f"{shard_dir.name} benchmark output must be a non-empty list")
        expected_rows = summary.get("expected_method_equation_rows")
        recorded_rows = summary.get("benchmark_row_count")
        if (
            isinstance(expected_rows, bool) or not isinstance(expected_rows, int)
            or expected_rows <= 0 or expected_rows != len(rows)
            or isinstance(recorded_rows, bool) or not isinstance(recorded_rows, int)
            or recorded_rows != len(rows)
        ):
            raise ValueError(
                f"{shard_dir.name} benchmark row count does not match its validated worker summary"
            )
        row_identities = []
        for row_index, row in enumerate(rows):
            if not isinstance(row, dict):
                raise ValueError(f"{shard_dir.name} benchmark row[{row_index}] must be an object")
            identity = (row.get("domain"), row.get("test"), row.get("method"))
            if any(not isinstance(value, str) or not value for value in identity):
                raise ValueError(f"{shard_dir.name} benchmark row[{row_index}] has invalid identity")
            if not isinstance(row.get("success"), bool):
                raise ValueError(f"{shard_dir.name} benchmark row {identity} lacks a success boolean")
            row_identities.append(identity)
        if len(row_identities) != len(set(row_identities)):
            raise ValueError(f"{shard_dir.name} benchmark output contains duplicate method/equation identities")
        row_domains = {row.get("domain") for row in rows}
        if row_domains != set(domains):
            raise ValueError(
                f"{shard_dir.name} benchmark domain coverage differs from manifest: "
                f"manifest={sorted(domains)}, rows={sorted(str(x) for x in row_domains)}"
            )
        benchmark_rows.extend(rows)
        shard_benchmark = shard_dir / f"benchmark_results_extrap_shard{shard}.json"
        protocol_manifest = summary.get("protocol_files")
        if not isinstance(protocol_manifest, list):
            raise ValueError(f"{shard_dir.name} summary is missing its protocol manifest")
        if len(protocol_manifest) != len(domains) or not all(isinstance(item, dict) for item in protocol_manifest):
            raise ValueError(f"{shard_dir.name} protocol manifest must contain one object per assigned domain")
        protocol_names = [item.get("file") for item in protocol_manifest]
        if len(protocol_names) != len(domains) or len(protocol_names) != len(set(protocol_names)):
            raise ValueError(
                f"{shard_dir.name} must manifest one unique protocol file per assigned domain"
            )
        protocols = []
        manifested_domains: list[str] = []
        for name in protocol_names:
            if not isinstance(name, str) or Path(name).name != name:
                raise ValueError(f"{shard_dir.name} has an unsafe protocol filename")
            protocol_path = shard_dir / name
            if not protocol_path.is_file():
                raise ValueError(f"{shard_dir.name} is missing manifested protocol file {name}")
            manifest_entry = next(
                item for item in protocol_manifest
                if isinstance(item, dict) and item.get("file") == name
            )
            if (
                not isinstance(manifest_entry.get("sha256"), str)
                or manifest_entry.get("sha256") != hashlib.sha256(protocol_path.read_bytes()).hexdigest()
                or isinstance(manifest_entry.get("bytes"), bool)
                or manifest_entry.get("bytes") != protocol_path.stat().st_size
            ):
                raise ValueError(
                    f"{shard_dir.name} protocol manifest integrity mismatch for {name}"
                )
            protocol = _load(protocol_path)
            tests = protocol.get("tests") if isinstance(protocol, dict) else None
            if not isinstance(tests, list) or not tests:
                raise ValueError(f"{shard_dir.name} protocol {name} has no test records")
            test_domains = {
                test.get("domain") for test in tests if isinstance(test, dict)
            }
            if len(test_domains) != 1 or not all(isinstance(test, dict) for test in tests):
                raise ValueError(f"{shard_dir.name} protocol {name} must contain one domain only")
            if protocol.get("total_tests") != len(tests):
                raise ValueError(f"{shard_dir.name} protocol {name} total_tests differs from its test list")
            manifest_domain = manifest_entry.get("domain")
            if manifest_domain not in domains or test_domains != {manifest_domain}:
                raise ValueError(
                    f"{shard_dir.name} protocol {name} domain differs from its manifest"
                )
            if manifest_entry.get("equations") != len(tests):
                raise ValueError(
                    f"{shard_dir.name} protocol {name} equation count differs from its manifest"
                )
            manifested_domains.append(manifest_domain)
            protocols.append(protocol_path)
        if set(manifested_domains) != set(domains) or len(manifested_domains) != len(set(manifested_domains)):
            raise ValueError(f"{shard_dir.name} protocol manifest does not cover each assigned domain exactly once")
        protocol_sources.extend((path, shard) for path in protocols)
        shard_summaries.append({"shard": shard, "domains": domains, "benchmark_rows": len(rows)})

        checkpoint = shard_dir / f"_checkpoint_shard{shard}.json"
        if checkpoint.is_file():
            shard_summaries[-1]["checkpoint_file"] = checkpoint.name

        log = shard_dir / "exp2_extrap_run.log"
        if log.is_file():
            shard_summaries[-1]["log_file"] = log.name

        # Both sidecars are generated by the worker validator. Verify their
        # presence and hashes before any aggregate output is modified.
        for field, filename in (
            ("discovery_report_artifact", "discovery_reports_extrap.json"),
            ("gate_diagnostics_artifact", "exp2_gate_diagnostics.json"),
        ):
            artifact = summary.get(field)
            sidecar = shard_dir / filename
            if not isinstance(artifact, dict) or not sidecar.is_file():
                raise ValueError(f"{shard_dir.name} is missing {filename} or its summary manifest")
            if (
                artifact.get("file") != filename
                or artifact.get("status") != "present"
                or artifact.get("sha256") != hashlib.sha256(sidecar.read_bytes()).hexdigest()
                or isinstance(artifact.get("bytes"), bool)
                or artifact.get("bytes") != sidecar.stat().st_size
            ):
                raise ValueError(f"{shard_dir.name} {filename} integrity differs from its summary")
            sidecar_data = _load(sidecar)
            if not isinstance(sidecar_data, dict):
                raise ValueError(f"{shard_dir.name} {filename} must contain a JSON object")
            if field == "discovery_report_artifact":
                if (
                    sidecar_data.get("schema_version") != "exp2_discovery_report_artifact_v1"
                    or sidecar_data.get("report_count") != artifact.get("report_count")
                    or not isinstance(sidecar_data.get("records"), list)
                    or len(sidecar_data["records"]) != artifact.get("report_count")
                ):
                    raise ValueError(f"{shard_dir.name} discovery report sidecar is incomplete")
            elif (
                sidecar_data.get("schema_version") != "exp2_gate_diagnostics_v1"
                or sidecar_data.get("report_count") != artifact.get("report_count")
            ):
                raise ValueError(f"{shard_dir.name} gate diagnostics sidecar is incomplete")

    if seen_domains != set(EXPECTED_DOMAINS):
        raise ValueError(
            f"worker domain union mismatch: missing={sorted(set(EXPECTED_DOMAINS)-seen_domains)}, "
            f"unexpected={sorted(seen_domains-set(EXPECTED_DOMAINS))}"
        )

    # All shard inputs have now passed preflight. Only now touch aggregate outputs.
    for shard_dir in shard_dirs:
        suffix = shard_dir.name.rsplit("shard", 1)[-1]
        shard_file = shard_dir / f"benchmark_results_extrap_shard{suffix}.json"
        if shard_file.is_file():
            shutil.copyfile(shard_file, output_dir / shard_file.name)
        checkpoint = shard_dir / f"_checkpoint_shard{suffix}.json"
        if checkpoint.is_file():
            shutil.copyfile(checkpoint, output_dir / checkpoint.name)
        log = shard_dir / "exp2_extrap_run.log"
        if log.is_file():
            log_dir = output_dir / "_worker_shards" / f"shard{suffix}"
            log_dir.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(log, log_dir / log.name)

    # Remove only generated aggregate outputs; preserve unrelated baseline files.
    for pattern in ("protocol_core_extrap_*.json", "benchmark_results_extrap*.json",
                    "exp2_extrap_summary.json", "discovery_reports_extrap.json",
                    "exp2_gate_diagnostics.json"):
        for path in output_dir.glob(pattern):
            if path.is_file():
                path.unlink()
    for shard_dir in shard_dirs:
        suffix = shard_dir.name.rsplit("shard", 1)[-1]
        shard_file = shard_dir / f"benchmark_results_extrap_shard{suffix}.json"
        if shard_file.is_file():
            shutil.copyfile(shard_file, output_dir / shard_file.name)

    benchmark_rows.sort(key=lambda row: (row.get("domain", ""), row.get("test", ""), row.get("method", "")))
    (output_dir / "benchmark_results_extrap.json").write_text(
        json.dumps(benchmark_rows, indent=2, allow_nan=False) + "\n", encoding="utf-8"
    )

    copied_domains: set[str] = set()
    for source, shard in protocol_sources:
        protocol = _load(source)
        tests = protocol.get("tests", [])
        domains = {str(test.get("domain") or "") for test in tests if isinstance(test, dict)}
        if len(domains) != 1:
            raise ValueError(f"{source.name} must describe exactly one domain")
        domain = next(iter(domains))
        if domain in copied_domains:
            raise ValueError(f"duplicate protocol file for domain {domain}")
        copied_domains.add(domain)
        destination = output_dir / source.name
        if destination.exists():
            raise ValueError(f"protocol filename collision: {source.name}")
        shutil.copyfile(source, destination)

    if copied_domains != set(EXPECTED_DOMAINS):
        raise ValueError(f"protocol coverage mismatch: {sorted(copied_domains)}")

    # The worker validator is the single source of truth for flat/protocol parity,
    # discovery-report contracts, and gate diagnostics. Re-run it over the union.
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from validate_exp2_extrap_worker import validate_worker_outputs

    summary = validate_worker_outputs(output_dir, marker, EXPECTED_DOMAINS)
    summary["aggregation"] = {
        "worker_count": 3,
        "shards": shard_summaries,
        "domain_count": len(EXPECTED_DOMAINS),
        "domain_coverage_complete": True,
    }
    (output_dir / "exp2_extrap_summary.json").write_text(
        json.dumps(summary, indent=2, allow_nan=False) + "\n", encoding="utf-8"
    )
    return summary


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--artifacts-dir", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--run-start-marker", type=Path, required=True)
    args = parser.parse_args()
    summary = aggregate(args.artifacts_dir, args.output_dir, args.run_start_marker)
    print(
        f"[exp2-extrap-aggregate] complete: workers={summary['aggregation']['worker_count']} "
        f"domains={summary['aggregation']['domain_count']} "
        f"rows={summary['benchmark_row_count']}"
    )
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        raise SystemExit(f"::error::Exp2 extrapolation aggregation failed: {exc}")
