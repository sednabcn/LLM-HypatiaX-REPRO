#!/usr/bin/env python3
"""Reproduce split-stratified descriptive summaries from recovered Core-15 checkpoints."""
import argparse,csv,json,math,statistics
from collections import Counter
from pathlib import Path
ARMS=("pysr_only","hypatia_nollm","hypatia")
PROTOCOLS=("random_8020","random_4060","pca_8020","pca_4060")
SEEDS=(42,99,123,777,2024)
EQ_IDS=tuple(str(i) for i in range(15))
def finite(records,key):
 return [r[key] for r in records if isinstance(r.get(key),(int,float)) and math.isfinite(r[key])]
def summary(xs):
 if not xs:return (0,None,None,None)
 xs=sorted(xs); q=statistics.quantiles(xs,n=4,method="inclusive") if len(xs)>1 else [xs[0]]*3
 return len(xs),statistics.median(xs),q[0],q[2]
def main():
 p=argparse.ArgumentParser();p.add_argument("--matrix-root",type=Path,required=True);p.add_argument("--output-dir",type=Path,required=True);a=p.parse_args()
 data={}
 for protocol in PROTOCOLS:
  for seed in SEEDS:
   for arm in ARMS:
    path=a.matrix_root/protocol/arm/f"seed{seed}"/"exp1_ablation_checkpoint.json"
    data[protocol,seed,arm]=json.loads(path.read_text())
 rows=[];mismatches=[]
 for protocol in PROTOCOLS:
  for seed in SEEDS:
   for eq in EQ_IDS:
    fps=[data[protocol,seed,arm][eq]["dataset_fingerprint"] for arm in ARMS]
    if not (fps[0]==fps[1]==fps[2]):mismatches.append((protocol,seed,eq))
  for arm in ARMS:
   records=[data[protocol,seed,arm][eq][arm] for seed in SEEDS for eq in EQ_IDS]
   done=[r for r in records if r.get("success") is True]
   n,med,q1,q3=summary(finite(done,"test_r2"))
   rn,rmed,_,_=summary(finite(done,"total_time_s"))
   far=Counter((r.get("extrap_r2_status") or {}).get("far") or "not_available" for r in records)
   rows.append({"split_protocol":protocol,"arm":arm,"pipeline_success":len(done),"scientific_gate_pass":sum(r.get("scientific_status")=="pass" for r in records),"test_r2_n":n,"test_r2_median":med,"test_r2_q1":q1,"test_r2_q3":q3,"runtime_n":rn,"runtime_median_s":rmed,"far_ok":far["ok"],"far_catastrophic":far["catastrophic"],"far_nonfinite_pred":far["nonfinite_pred"],"far_pred_out_of_range":far["pred_out_of_range"],"far_not_available":far["not_available"]})
 a.output_dir.mkdir(parents=True,exist_ok=True)
 with (a.output_dir/"core15_matrix_performance_summary.csv").open("w",newline="") as f:
  w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
 with (a.output_dir/"fingerprint_mismatch_groups.csv").open("w",newline="") as f:
  w=csv.writer(f);w.writerow(["split_protocol","seed","equation_id"]);w.writerows(mismatches)
 print(f"workers={len(PROTOCOLS)*len(ARMS)*len(SEEDS)} terminal_records={len(PROTOCOLS)*len(ARMS)*len(SEEDS)*15} mismatched_groups={len(mismatches)}")
if __name__=="__main__":main()
