#!/usr/bin/env python3
"""Bounded, no-provider HDS nested-search seed-stability diagnostic."""
import argparse, json, time
from pathlib import Path
import numpy as np
from hypatiax.protocols.experiment_protocol_benchmark_v2 import FEYNMAN_BY_ID
from hypatiax.tools.symbolic.nested_seed_stability import evaluate_nested_structure_seed_stability
from hypatiax.tools.symbolic.symbolic_engine import DiscoveryConfig
from hypatiax.tools.symbolic.training_validation import (
    InsufficientValidTrainingFoldsError,
    make_training_folds,
)

class WallBudget:
    def __init__(self, seconds): self.deadline=time.monotonic()+seconds
    def expired(self): return time.monotonic()>=self.deadline

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output",type=Path,required=True)
    p.add_argument("--budget-seconds",type=int,default=900)
    p.add_argument("--fold-timeout-seconds",type=int,default=20)
    p.add_argument("--fold-iterations",type=int,default=20)
    p.add_argument("--allow-pow",choices=("auto","on","off"),default="auto",help="power-operator mode; auto preserves the adapter default")
    p.add_argument("--allow-exp",choices=("auto","on","off"),default="auto",help="exponential-operator mode; off suppresses exp while retaining log")
    a=p.parse_args()
    if a.budget_seconds<=0 or a.fold_timeout_seconds<=0 or a.fold_iterations<5: raise SystemExit("invalid budget")
    eq=FEYNMAN_BY_ID["I.34.27"]
    desc,X,y,names,meta=eq.generate(num_samples=80,noise_level=0.0,seed=42)
    X=np.asarray(X,dtype=float).reshape(80,-1); y=np.asarray(y,dtype=float).reshape(-1)
    order=np.argsort(X[:,0],kind="stable")
    # Exclude the 16 far rows before creating any search inputs.
    Xtr,ytr=X[order[:64]],y[order[:64]]
    folds=make_training_folds(64,n_splits=3,n_repeats=1,validation_fraction=.18,seed=42,strategy="expanding_window")
    cfg=DiscoveryConfig(niterations=a.fold_iterations,populations=5,population_size=33,parsimony=.01,pysr_timeout=a.fold_timeout_seconds)
    if a.allow_exp == "off":
        cfg.disable_auto_exp_operator = True
        cfg.unary_operators = [op for op in cfg.unary_operators if op != "exp"]
    allow_pow = {"auto": None, "on": True, "off": False}[a.allow_pow]
    try:
        report=evaluate_nested_structure_seed_stability(Xtr,ytr,folds,seeds=(42,43,44),variable_names=list(names),equation_name="I.34.27",domain="feynman_quantum",base_config=cfg,fold_iterations=a.fold_iterations,fold_timeout_seconds=a.fold_timeout_seconds,allow_pow=allow_pow,minimum_valid_folds=3,minimum_structure_recurrence=2,minimum_structure_recurrence_fraction=.5,minimum_seed_recurrence=2,minimum_seed_recurrence_fraction=.5,budget_runtime=WallBudget(a.budget_seconds))
    except InsufficientValidTrainingFoldsError as exc:
        failure_report = {
            "schema": "hds_nested_structure_seed_stability_failure_v1",
            "status": "INSUFFICIENT_VALID_FOLDS",
            "equation_id": "I.34.27", "data_seed": 42,
            "sample_count": 80, "training_rows": 64,
            "far_rows_excluded_before_search": 16,
            "fold_design": "3 disjoint expanding windows; validation_fraction=0.18",
            "allow_pow_mode": a.allow_pow,
            "allow_pow": allow_pow,
            "allow_exp_mode": a.allow_exp,
            "disable_auto_exp_operator": bool(cfg.disable_auto_exp_operator),
            "minimum_valid_folds": exc.minimum_valid_folds,
            "valid_fold_count": exc.valid_fold_count,
            "failed_fold_details": list(exc.failures),
            "far_test_data_used": False,
            "llm_provider_called": False,
            "selection_or_candidate_promotion_performed": False,
            "error": str(exc),
        }
        a.output.parent.mkdir(parents=True,exist_ok=True)
        a.output.write_text(json.dumps(failure_report,indent=2,allow_nan=False)+"\n")
        print(json.dumps({"status":failure_report["status"],"valid_fold_count":exc.valid_fold_count,"failed_fold_details":list(exc.failures),"artifact":str(a.output)},sort_keys=True))
        raise SystemExit(1) from exc
    report.update({"equation_id":"I.34.27","data_seed":42,"sample_count":80,"training_rows":64,"far_rows_excluded_before_search":16,"fold_design":"3 disjoint expanding windows; validation_fraction=0.18","fold_iterations":a.fold_iterations,"fold_timeout_seconds":a.fold_timeout_seconds,"budget_seconds":a.budget_seconds,"allow_pow_mode":a.allow_pow,"allow_exp_mode":a.allow_exp,"disable_auto_exp_operator":bool(cfg.disable_auto_exp_operator),"description":desc,"equation_metadata":meta})
    effective_unary = [
        list((((fold.get("search_telemetry") or {}).get("effective_pysr_config") or {}).get("unary_operators") or []))
        for seed_run in report.get("seed_runs", [])
        for fold in seed_run.get("fold_diagnostics", [])
    ]
    exp_ablation_verified = bool(effective_unary) and all(
        "exp" not in operators and "log" in operators for operators in effective_unary
    )
    report["exp_operator_ablation_audit"] = {
        "verified": exp_ablation_verified if a.allow_exp == "off" else None,
        "fold_count": len(effective_unary),
        "effective_unary_operators_by_fold": effective_unary,
        "log_retained": all("log" in operators for operators in effective_unary),
        "exp_absent": all("exp" not in operators for operators in effective_unary),
    }
    a.output.parent.mkdir(parents=True,exist_ok=True); a.output.write_text(json.dumps(report,indent=2,allow_nan=False)+"\n")
    if a.allow_exp == "off" and not exp_ablation_verified:
        raise SystemExit("no-exp ablation contract failed: expected log present and exp absent in every fold")
    # Keep the complete report in the artifact; emit only a compact summary
    # to Actions stdout so large telemetry payloads cannot break the pipe.
    summary = {
        "schema": report["schema"],
        "status": report["status"],
        "seeds": report["seeds"],
        "fold_search_count": sum(item["fold_search_count"] for item in report["seed_runs"]),
        "valid_fold_count": sum(item["valid_fold_count"] or 0 for item in report["seed_runs"]),
        "cross_seed_structure_count": len(report["cross_seed_structures"]),
        "stable_cross_seed_structure_count": sum(
            item["stable_across_seeds"] for item in report["cross_seed_structures"]
        ),
        "far_test_data_used": report["far_test_data_used"],
        "llm_provider_called": report["llm_provider_called"],
        "artifact": str(a.output),
    }
    print(json.dumps(summary,sort_keys=True))
    if report["far_test_data_used"] or report["llm_provider_called"]: raise SystemExit("scope contract violated")
if __name__=="__main__": main()
