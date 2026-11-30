#!/usr/bin/env python3
"""Opt-in copy of changed experiment outputs into sibling _isolated folders.

Original result files remain in their canonical locations. For each changed
file, the isolated copy is written to:
  <original parent>/_isolated/run_<id>_attempt<attempt>_<commit>/<filename>
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import subprocess
from collections import defaultdict
from pathlib import Path


def git_paths(*args: str) -> set[str]:
    raw = subprocess.check_output(["git", *args], stderr=subprocess.DEVNULL)
    return {item.decode("utf-8", "surrogateescape") for item in raw.split(b"\0") if item}


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--results-root", default="hypatiax/data/results")
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--run-attempt", default="1")
    parser.add_argument("--commit", required=True)
    parser.add_argument("--job", required=True)
    args = parser.parse_args()

    repo_root = Path.cwd().resolve()
    results_root = (repo_root / args.results_root).resolve()
    if not results_root.is_dir():
        print(f"No results root at {results_root}; nothing to isolate.")
        return 0
    try:
        results_root.relative_to(repo_root)
    except ValueError:
        raise SystemExit(f"Results root must be inside the checkout: {results_root}")

    changed = git_paths("diff", "--name-only", "-z", "HEAD")
    changed |= git_paths("ls-files", "--others", "-z")  # include ignored result files; results are explicitly force-added
    # Each matrix shard/job must have its own archive directory. A run-level
    # directory is shared across concurrent workers; later shards would then
    # rewrite its README/manifest and trip the commit isolation guard.
    job_key = re.sub(r"[^A-Za-z0-9_.-]+", "-", args.job).strip("-") or "experiment"
    run_key = f"run_{args.run_id}_attempt{args.run_attempt}_{args.commit[:12]}_{job_key}"
    grouped: dict[Path, list[dict]] = defaultdict(list)

    for item in sorted(changed):
        rel = Path(item)
        if rel.is_absolute() or ".." in rel.parts:
            continue
        try:
            source = (repo_root / rel).resolve()
            source.relative_to(results_root)
        except (ValueError, OSError):
            continue
        if not source.is_file() or source.is_symlink():
            continue
        relative = source.relative_to(results_root)
        if "_isolated" in relative.parts:
            continue

        isolated_dir = source.parent / "_isolated" / run_key
        destination = isolated_dir / source.name
        isolated_dir.mkdir(parents=True, exist_ok=True)
        expected = sha256(source)
        if destination.exists():
            if sha256(destination) != expected:
                raise SystemExit(f"Refusing to overwrite conflicting isolated file: {destination}")
        else:
            shutil.copy2(source, destination)
        grouped[isolated_dir].append({
            "original_path": source.relative_to(repo_root).as_posix(),
            "isolated_path": destination.relative_to(repo_root).as_posix(),
            "bytes": destination.stat().st_size,
            "sha256": expected,
        })

    if not grouped:
        print("No new or modified result files detected; no _isolated directory created.")
        return 0

    for isolated_dir, entries in grouped.items():
        manifest = {
            "workflow_run_id": args.run_id,
            "run_attempt": args.run_attempt,
            "source_commit": args.commit,
            "job": job_key,
            "archived_file_count": len(entries),
            "files": entries,
        }
        (isolated_dir / "archive_manifest.json").write_text(
            json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8"
        )
        readme = [
            "# Isolated experiment outputs",
            "",
            f"- Workflow run: {args.run_id} (attempt {args.run_attempt})",
            f"- Source commit: {args.commit}",
            f"- Job: {job_key}",
            "",
            "Original files remain in their canonical results directory. These are opt-in, run-specific copies.",
            "",
            "| Original file | Isolated copy | Bytes | SHA-256 |",
            "|---|---|---:|---|",
        ]
        for entry in entries:
            readme.append(
                f"| `{entry['original_path']}` | `{entry['isolated_path']}` | "
                f"{entry['bytes']} | `{entry['sha256']}` |"
            )
        (isolated_dir / "README.md").write_text("\n".join(readme) + "\n", encoding="utf-8")
        relative_dir = isolated_dir.relative_to(repo_root)
        subprocess.check_call(["git", "add", "-f", "--", str(relative_dir)])
        print(f"Created {len(entries)} isolated copy/copies in {relative_dir}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
