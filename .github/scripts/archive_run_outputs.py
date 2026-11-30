#!/usr/bin/env python3
"""Copy this job's changed experiment outputs into an immutable run-scoped folder.

The original result paths remain untouched for compatibility. Only changed or
new files under the configured results root are copied; prior run archives are
excluded to prevent recursive copies.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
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
        print(f"No results root at {results_root}; nothing to archive.")
        return 0

    try:
        results_rel = results_root.relative_to(repo_root)
    except ValueError:
        raise SystemExit(f"Results root must be inside the checkout: {results_root}")

    # Include both staged and unstaged tracked changes plus new, non-ignored files.
    changed = git_paths("diff", "--name-only", "-z", "HEAD")
    changed |= git_paths("ls-files", "--others", "--exclude-standard", "-z")
    job_key = re.sub(r"[^A-Za-z0-9_.-]+", "-", args.job).strip("-") or "experiment"
    commit_short = args.commit[:12]
    archive_rel = (
        results_rel / "_run_archives" / job_key
        / f"run_{args.run_id}_attempt{args.run_attempt}_{commit_short}"
    )
    archive_dir = repo_root / archive_rel
    archived = []

    for item in sorted(changed):
        source_rel = Path(item)
        if source_rel.is_absolute() or ".." in source_rel.parts:
            continue
        try:
            source = (repo_root / source_rel).resolve()
            source.relative_to(results_root)
        except (ValueError, OSError):
            continue
        if not source.is_file() or source.is_symlink():
            continue
        rel_to_results = source.relative_to(results_root)
        if rel_to_results.parts[:1] == ("_run_archives",):
            continue
        destination = archive_dir / rel_to_results
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, destination)
        archived.append({
            "source": rel_to_results.as_posix(),
            "archive": destination.relative_to(repo_root).as_posix(),
            "bytes": destination.stat().st_size,
            "sha256": sha256(destination),
        })

    if not archived:
        print("No new or modified result files detected; run archive is empty, skipping.")
        return 0

    manifest = {
        "workflow_run_id": args.run_id,
        "run_attempt": args.run_attempt,
        "source_commit": args.commit,
        "job": args.job,
        "results_root": results_rel.as_posix(),
        "archived_file_count": len(archived),
        "files": archived,
    }
    archive_dir.mkdir(parents=True, exist_ok=True)
    (archive_dir / "archive_manifest.json").write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    readme = [
        f"# Run archive: {args.job}",
        "",
        f"- Workflow run: {args.run_id} (attempt {args.run_attempt})",
        f"- Source commit: {args.commit}",
        f"- Archived files: {len(archived)}",
        "",
        "Files are copied from changed/new result paths after the experiment step. "
        "Original result paths are preserved for backwards compatibility.",
        "",
        "| Original result path | Archived path | Bytes | SHA-256 |",
        "|---|---|---:|---|",
    ]
    for entry in archived:
        readme.append(
            f"| `{entry['source']}` | `{entry['archive']}` | "
            f"{entry['bytes']} | `{entry['sha256']}` |"
        )
    (archive_dir / "README.md").write_text("\n".join(readme) + "\n", encoding="utf-8")

    subprocess.check_call(["git", "add", "-f", "--", str(archive_rel)])
    print(f"Archived {len(archived)} changed result file(s) under {archive_rel}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
