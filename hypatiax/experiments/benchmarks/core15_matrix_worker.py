"""Fail-closed completion marker writer for one Core-15 arm worker."""
from __future__ import annotations

import json
import re
from pathlib import Path

ARMS = ("pysr_only", "hypatia_nollm", "hypatia")
PROTOCOLS = ("random_8020", "random_4060", "pca_8020", "pca_4060")
EQUATION_IDS = tuple(str(i) for i in range(15))


def write_worker_completion_marker(
    checkpoint_path: Path,
    marker_path: Path,
    arm: str,
    split_protocol: str,
    seed: int,
) -> dict:
    """Validate the actual checkpoint and atomically write its completion marker.

    Terminal scientific failures are allowed: the marker certifies that every
    equation/arm evaluation reached a terminal state, not that every fit passed.
    """
    checkpoint_path = Path(checkpoint_path)
    marker_path = Path(marker_path)
    if arm not in ARMS:
        raise ValueError(f"unsupported Core-15 arm: {arm!r}")
    if split_protocol not in PROTOCOLS:
        raise ValueError(f"unsupported Core-15 split protocol: {split_protocol!r}")
    try:
        checkpoint = json.loads(checkpoint_path.read_text(encoding="utf-8"))
    except Exception as exc:
        raise ValueError(f"cannot read worker checkpoint {checkpoint_path}: {exc}") from exc
    if not isinstance(checkpoint, dict):
        raise ValueError(f"{checkpoint_path}: expected JSON object")
    manifest = checkpoint.get("__reproducibility_manifest__")
    if not isinstance(manifest, dict):
        raise ValueError(f"{checkpoint_path}: missing reproducibility manifest")
    fingerprint = manifest.get("fingerprint_sha256")
    if not isinstance(fingerprint, str) or not re.fullmatch(r"[0-9a-f]{64}", fingerprint):
        raise ValueError(f"{checkpoint_path}: invalid reproducibility fingerprint")
    config = manifest.get("experiment_config")
    conditions = config.get("conditions") if isinstance(config, dict) else None
    if (not isinstance(conditions, list) or len(conditions) != len(ARMS)
            or set(conditions) != set(ARMS) or config.get("worker_condition") is not None):
        raise ValueError(
            f"{checkpoint_path}: manifest must identify the shared three-arm protocol, "
            "not a worker-specific arm"
        )

    for eq_id in EQUATION_IDS:
        row = checkpoint.get(eq_id)
        if not isinstance(row, dict):
            raise ValueError(f"{checkpoint_path}: missing equation ID {eq_id}")
        if row.get("_protocol_signature") != fingerprint:
            raise ValueError(f"{checkpoint_path}: equation {eq_id} protocol signature mismatch")
        if not isinstance(row.get("dataset_fingerprint"), dict):
            raise ValueError(f"{checkpoint_path}: equation {eq_id} lacks dataset fingerprint")
        unexpected_arms = [
            other for other in ARMS
            if other != arm and isinstance(row.get(other), dict)
        ]
        if unexpected_arms:
            raise ValueError(
                f"{checkpoint_path}: equation {eq_id} contains unassigned arms {unexpected_arms}"
            )
        result = row.get(arm)
        if not isinstance(result, dict) or result.get("completed") is not True:
            raise ValueError(f"{checkpoint_path}: equation {eq_id} has no terminal {arm} evaluation")

    marker = {
        "schema_version": 1,
        "status": "complete",
        "arm": arm,
        "split_protocol": split_protocol,
        "seed": int(seed),
        "equations_expected": len(EQUATION_IDS),
        "equations_terminal": len(EQUATION_IDS),
        "reproducibility_fingerprint": fingerprint,
    }
    marker_path.parent.mkdir(parents=True, exist_ok=True)
    temporary_path = marker_path.with_suffix(marker_path.suffix + ".tmp")
    temporary_path.write_text(json.dumps(marker, indent=2) + "\n", encoding="utf-8")
    temporary_path.replace(marker_path)
    return marker
