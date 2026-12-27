import csv, json, sys, collections, importlib.util, math
csv.field_size_limit(10**9)
import pathlib,subprocess,tempfile
R=str(pathlib.Path(__file__).resolve().parents[2])+'/'
D='4379bc1c241434a216c6111fcbf1af44c4a103ff:defi_stats_checkpoints/defi74-auto-8020-49876785523/8020/exp1_hypatiax_stats_8020_multiseed/'
T=pathlib.Path(tempfile.mkdtemp())
for n in ('case_seed_records.csv','summary.json'):
    (T/n).write_bytes(subprocess.check_output(['git','-C',R,'show',D+n]))
s=importlib.util.spec_from_file_location('a',R+'scripts/ci/aggregate_exp1_hypatiax_stats_defi.py'); a=importlib.util.module_from_spec(s); s.loader.exec_module(a)
def holm_ok(d):
    out,run={},0
    for i,(k,p) in enumerate(sorted(d.items(),key=lambda kv:kv[1])):
        run=max(run,min(1,(len(d)-i)*p)); out[k]=run
    return out
for split,path,sj in [('8020',str(T/'case_seed_records.csv'),str(T/'summary.json')),
  ('4060',R+'defi-4060-checkpoint/exp1_hypatiax_stats_4060_multiseed/case_seed_records.csv',R+'defi-4060-checkpoint/exp1_hypatiax_stats_4060_multiseed/summary.json')]:
    rows=list(csv.DictReader(open(path)))
    for r in rows: r['seed']=int(r['seed'])
    old=json.load(open(sj)); print('=====',split,len(rows),'stored contrasts:',json.dumps(old['contrasts']))
    for arm in a.ARMS:
        sub=[r for r in rows if r['arm']==arm]; v=[float(r['test_r2']) for r in sub if r['status']=='completed' and a.finite(r['test_r2'])]
        v.sort()
        print(arm,len(sub),len(v),'mean',sum(v)/len(v) if v else None,'median',v[len(v)//2] if v else None,'neg',sum(x<0 for x in v))
    p={}
    for n,(l,rg,sd) in enumerate([('hypatia','hypatia_nollm',20261201),('hypatia','pysr_only',20261202),('hypatia_nollm','pysr_only',20261203)]):
        res=a.infer(a.contrast(rows,l,rg),sd,10000,20000); k=f'{l}_minus_{rg}'; print(k,res)
        if n and res['sign_flip_p'] is not None: p[k]=res['sign_flip_p']
    print('holm as coded',a.holm(p),'\nholm correct',holm_ok(p))
