import json, collections, itertools, math, re
import numpy as np
from scipy import stats
D='/home/claude/llm-hypatiax-repro/hypatiax/data/results/comparison_results/feynman-tests/exp2_extrap/'
rows=json.load(open(D+'benchmark_results_extrap.json'))
rep=json.load(open(D+'discovery_reports_extrap.json'))['records']
summ=json.load(open(D+'exp2_extrap_summary.json'))
diag=json.load(open(D+'exp2_gate_diagnostics.json'))
SHORT={'PureLLM Baseline (core)':'PureLLM','EnhancedHybridSystemDeFi (core)':'EnhancedHybrid',
 'HybridSystemLLMNN all-domains (core)':'HybridLLMNN','ImprovedNN (core)':'ImprovedNN',
 'HybridDiscoverySystem v50_2 (tools)':'HybridDiscovery-v50.2','SymbolicEngineWithLLM (tools)':'SymbolicEngine+LLM'}
ORDER=['PureLLM','EnhancedHybrid','HybridLLMNN','ImprovedNN','SymbolicEngine+LLM','HybridDiscovery-v50.2']
tests=sorted({r['test'] for r in rows}); T=len(tests)
dom={r['test']:r['domain'] for r in rows}
law=lambda t: re.sub(r'\s*\[extrap:[^\]]*\]\s*$','',t)
laws=sorted({law(t) for t in tests})
G={}  # method -> test -> row
for r in rows: G.setdefault(SHORT[r['method']],{})[r['test']]=r
far=lambda m,t: G[m][t]['extrap_r2_far']
def solved(m,t,th=0.99):
    v=far(m,t); return v is not None and v>=th
S={m:np.array([solved(m,t) for t in tests]) for m in ORDER}
S9={m:np.array([solved(m,t,0.9) for t in tests]) for m in ORDER}
avail={m:np.array([far(m,t) is not None for t in tests]) for m in ORDER}
def wilson(k,n,z=1.96):
    p=k/n; d=1+z*z/n; c=p+z*z/(2*n); a=z*math.sqrt(p*(1-p)/n+z*z/(4*n*n)); return (c-a)/d,(c+a)/d
# cluster bootstrap by law
rng=np.random.default_rng(20261219)
law_idx=[[i for i,t in enumerate(tests) if law(t)==L] for L in laws]
def cboot(vec,B=5000):
    out=[]
    for _ in range(B):
        pick=rng.integers(0,len(laws),len(laws)); idx=[i for p in pick for i in law_idx[p]]
        out.append(vec[idx].mean())
    return np.percentile(out,[2.5,97.5])
R={}
R['meta']={'run_id':summ['run_id'],'git_sha':summ['git_sha'],'equations':T,'laws':len(laws),'domains':len({dom[t] for t in tests}),'methods':len(ORDER),'rows':len(rows)}
tab=[]
for m in ORDER:
    k=int(S[m].sum()); lo,hi=wilson(k,T); clo,chi=cboot(S[m].astype(float))
    a=avail[m]; fv=np.array([far(m,t) for t in tests if far(m,t) is not None])
    nr=np.array([G[m][t]['extrap_nrmse_far'] for t in tests if G[m][t]['extrap_nrmse_far'] is not None])
    rt=np.array([G[m][t]['runtime'] for t in tests])
    tab.append(dict(method=m,avail=int(a.sum()),solved99=k,solved90=int(S9[m].sum()),rate=k/T,wlo=lo,whi=hi,clo=float(clo),chi=float(chi),
      precision=k/int(a.sum()) if a.sum() else None,median_far=float(np.median(fv)),n_neg=int((fv<0).sum()),median_nrmse=float(np.median(nr)),
      rt_med=float(np.median(rt)),rt_tot_h=float(rt.sum()/3600)))
R['methods']=tab
# pairwise McNemar exact
pw={}
for a,b in itertools.combinations(ORDER,2):
    b01=int((S[a]&~S[b]).sum()); b10=int((~S[a]&S[b]).sum()); n=b01+b10
    p=1.0 if n==0 else stats.binomtest(b01,n,0.5).pvalue
    pw[f'{a}|{b}']=dict(a_only=b01,b_only=b10,p=float(p))
R['mcnemar']=pw
# oracle / leave-one-out / unique / Shapley (coverage game)
UN=np.zeros(T,bool)
for m in ORDER: UN|=S[m]
R['oracle_solved']=int(UN.sum())
# collapse functionally identical methods for LOO
def v(sub):
    if not sub: return 0
    u=np.zeros(T,bool)
    for m in sub: u|=S[m]
    return int(u.sum())
loo={m:v(ORDER)-v([x for x in ORDER if x!=m]) for m in ORDER}
uniq={m:int((S[m]&~np.any([S[x] for x in ORDER if x!=m],axis=0)).sum()) for m in ORDER}
n=len(ORDER); shap={}
for m in ORDER:
    s=0.0
    for r_ in range(n):
        for sub in itertools.combinations([x for x in ORDER if x!=m],r_):
            w=math.factorial(r_)*math.factorial(n-r_-1)/math.factorial(n)
            s+=w*(v(list(sub)+[m])-v(list(sub)))
    shap[m]=s
R['contrib']={m:dict(loo=loo[m],unique=uniq[m],shapley=shap[m]) for m in ORDER}
# trio equivalence
trio=['PureLLM','EnhancedHybrid','HybridLLMNN']
R['trio_identical_far_r2']=int(sum(far(trio[0],t)==far(trio[1],t)==far(trio[2],t) for t in tests))
R['trio_identical_formula_text']=int(sum(len({G[m][t]['formula'] for m in trio})==1 for t in tests))
R['resid_applied']={m:int(sum(bool(G[m][t]['residual_correction_applied']) for t in tests)) for m in trio}
ra=[t for t in tests if G['EnhancedHybrid'][t]['residual_correction_applied']]
R['resid_delta']=[ (far('EnhancedHybrid',t),far('PureLLM',t)) for t in ra]
# per domain
doms=sorted({dom[t] for t in tests})
pd_={}
for d in doms:
    ts=[i for i,t in enumerate(tests) if dom[tests[i]]==d]
    pd_[d]=dict(n=len(ts),**{m:int(S[m][ts].sum()) for m in ORDER},oracle=int(UN[ts].sum()))
R['per_domain']=pd_
# LLM-failure set
bad=[t for t in tests if not S['PureLLM'][tests.index(t)]]
R['llm_fail']=[dict(test=t,domain=dom[t],**{m:far(m,t) for m in ORDER}) for t in bad]
R['llm_fail_rescue']={m:int(sum(S[m][tests.index(t)] for t in bad)) for m in ORDER}
# V50.2 pipeline
rm={x['equation']:x['discovery_report'] for x in rep}
ct=collections.Counter(); src=collections.Counter(); srcok=collections.Counter()
for t in tests:
    d=rm[t]; ok=G['HybridDiscovery-v50.2'][t]['success']; st_=d['status']
    ct[(st_,bool(ok))]+=1
    sel=d.get('selected_candidate_id')
    if sel:
        c=[c for c in d['candidates'] if c['candidate_id']==sel]
        s=c[0]['source'] if c else 'unknown'
        src[s]+=1; srcok[(s,bool(ok),bool(solved('HybridDiscovery-v50.2',t)))]+=1
R['v50']=dict(status_vs_success={f'{k[0]}|{k[1]}':v for k,v in ct.items()},selected_source=dict(src),
   selected_source_outcome={f'{k[0]}|success={k[1]}|solved={k[2]}':v for k,v in srcok.items()},
   diag={k:diag[k] for k in ['report_count','candidate_count','pareto_candidate_count','selected_candidate_count','reports_with_empty_pareto_set','report_status_counts','candidate_source_counts','pareto_candidate_source_counts','selected_candidate_source_counts']})
# conditional on availability: of accepted & selected candidate source, far r2 where available
# law-level (cluster) stats
R['law_counts']=collections.Counter(law(t) for t in tests).most_common(5)
R['multi_variant_laws']=sum(1 for L in laws if sum(1 for t in tests if law(t)==L)>1)
json.dump(R,open('results.json','w'),indent=1,default=float)
print(json.dumps({k:R[k] for k in ['meta','oracle_solved','contrib','trio_identical_far_r2','trio_identical_formula_text','resid_applied','llm_fail_rescue','v50']},indent=1,default=float))
for r in tab: print({k:(round(v,3) if isinstance(v,float) else v) for k,v in r.items()})
print({k:v for k,v in pw.items() if v['p']<0.05})
print(R['resid_delta'])
