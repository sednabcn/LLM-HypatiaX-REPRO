#!/usr/bin/env python3
"""Read-only expanded replay of campaign 49381716759; no model/search imports."""
from __future__ import annotations
import argparse, ast, hashlib, json, math, statistics, csv, re
from pathlib import Path
import importlib.metadata as metadata
from typing import Any
import numpy as np
import sympy as sp
from sklearn.model_selection import train_test_split
import paper1_replay_core15_archive as prior
import paper1_prepare_core15_archive as adapter

SPLITS = ("random_8020", "random_4060", "pca_8020", "pca_4060")
ARMS = ("pysr_only", "hypatia_nollm", "hypatia")
SOURCE_HASHES = {**prior.SOURCE_HASHES, "pca_split_utils.py": "a99daf8f3ce0955b2c792db0155f6f7486a58b9c640efbafe3e7d361ba969041"}
FUNCS = {"sqrt", "cos", "sin", "exp", "log", "sign", "Abs"}
ABSENT = (None, "", "N/A", "None")
def safe_formula(s, names):
    tree=ast.parse(s, mode="eval")
    allowed=(ast.Expression,ast.BinOp,ast.UnaryOp,ast.Call,ast.Name,ast.Load,ast.Constant,
             ast.Add,ast.Sub,ast.Mult,ast.Div,ast.Pow,ast.UAdd,ast.USub)
    engineer={f"ratio_{a}_{b}" for a in names for b in names if a!=b}
    for n in ast.walk(tree):
        if not isinstance(n,allowed): raise ValueError(f"unsupported syntax {ast.dump(n)}")
        if isinstance(n,ast.Constant) and type(n.value) not in (int,float): raise ValueError("constant")
        if isinstance(n,ast.Name) and n.id not in set(names)|FUNCS|engineer: raise ValueError(n.id)
        if isinstance(n,ast.Call) and (not isinstance(n.func,ast.Name) or n.func.id not in FUNCS or n.keywords):
            raise ValueError("invalid function")
    return sp.sympify(s,locals={n:sp.Symbol(n) for n in names})
def finite(v): return isinstance(v,(float,int)) and math.isfinite(v)
def same(a,b):
    return (not finite(a) and not finite(b)) or (finite(a) and finite(b) and abs(a-b)<=1e-8*max(1,abs(a)))
def jsonnum(a): return float(a) if finite(a) else None
def fingerprint(meta,bundle):
    h=hashlib.sha256(json.dumps(meta,sort_keys=True,separators=(",",":")).encode())
    for label,arrays in (("train_bundle",bundle["train"]), *[(f"extrapolation_{n}",a) for n,a in sorted(bundle["extrapolation"].items())]):
        h.update(label.encode())
        for a in arrays:
            z=np.ascontiguousarray(np.asarray(a,dtype=np.float64))
            h.update(str(z.shape).encode("ascii"));h.update(z.tobytes())
    return h.hexdigest()
def main():
    import zipfile
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--artifact-zip",type=Path,required=True);p.add_argument("--source-dir",type=Path,required=True)
    p.add_argument("--correction-ledger",type=Path,required=True);p.add_argument("--output-dir",type=Path,required=True)
    a=p.parse_args()
    assert adapter.digest(a.artifact_zip)==adapter.SHA
    assert adapter.digest(a.correction_ledger)==adapter.LEDGER_SHA
    for name,sha in SOURCE_HASHES.items(): assert adapter.digest(a.source_dir/name)==sha,name
    ledger=json.loads(a.correction_ledger.read_text())
    corrections={(r["split"],r["seed"],r["eq_i"],r["arm"]):r for r in ledger["records"]}
    assert len(corrections)==8
    pca={};exec(compile((a.source_dir/"pca_split_utils.py").read_text(),"pca_split_utils.py","exec"),pca)
    bench={"np":np,"hashlib":hashlib,"train_test_split":train_test_split,"pca_directed_split":pca["pca_directed_split"],"dbg":lambda *_:None}
    prior.extract(ast.parse((a.source_dir/"exp1_ablation.py").read_text()),{"EXTRAP_REGIMES","CORE_15","EQ_ID","generate_data","generate_extrap_data","build_core15_dataset_override","_safe_rmse","_safe_mae"},bench,"exp1_ablation.py")
    engine={"np":np,"Any":Any}
    prior.extract(ast.parse((a.source_dir/"hybrid_system_v50_2.py").read_text()),{"_make_original_space_predictor"},engine,"hybrid_system_v50_2.py")
    deps={}
    for name in ("constants.py","extreme_scale_preprocessing.py","r2_canonical.py"):
        exec(compile((a.source_dir/name).read_text(),name,"exec"),deps)
    def r2(y,p):return deps["r2_scored"](y,p,sign_flip=False)[0]
    def predict(expr,names,xt,yt,scale,X):
        xf,yl=[False]*len(names),False
        if scale:
            _,_,xf,yl,_=deps["apply_extreme_scale_preprocessing"](xt,yt,preserve_original_variable_space=False,log_threshold=4,abs_mag_threshold=1e5)
        f=engine["_make_original_space_predictor"](safe_formula(expr,names),names,names,xf,yl,["numpy"],constants=deps["PHYSICAL_CONSTANTS"])
        if f is None:raise ValueError("predictor unavailable")
        with np.errstate(all="ignore"):return np.asarray(f(X),dtype=float).reshape(-1)
    rows=[]; exact=0; metadata_only=0; checked=set()
    with zipfile.ZipFile(a.artifact_zip) as z:
        for split in SPLITS:
            method,pct=split.split("_");bench["EXP1_SPLIT_METHOD"]=method;bench["EXP1_TEST_SIZE"]=int(pct[2:])/100
            for seed in adapter.SEEDS:
                data={arm:json.loads(z.read(f"core15_matrix/{split}/{arm}/seed{seed}/exp1_ablation_results.json")) for arm in ARMS}
                for idx,eq in enumerate(bench["CORE_15"]):
                    bundle,fp=bench["build_core15_dataset_override"](eq,seed)
                    entries={arm:data[arm][str(idx)] for arm in ARMS}
                    rec=entries[ARMS[0]]["dataset_fingerprint"]; sha=rec["sha256"]
                    assert all(x["dataset_fingerprint"]["sha256"]==sha for x in entries.values())
                    if fp["sha256"]==sha: exact+=1
                    elif fingerprint(rec["split_metadata"],bundle)==sha:metadata_only+=1
                    else:raise ValueError(f"fingerprint mismatch {split} {seed} {idx}")
                    xt,xv,yt,yv=bundle["train"][:4]; xe,ye=bundle["extrapolation"]["far"]
                    for arm,entry in entries.items():
                        r=entry[arm];ex=r.get("best_expression")
                        ident=(split,seed,idx,arm); fixed=corrections.get(ident)
                        flagged=bool(arm!="pysr_only" and ex not in ABSENT and r.get("scale_log") and re.search(r"-\s*1\)\*sign\(",ex))
                        assert flagged==bool(fixed),("correction-detection difference",ident)
                        row={"split":split,"seed":seed,"equation_id":idx,"equation":eq["name"],"arm":arm,
                            "saved_formula":ex not in ABSENT,"selected_route":r.get("selected_route"),
                            "success_original":r.get("success"),"test_original":jsonnum(r.get("test_r2")),"far_original":jsonnum(r.get("extrap_r2_far")),
                            "corrected":bool(fixed),"test_replay":None,"far_replay":None,"test_match":None,"far_match":None}
                        if ex not in ABSENT:
                            scale=bool(r.get("scale_log")) and arm!="pysr_only"
                            v=r2(yv,predict(ex,eq["vars"],xt,yt,scale,xv))
                            row["test_replay"]=jsonnum(v);row["test_match"]=same(r.get("test_r2"),v)
                            if arm!="pysr_only":
                                w=r2(ye,predict(ex,eq["vars"],xt,yt,scale,xe))
                                row["far_replay"]=jsonnum(w);row["far_match"]=same(r.get("extrap_r2_far"),w)
                            if not row["test_match"] or row["far_match"] is False:raise ValueError(f"score mismatch {ident} {row}")
                        if fixed:
                            assert arm=="hypatia" and scale and ex==fixed["best_expression"]
                            assert all(r.get(k)==v for k,v in fixed["recorded"].items()),ident
                            pv=predict(ex,eq["vars"],xt,yt,False,xv)
                            calculated={"test_r2":r2(yv,pv),"test_rmse":bench["_safe_rmse"](yv,pv),"test_mae":bench["_safe_mae"](yv,pv)}
                            for reg,(X,y) in bundle["extrapolation"].items():
                                pred=predict(ex,eq["vars"],xt,yt,False,X)
                                calculated.update({f"extrap_r2_{reg}":r2(y,pred),f"extrap_rmse_{reg}":bench["_safe_rmse"](y,pred),f"extrap_mae_{reg}":bench["_safe_mae"](y,pred)})
                            assert all(same(fixed["corrected"].get(k),v) for k,v in calculated.items()),(ident,calculated)
                            assert bool(np.isfinite(pv).all())==fixed["corrected"]["predictor_valid"],ident
                            metrics=[r.get("train_r2"),r.get("train_rmse"),*list(calculated.values())[:3]]
                            success=bool(r.get("fit_status")=="success" and all(finite(x) for x in metrics))
                            assert success==fixed["corrected"]["success"],ident
                            checked.add(ident)
                            r={**r,**fixed["corrected"]}
                            row["corrected_test_replay"]=jsonnum(calculated["test_r2"])
                            row["corrected_far_replay"]=jsonnum(calculated["extrap_r2_far"])
                        row.update(success=bool(r.get("success")),test=jsonnum(r.get("test_r2")),far=jsonnum(r.get("extrap_r2_far")),
                                   far_raw=jsonnum((r.get("extrap_r2_raw") or {}).get("far")),
                                   far_status=(r.get("extrap_r2_status") or {}).get("far"))
                        rows.append(row)
    assert checked==set(corrections)
    assert len(rows)==900 and exact+metadata_only==300
    def summarize(arm):
        rs=[r for r in rows if r["arm"]==arm]; t=[r["test"] for r in rs if finite(r["test"])]; f=[r["far"] for r in rs if finite(r["far"])]
        return dict(attempts=len(rs),success=sum(r["success"] for r in rs),test_finite=len(t),median_test=statistics.median(t),
                    test_below_minus_one=sum(x < -1 for x in t),far_finite=len(f),median_far=statistics.median(f),
                    negative_far=sum(x < 0 for x in f),raw_far_finite=sum(finite(r["far_raw"]) for r in rs),raw_far_median=statistics.median(r["far_raw"] for r in rs if finite(r["far_raw"])),raw_negative_far=sum(finite(r["far_raw"]) and r["far_raw"]<0 for r in rs),far_status_counts={str(v):sum(r["far_status"]==v for r in rs) for v in sorted(set(r["far_status"] for r in rs),key=str)},near_exact_far=sum(x > .999999 for x in f),
                    near_exact_far_llm_route=sum(r["selected_route"]=="llm_proposal" and finite(r["far"]) and r["far"]>.999999 for r in rs),
                    test_replayed=sum(r["test_match"] is True for r in rs),far_replayed=sum(r["far_match"] is True for r in rs))
    arms={arm:summarize(arm) for arm in ARMS}
    b={(r["split"],r["seed"],r["equation_id"]):r for r in rows if r["arm"]=="hypatia_nollm"}
    c={(r["split"],r["seed"],r["equation_id"]):r for r in rows if r["arm"]=="hypatia"}
    pairs=[(key,max(-1,c[key]["far"])-max(-1,b[key]["far"])) for key in b if b[key]["success"] and c[key]["success"] and finite(b[key]["far"]) and finite(c[key]["far"])]
    finite_pairs=[(key,max(-1,c[key]["far"])-max(-1,b[key]["far"])) for key in b if finite(b[key]["far"]) and finite(c[key]["far"])]
    raw_pairs=[(key,max(-1,c[key]["far_raw"])-max(-1,b[key]["far_raw"])) for key in b if finite(b[key]["far_raw"]) and finite(c[key]["far_raw"])]
    raw_means=[statistics.mean(d for k,d in raw_pairs if k[2]==i) for i in range(15) if any(k[2]==i for k,d in raw_pairs)]
    finite_mean=[statistics.mean(d for k,d in finite_pairs if k[2]==i) for i in range(15) if any(k[2]==i for k,d in finite_pairs)]
    comparisons={str(tol):{"wins":sum(d>tol for _,d in pairs),"losses":sum(d < -tol for _,d in pairs),"ties":sum(abs(d)<=tol for _,d in pairs)} for tol in (0,1e-8,1e-6,1e-4,1e-3)}
    eq_means=[statistics.mean(d for k,d in pairs if k[2]==i) for i in range(15) if any(k[2]==i for k,d in pairs)]
    summary={"archive_sha256":adapter.SHA,"ledger_sha256":adapter.LEDGER_SHA,"historical_commit":prior.COMMIT,"source_hashes":SOURCE_HASHES,
      "runtime":{n:metadata.version(n) for n in ("numpy","scipy","scikit-learn","sympy","pandas")},
      "dataset_groups":300,"exact_fingerprints":exact,"arrays_match_with_archived_pca_metadata":metadata_only,"known_corrections_replayed":len(checked),
      "arms":arms,"far_paired_success_finite":{"pairs":len(pairs),"floor":-1,"tie_sensitivity":comparisons,
      "equation_count":len(eq_means),"median_equation_mean_delta":statistics.median(eq_means)},
      "far_paired_finite_any_status":{"pairs":len(finite_pairs),"floor":-1,"tie_tolerance":1e-4,"wins":sum(d>1e-4 for _,d in finite_pairs),"losses":sum(d<-1e-4 for _,d in finite_pairs),"ties":sum(abs(d)<=1e-4 for _,d in finite_pairs),"median_equation_mean_delta":statistics.median(finite_mean)},
      "far_paired_raw_finite_any_status":{"pairs":len(raw_pairs),"floor":-1,"tie_tolerance":1e-4,"wins":sum(d>1e-4 for _,d in raw_pairs),"losses":sum(d < -1e-4 for _,d in raw_pairs),"ties":sum(abs(d)<=1e-4 for _,d in raw_pairs),"median_equation_mean_delta":statistics.median(raw_means)},
      "random_8020_pysr_test_replayed":sum(r["split"]=="random_8020" and r["arm"]=="pysr_only" and r["test_match"] is True for r in rows),
      "scope":"Original archived formula scoring and eight ledger corrections; no search or scientific gate rerun. PySR far not replayed. Finite-only medians and counts exclude missing/nonfinite scores."}
    a.output_dir.mkdir(parents=True,exist_ok=True)
    (a.output_dir/"core15_expanded_audit.json").write_text(json.dumps(summary,indent=2,allow_nan=False)+"\n")
    fields=list(dict.fromkeys(k for row in rows for k in row))
    with (a.output_dir/"core15_expanded_audit_records.csv").open("w",newline="") as f:
        w=csv.DictWriter(f,fieldnames=fields);w.writeheader();w.writerows(rows)
    print(json.dumps(summary,indent=2))
if __name__=="__main__":main()
