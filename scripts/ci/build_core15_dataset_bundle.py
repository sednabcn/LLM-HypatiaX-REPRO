#!/usr/bin/env python3
"""Build an immutable Core-15 dataset artifact for every split × seed × equation."""
from __future__ import annotations
import argparse, hashlib, importlib, json, os, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
import numpy as np

PROTOCOLS = {"random_8020": ("random", 0.2), "random_4060": ("random", 0.6),
             "pca_8020": ("pca", 0.2), "pca_4060": ("pca", 0.6)}
SEEDS = (42, 99, 123, 777, 2024)

def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    os.environ["CORE15_DATASET_BUNDLE_BUILD_ONLY"] = "1"
    exp = importlib.import_module("hypatiax.experiments.benchmarks.exp1_ablation")
    root = args.output
    root.mkdir(parents=True, exist_ok=True)
    files = {}
    for protocol, (method, test_size) in PROTOCOLS.items():
        exp.EXP1_SPLIT_METHOD, exp.EXP1_TEST_SIZE, exp.EXP1_SPLIT_LABEL = method, test_size, protocol
        for seed in SEEDS:
            target = root / protocol / f"seed{seed}"
            target.mkdir(parents=True, exist_ok=True)
            for eq_id, equation in enumerate(exp.CORE_15):
                bundle, fingerprint = exp.build_core15_dataset_override(equation, seed)
                metadata = fingerprint["split_metadata"]
                train_pct = int(round((1.0-test_size)*100))
                test_pct = int(round(test_size*100))
                expected_split_protocol = f"{method}_{train_pct}_{test_pct}" + ("_pc1" if method == "pca" else "")
                if metadata.get("split_protocol") != expected_split_protocol:
                    raise RuntimeError(f"{protocol}/seed{seed}/eq{eq_id}: generated {metadata.get('split_protocol')!r}, expected {expected_split_protocol!r}")
                arrays = {f"train_{i}": value for i, value in enumerate(bundle["train"])}
                for regime, (x, y) in bundle["extrapolation"].items():
                    arrays[f"extrap_{regime}_X"], arrays[f"extrap_{regime}_y"] = x, y
                arrays["split_metadata_json"] = np.asarray(json.dumps(metadata, sort_keys=True, separators=(",", ":")))
                arrays["dataset_fingerprint_json"] = np.asarray(json.dumps(fingerprint, sort_keys=True, separators=(",", ":")))
                relative = f"{protocol}/seed{seed}/eq{eq_id}.npz"
                path = root / relative
                np.savez_compressed(path, **arrays)
                files[relative] = hashlib.sha256(path.read_bytes()).hexdigest()
    manifest = {"schema_version": 1, "status": "complete", "generator":
        "hypatiax.experiments.benchmarks.exp1_ablation.build_core15_dataset_override",
        "protocols": list(PROTOCOLS), "seeds": list(SEEDS), "equations": 15,
        "artifacts_expected": 300, "artifacts_written": len(files), "files": files}
    if len(files) != 300:
        raise RuntimeError(f"Expected 300 dataset bundles, wrote {len(files)}")
    (root / "bundle_manifest.json").write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(f"Built {len(files)} canonical Core-15 datasets; manifest={root / 'bundle_manifest.json'}")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
