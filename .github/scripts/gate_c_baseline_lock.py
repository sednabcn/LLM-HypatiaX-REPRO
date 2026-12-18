import glob, json, os, pathlib, sys, re

OUT_BASE = pathlib.Path(os.environ.get("OUT_BASE", "hypatiax/data/results"))

LEGACY_DIR    = OUT_BASE / "comparison_results/feynman-tests/exp2"
CORRECTED_DIR = OUT_BASE / "comparison_results/feynman-tests/exp2_pca_4060"
BASELINE_FILE = OUT_BASE / "fixc3_baseline.json"

failures = []

assert LEGACY_DIR != CORRECTED_DIR, (
    "Gate C internal error: legacy and corrected dirs are identical"
)
print(f"  [OK]  Legacy path   : {LEGACY_DIR.relative_to(OUT_BASE)}")
print(f"  [OK]  Corrected path: {CORRECTED_DIR.relative_to(OUT_BASE)}")

FEYNMAN_DOMAINS = {
    "feynman_biology", "feynman_chemistry", "feynman_electrochemistry",
    "feynman_electromagnetism", "feynman_electrostatics", "feynman_magnetism",
    "feynman_mechanics", "feynman_optics", "feynman_probability",
    "feynman_quantum", "feynman_thermodynamics",
}

def _is_feynman_protocol(fp: pathlib.Path) -> bool:
    try:
        data = json.loads(fp.read_text())
        if not isinstance(data, dict):
            return False
        domains = {t.get("domain") for t in data.get("tests", []) if isinstance(t, dict)}
        return bool(domains) and domains <= FEYNMAN_DOMAINS
    except Exception:
        return False

legacy_jsons = [
    f for f in (sorted(LEGACY_DIR.glob("*.json")) if LEGACY_DIR.exists() else [])
    if "checkpoint" not in f.name
    and "disclosure" not in f.name
    and not f.name.startswith("_")   # exclude meta files (_analysis, _merged, _stats …)
    and _is_feynman_protocol(f)       # new: content-based protocol filter
]

if legacy_jsons:
    n_total = n_pass = 0
    THRESHOLD = 0.999999
    PREFERRED = {"hypatiax","hybridv50","hybrid50","hybridsymbolic",
                 "hybriddefi","hypatia","hybrid","ours","proposed"}

    def _r2_from_row(row):
        for key in ("r2","r2_test","r2_train","best_r2","R2"):
            v = row.get(key)
            if v is not None:
                try:
                    f = float(v)
                    if f <= 1.01:
                        return f
                except (TypeError, ValueError):
                    pass
        return None

    def _iter_rows(data):
        if isinstance(data, dict):
            for key in ("results","equation_results","data","rows"):
                v = data.get(key)
                if v is not None:
                    yield from _iter_rows(v)
                    return   # FIX: return only when a container key was found
            if isinstance(data.get("tests"), list):
                for test in data["tests"]:
                    if isinstance(test, dict) and isinstance(test.get("results"), dict):
                        yield from test["results"].values()
                return
            yield data
        elif isinstance(data, list):
            for item in data:
                if isinstance(item, dict):
                    yield item

    for fp in legacy_jsons:
        if "checkpoint" in fp.name or "disclosure" in fp.name:
            continue
        try:
            data = json.loads(fp.read_text())
        except Exception:
            continue
        for row in _iter_rows(data):
            raw = row.get("method") or row.get("model") or ""
            method = str(raw).lower().replace("-","").replace("_","").replace(" ","")
            if method and not any(p in method for p in PREFERRED):
                continue
            r2 = _r2_from_row(row)
            if r2 is None:
                continue
            n_total += 1
            if r2 >= THRESHOLD:
                n_pass += 1

    baseline = {
        "fixc3_gate":  "C",
        "description": "Pre-fix baseline — Feynman result (random 80/20 split)",
        "split_protocol": "random_80_20",
        "n_pass":  n_pass,
        "n_total": n_total,
        "solve_rate": (n_pass / n_total) if n_total > 0 else None,
        "paper_claim": "9/30 = 0.300",
        "source_files": [fp.name for fp in legacy_jsons],
    }
    assert len(baseline["source_files"]) == len(legacy_jsons), (
        "Gate C internal error: source_files manifest does not match "
        "legacy_jsons — baseline-lock logic has re-drifted from "
        "run_all.sh; see FIX-MANIFEST-TRUNCATION"
    )

    if BASELINE_FILE.exists():
        existing = json.loads(BASELINE_FILE.read_text())
        existing_rate = existing.get("solve_rate")
        if existing_rate is None:
            if n_total > 0:
                BASELINE_FILE.write_text(json.dumps(baseline, indent=2))
                print(
                    "  [OK]  Baseline was invalid (solve_rate=null, written "
                    "before exp2_feynman results existed) — recomputed and "
                    f"rewritten → {n_pass}/{n_total} (rate={baseline['solve_rate']:.3f})"
                )
                print(
                    f"  [OK]  source_files ({len(baseline['source_files'])}): "
                    f"{baseline['source_files']}"
                )
            else:
                failures.append(
                    "fixc3_baseline.json exists but solve_rate is null, and no "
                    "legacy JSONs were found in this checkout either — "
                    "confirm comparison_results/feynman-tests/exp2/ contains "
                    "result JSONs before this gate can lock a valid baseline."
                )
        elif n_total > 0:
            new_rate = n_pass / n_total
            if abs(new_rate - existing_rate) > 0.05:
                failures.append(
                    f"Baseline solve_rate changed from {existing_rate:.3f} "
                    f"to {new_rate:.3f} — possible overwrite of 9/30 baseline. "
                    "Delete fixc3_baseline.json manually to reset."
                )
            else:
                print(
                    f"  [OK]  Baseline already locked: "
                    f"{existing.get('n_pass')}/{existing.get('n_total')} "
                    f"(rate={existing_rate:.3f})"
                )
                _existing_sf = existing.get("source_files", [])
                print(f"  [OK]  source_files ({len(_existing_sf)}): {_existing_sf}")
        else:
            print(f"  [WARN] Baseline file exists (rate={existing_rate:.3f}) "
                  "but no legacy JSONs found in this checkout — "
                  "rate could not be re-verified; accepting existing baseline")
    else:
        BASELINE_FILE.parent.mkdir(parents=True, exist_ok=True)
        BASELINE_FILE.write_text(json.dumps(baseline, indent=2))
        print(
            f"  [OK]  Baseline locked → {BASELINE_FILE.name}  "
            f"({n_pass}/{n_total} equations passed)"
        )
        print(
            f"  [OK]  source_files ({len(baseline['source_files'])}): "
            f"{baseline['source_files']}"
        )
else:
    print(
        f"  [INFO] No legacy Feynman results in {LEGACY_DIR} — "
        "baseline lock skipped (run exp2_feynman first)"
    )

corrected_jsons = (
    sorted(CORRECTED_DIR.glob("*.json")) if CORRECTED_DIR.exists() else []
)
corrected_jsons = [
    f for f in corrected_jsons
    if "checkpoint" not in f.name
    and "disclosure" not in f.name
    and not f.name.startswith("_")   # exclude meta files (_analysis, _merged, _stats …)
]

if corrected_jsons:
    legacy_names    = {f.name for f in legacy_jsons}
    corrected_names = {f.name for f in corrected_jsons}
    overlap = legacy_names & corrected_names
    overlap = {
        name for name in overlap
        if not name.startswith("_")
        and "checkpoint" not in name
        and "disclosure" not in name
    }
    if overlap:
        failures.append(
            f"Filename collision between legacy and corrected dirs: {overlap} — "
            "corrected results may have silently overwritten the 9/30 baseline"
        )
    else:
        print(
            f"  [OK]  Corrected dir has {len(corrected_jsons)} result file(s), "
            "no filename collision with legacy dir"
        )

    if not BASELINE_FILE.exists():
        failures.append(
            "fixc3_baseline.json not found but corrected results exist — "
            "the pre-fix 9/30 baseline was not locked before rerunning"
        )
    else:
        print(f"  [OK]  fixc3_baseline.json present alongside corrected results")
else:
    print(
        f"  [INFO] No corrected results in {CORRECTED_DIR} yet — "
        "overwrite-prevention check skipped"
    )

if failures:
    print(f"\n  Gate C FAILED — {len(failures)} issue(s):")
    for f in failures:
        print(f"    ✗  {f}")
    sys.exit(1)
else:
    print("\n  ✅  Gate C PASSED — baseline_lock_test")
