#!/usr/bin/env python3
"""Strict five-seed aggregation and equation-family clustered inference."""
from __future__ import annotations
import argparse, csv, hashlib, importlib.util, json, math, os
from pathlib import Path
import numpy as np

SEEDS = (42, 99, 123, 777, 2024)
ARMS = ("pysr_only", "hypatia", "hypatia_nollm")

def finite(x):
    try: return math.isfinite(float(x))
    except (TypeError, ValueError, OverflowError): return False

def load_seed(root, split, seed):
    path = root / f"seed{seed}" / f"exp1_hypatiax_stats_{split}_seed{seed}.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    if data.get("seed") != seed or data.get("split_protocol") != f"pca_{split}_pc1":
        raise ValueError(f"{path}: seed/split metadata mismatch")
    if tuple(data.get("arms", ())) != ARMS:
        raise ValueError(f"{path}: arm registry mismatch")
    return data

def validate(payloads, expected_equations):
    errors, rows = [], []
    expected = {(eq, arm) for eq in expected_equations for arm in ARMS}
    environment_signatures = {json.dumps(p.get("environment", {}), sort_keys=True) for p in payloads}
    if len(environment_signatures) != 1:
        errors.append("environment provenance differs across seed workers")
    source_signatures = {
        json.dumps(p.get("source_provenance"), sort_keys=True) for p in payloads
    }
    if len(source_signatures) != 1 or any(
        not isinstance(p.get("source_provenance"), dict)
        or p["source_provenance"].get("provenance_status") != "verified_source_hashes"
        or not p["source_provenance"].get("source_identity_sha256")
        for p in payloads
    ):
        errors.append("source-code provenance is missing, unknown, or differs across seed workers")
    for payload in payloads:
        seed = int(payload["seed"])
        expected_source = payload.get("source_provenance")
        items = payload.get("records", [])
        keys = [(r.get("equation_id"), r.get("arm")) for r in items]
        if len(keys) != len(set(keys)):
            errors.append(f"seed {seed}: duplicate equation/arm records")
        if set(keys) != expected:
            errors.append(f"seed {seed}: missing={sorted(expected-set(keys))[:6]}, extra={sorted(set(keys)-expected)[:6]}")
        by_eq = {}
        for r in items:
            rows.append(r)
            eq, arm = r.get("equation_id"), r.get("arm")
            by_eq.setdefault(eq, {})[arm] = r
            if arm not in ARMS: errors.append(f"seed {seed}/{eq}: unknown arm {arm}")
            if r.get("source_provenance") != expected_source:
                errors.append(f"seed {seed}/{eq}/{arm}: source provenance missing or differs from seed worker")
            if r.get("equation_specific_candidate_shortcut") is not False:
                errors.append(f"seed {seed}/{eq}/{arm}: exact-formula shortcut enabled")
            if r.get("llm_enabled") is not (arm == "hypatia"):
                errors.append(f"seed {seed}/{eq}/{arm}: llm_enabled mismatch")
            if arm in ("pysr_only", "hypatia_nollm") and r.get("llm_called") is not False:
                errors.append(f"seed {seed}/{eq}/{arm}: unexpected LLM call")
            if arm == "hypatia" and r.get("status") == "completed" and r.get("llm_called") is not True:
                errors.append(f"seed {seed}/{eq}: completed Hypatia without LLM-call evidence")
        for eq, group in by_eq.items():
            if set(group) != set(ARMS): continue
            configs = {json.dumps(group[a].get("model_config", {}), sort_keys=True) for a in ARMS}
            if len(configs) != 1:
                errors.append(f"seed {seed}/{eq}: model configuration differs across arms")
            for field in ("dataset_hash","feature_hash","target_hash","train_index_hash",
                          "validation_fit_index_hash","validation_index_hash","test_index_hash"):
                values = {group[a].get(field) for a in ARMS}
                if len(values) != 1 or None in values:
                    errors.append(f"seed {seed}/{eq}: arm mismatch in {field}")
    return errors, rows

def contrast(rows, left, right):
    index = {(r["equation_id"], int(r["seed"]), r["arm"]): r for r in rows}
    result = {}
    for eq in sorted({r["equation_id"] for r in rows}):
        ds = []
        for seed in SEEDS:
            a, b = index.get((eq,seed,left)), index.get((eq,seed,right))
            if a and b and a.get("status") == b.get("status") == "completed" and finite(a.get("test_r2")) and finite(b.get("test_r2")):
                ds.append(float(a["test_r2"])-float(b["test_r2"]))
        if ds: result[eq] = np.asarray(ds)
    return result

def infer(groups, seed, n_boot, n_perm):
    if not groups:
        return {
            "status": "not_estimable",
            "reason": "no equation-seed pairs have completed finite outcomes in both arms",
            "n_equation_families": 0,
            "n_pairs": 0,
            "mean": None,
            "median": None,
            "ci95": [None, None],
            "sign_flip_p": None,
        }
    vals = list(groups.values())
    family = np.asarray([np.mean(x) for x in vals])
    pairs = np.concatenate(vals)
    observed = float(np.mean(family))
    rng = np.random.default_rng(seed)
    boot = np.asarray([np.mean(family[rng.integers(0,len(family),len(family))]) for _ in range(n_boot)])
    null = np.mean(rng.choice([-1.0,1.0],size=(n_perm,len(family))) * family,axis=1)
    p = (1+np.count_nonzero(np.abs(null)>=abs(observed)))/(n_perm+1)
    return {"status": "estimated", "reason": None,
            "n_equation_families":len(family),"n_pairs":len(pairs),"mean":observed,
            "median":float(np.median(pairs)),"ci95":[float(np.quantile(boot,.025)),float(np.quantile(boot,.975))],
            "sign_flip_p":float(p)}

def holm(pvals):
    ordered=sorted((k,float(v)) for k,v in pvals.items() if v is not None)
    out={}; running=0.0; m=len(ordered)
    for i,(k,p) in enumerate(ordered):
        running=max(running,min(1.0,(m-i)*p)); out[k]=running
    return out

def _catalogue_path():
    override = os.environ.get("HYPATIAX_DEFI_CATALOGUE")
    if override:
        return Path(override).resolve()
    workspace = Path(os.environ.get("GITHUB_WORKSPACE", Path.cwd())).resolve()
    return workspace / "hypatiax/experiments/benchmarks/hypatiax_defi_benchmark_v3c.py"


def aggregate(root, split, n_boot=10000, n_perm=20000, experiment_id=None):
    p = _catalogue_path()
    if not p.is_file():
        raise FileNotFoundError(
            f"DeFi benchmark catalogue not found at {p}; set HYPATIAX_DEFI_CATALOGUE "
            "to the preserved source file or GITHUB_WORKSPACE to the repository root"
        )
    catalogue_sha256 = hashlib.sha256(p.read_bytes()).hexdigest()
    spec=importlib.util.spec_from_file_location("defi_catalogue",p)
    mod=importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
    equations=[str(x["name"]) for x in mod._get_test_cases()]
    payloads=[load_seed(root,split,s) for s in SEEDS]
    errors,rows=validate(payloads,equations)
    experiment_id = experiment_id or f"exp1_hypatiax_stats_{split}_seeds"
    manifest_name = f"exp1_hypatiax_stats_{split}_manifest.json" if experiment_id == f"exp1_hypatiax_stats_{split}_seeds" else f"{experiment_id}_manifest.json"
    manifest={"schema_version":1,"experiment_id":experiment_id,
      "split_protocol":f"pca_{split}_pc1",
      "catalogue_source":"hypatiax/experiments/benchmarks/hypatiax_defi_benchmark_v3c.py",
      "catalogue_sha256":catalogue_sha256,"expected_seeds":list(SEEDS),
      "expected_equations":len(equations),"expected_arm_records":len(equations)*len(SEEDS)*3,
      "observed_arm_records":len(rows),"validation_errors":errors,"validated":not errors}
    root.mkdir(parents=True,exist_ok=True)
    (root/manifest_name).write_text(json.dumps(manifest,indent=2)+"\n")
    if errors: raise ValueError("aggregate validation failed: "+"; ".join(errors[:30]))
    contrasts={
      "hypatia_minus_hypatia_nollm":infer(contrast(rows,"hypatia","hypatia_nollm"),20261201,n_boot,n_perm),
      "hypatia_minus_pysr_only":infer(contrast(rows,"hypatia","pysr_only"),20261202,n_boot,n_perm),
      "hypatia_nollm_minus_pysr_only":infer(contrast(rows,"hypatia_nollm","pysr_only"),20261203,n_boot,n_perm)}
    adjusted=holm({k:v["sign_flip_p"] for k,v in contrasts.items() if k!="hypatia_minus_hypatia_nollm"})
    for k,v in adjusted.items(): contrasts[k]["holm_adjusted_p"]=v
    coverage={}
    for arm in ARMS:
        subset=[r for r in rows if r.get("arm")==arm]
        complete=[float(r["test_r2"]) for r in subset if r.get("status")=="completed" and finite(r.get("test_r2"))]
        coverage[arm]={"attempts":len(subset),"completed":len(complete),"failed":len(subset)-len(complete),
          "negative_r2":sum(x<0 for x in complete),"mean_test_r2_complete":float(np.mean(complete)) if complete else None}
    summary={**manifest,"coverage":coverage,"contrasts":contrasts,
      "inference":{"bootstrap":"equation-family cluster bootstrap, retaining all seed pairs",
       "test":"two-sided equation-family sign-flip permutation","n_bootstrap":n_boot,"n_permutations":n_perm,
       "failed_attempts":"retained in coverage; never imputed as numeric R2"}}
    out=root/(f"exp1_hypatiax_stats_{split}_multiseed" if experiment_id == f"exp1_hypatiax_stats_{split}_seeds" else f"{experiment_id}_multiseed"); out.mkdir(parents=True,exist_ok=True)
    (out/"summary.json").write_text(json.dumps(summary,indent=2,allow_nan=False)+"\n")
    fields=sorted({k for r in rows for k in r})
    with (out/"case_seed_records.csv").open("w",newline="",encoding="utf-8") as f:
        w=csv.DictWriter(f,fieldnames=fields); w.writeheader()
        for r in rows:
            w.writerow({k:json.dumps(v,allow_nan=False) if isinstance(v,(dict,list)) else v for k,v in r.items()})
    lines=[f"# DeFi matched HypatiaX statistical ablation — {split}","","## Arm coverage","","| Arm | Attempts | Completed | Failed | Negative R² |","|---|---:|---:|---:|---:|"]
    for arm,v in coverage.items(): lines.append(f"| {arm} | {v['attempts']} | {v['completed']} | {v['failed']} | {v['negative_r2']} |")
    lines += ["","## Paired contrasts","","| Contrast | Families | Seed pairs | Mean ΔR² | 95% cluster CI | Sign-flip p |","|---|---:|---:|---:|---:|---:|"]
    for k,v in contrasts.items(): lines.append(f"| {k} | {v['n_equation_families']} | {v['n_pairs']} | {v['mean']} | {v['ci95']} | {v['sign_flip_p']} |")
    primary = contrasts["hypatia_minus_hypatia_nollm"]
    if primary["status"] == "not_estimable":
        lines += ["", "**Primary contrast not estimable:** no equation-seed pairs have finite completed outcomes in both Hypatia and Hypatia-no-LLM. This aggregate cannot support a predictive-effect claim for the LLM toggle."]
    lines += ["","Primary contrast: Hypatia minus Hypatia-no-LLM. Secondary contrasts use Holm-adjusted p-values in summary.json.",
      "Bootstrap resampling is clustered by equation family and retains all available seed pairs within each sampled family. Failed attempts remain in coverage and are not assigned synthetic R² values.",""]
    (out/"report.md").write_text("\n".join(lines),encoding="utf-8")
    return summary

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--split",choices=("4060","8020"),required=True)
    ap.add_argument("--results-root",type=Path,required=True)
    ap.add_argument("--experiment-id",default=None,help="Namespace recorded in aggregate provenance; defaults to the legacy exp1 ID.")
    ap.add_argument("--bootstrap",type=int,default=10000)
    ap.add_argument("--permutations",type=int,default=20000)
    a=ap.parse_args(); aggregate(a.results_root,a.split,a.bootstrap,a.permutations,a.experiment_id)

if __name__=="__main__": main()
