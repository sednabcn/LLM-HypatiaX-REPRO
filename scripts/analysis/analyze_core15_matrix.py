#!/usr/bin/env python3
"""Descriptive, failure-aware audit of recovered Core-15 worker checkpoints."""
import argparse,csv,json,math,statistics
from collections import Counter
from pathlib import Path
ARMS=("pysr_only","hypatia_nollm","hypatia")
PROTOCOLS=("random_8020","random_4060","pca_8020","pca_4060")
SEEDS=(42,99,123,777,2024)
EQ_IDS=tuple(str(i) for i in range(15))
def finite_values(records,key):
 return [r[key] for r in records if isinstance(r.get(key),(int,float)) and math.isfinite(r[key])]
def stats(values):
 if not values:return {"n":0,"median":None,"q1":None,"q3":None,"mean":None}
 xs=sorted(values);q=statistics.quantiles(xs,n=4,method="inclusive") if len(xs)>1 else [xs[0]]*3
 return {"n":len(xs),"median":statistics.median(xs),"q1":q[0],"q3":q[2],"mean":statistics.mean(xs)}
def main():
 p=argparse.ArgumentParser()
 p.add_argument("--matrix-root",type=Path,required=True)
 p.add_argument("--output-dir",type=Path,required=True)
 a=p.parse_args()
 data={}
 for protocol in PROTOCOLS:
  for seed in SEEDS:
   for arm in ARMS:
    path=a.matrix_root/protocol/arm/f"seed{seed}"/"exp1_ablation_checkpoint.json"
    data[protocol,seed,arm]=json.loads(path.read_text(encoding="utf-8"))
 rows=[];mismatches=[]
 for protocol in PROTOCOLS:
  for seed in SEEDS:
   for eq in EQ_IDS:
    fps=[data[protocol,seed,arm][eq]["dataset_fingerprint"] for arm in ARMS]
    if not (fps[0]==fps[1]==fps[2]):
     mismatches.append({"split_protocol":protocol,"seed":seed,"equation_id":int(eq),
                        "equation_name":data[protocol,seed,ARMS[0]][eq].get("name","")})
  for arm in ARMS:
   records=[data[protocol,seed,arm][eq][arm] for seed in SEEDS for eq in EQ_IDS]
   done=[r for r in records if r.get("success") is True]
   far=Counter((r.get("extrap_r2_status") or {}).get("far") or "not_available" for r in records)
   test=stats(finite_values(done,"test_r2"))
   rmse=stats(finite_values(done,"test_rmse"))
   runtime=stats(finite_values(done,"total_time_s"))
   far_ok=finite_values([r for r in records if (r.get("extrap_r2_status") or {}).get("far")=="ok"],"extrap_r2_far")
   rows.append({
    "split_protocol":protocol,"arm":arm,"records_expected":75,
    "pipeline_success":len(done),"pipeline_success_rate":len(done)/75,
    "scientific_gate_pass":sum(r.get("scientific_status")=="pass" for r in records),
    "scientific_gate_failed":sum(r.get("scientific_status")=="failed" for r in records),
    "test_r2_n":test["n"],"test_r2_median":test["median"],"test_r2_q1":test["q1"],"test_r2_q3":test["q3"],
    "test_rmse_n":rmse["n"],"test_rmse_median":rmse["median"],
    "runtime_n":runtime["n"],"runtime_median_s":runtime["median"],
    "far_ok":far["ok"],"far_median_r2_when_ok":statistics.median(far_ok) if far_ok else None,
    "far_catastrophic":far["catastrophic"],"far_nonfinite_pred":far["nonfinite_pred"],
    "far_pred_out_of_range":far["pred_out_of_range"],"far_not_available":far["not_available"]})
 a.output_dir.mkdir(parents=True,exist_ok=True)
 (a.output_dir/"core15_matrix_performance_summary.json").write_text(json.dumps(rows,indent=2,allow_nan=False)+"\n",encoding="utf-8")
 (a.output_dir/"core15_matrix_dataset_fingerprint_mismatches.json").write_text(json.dumps(mismatches,indent=2)+"\n",encoding="utf-8")
 with (a.output_dir/"core15_matrix_performance_summary.csv").open("w",newline="",encoding="utf-8") as f:
  w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
 with (a.output_dir/"core15_matrix_dataset_fingerprint_mismatches.csv").open("w",newline="",encoding="utf-8") as f:
  w=csv.DictWriter(f,fieldnames=list(mismatches[0]));w.writeheader();w.writerows(mismatches)
 print(f"workers={len(PROTOCOLS)*len(ARMS)*len(SEEDS)} terminal_records={len(PROTOCOLS)*len(ARMS)*len(SEEDS)*15} fingerprint_mismatches={len(mismatches)}")
if __name__=="__main__":main()
