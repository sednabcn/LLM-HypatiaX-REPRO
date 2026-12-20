import json, itertools, math, collections, re
import numpy as np
exec(open('analysis.py').read().split("R={}")[0])   # reuse loaders/helpers
# collapsed Shapley (trio as one player)
P=['LLM-trio','ImprovedNN','SymbolicEngine+LLM','HybridDiscovery-v50.2']
SP={'LLM-trio':S['PureLLM'],'ImprovedNN':S['ImprovedNN'],'SymbolicEngine+LLM':S['SymbolicEngine+LLM'],'HybridDiscovery-v50.2':S['HybridDiscovery-v50.2']}
def v(sub):
    u=np.zeros(T,bool)
    for m in sub: u|=SP[m]
    return int(u.sum())
n=len(P); sh={}
for m in P:
    s=0
    for r_ in range(n):
        for sub in itertools.combinations([x for x in P if x!=m],r_):
            s+=math.factorial(r_)*math.factorial(n-r_-1)/math.factorial(n)*(v(list(sub)+[m])-v(list(sub)))
    sh[m]=s
loo={m:v(P)-v([x for x in P if x!=m]) for m in P}
print('shapley collapsed',sh,'sum',sum(sh.values()),'oracle',v(P)); print('loo',loo)
# the unsolved by all
un=[t for t in tests if not any(S[m][tests.index(t)] for m in ORDER)]; print('unsolved by any:',un,[ {m:far(m,t) for m in ORDER} for t in un])
# law-level: laws where all variants solved
for m in ORDER:
    full=sum(all(S[m][i] for i in ix) for ix in law_idx); print(m,'laws fully solved',full,'/',len(laws))
# failing laws
bad=collections.OrderedDict()
for t in tests:
    if not S['PureLLM'][tests.index(t)]: bad.setdefault(law(t),[]).append(t)
for L,ts in bad.items():
    print(L[:70],len(ts),{m:sum(S[m][tests.index(t)] for t in ts) for m in ORDER})
# resid correction on LLM-failing equations?
print('resid applied on LLM-failing:',sum(bool(G['EnhancedHybrid'][t]['residual_correction_applied']) for t in bad_t) if (bad_t:=[t for ts in bad.values() for t in ts]) else 0)
# SymbolicEngine/V50 unavailable overlap with LLM fails
print('V50 not avail',sum(~avail['HybridDiscovery-v50.2']),'Symb not avail',sum(~avail['SymbolicEngine+LLM']),'both',int((~avail['HybridDiscovery-v50.2']&~avail['SymbolicEngine+LLM']).sum()))
# domain hardness
dm=collections.defaultdict(list)
for t in tests: dm[dom[t]].append(t)
# training/far design
r0=rows[0]; print({k:r0[k] for k in ['extrap_n_train','extrap_n_test','extrap_train_frac']})
fr=[r['extrap_x_train_max'] for r in rows[:5]]
print(set(r['extrap_train_frac'] for r in rows))
# negative R2 magnitude
print(sorted([round(far('PureLLM',t),2) for t in tests if far('PureLLM',t) is not None and far('PureLLM',t)<0.99]))
# runtime totals incl. wall of delegated trio
print({m:round(sum(G[m][t]['runtime'] for t in tests)/3600,2) for m in ORDER})
# llm_called / LLM names in description? check a prompt-leak proxy: equation names contain named laws
named=[t for t in tests if re.search(r"law|equation|Nernst|Arrhenius|Lorentz|Zeeman|Clausius|Henderson|Fourier|Planck|Coulomb|Ohm|Faraday|Maxwell|Bernoulli|Boltzmann|Michaelis",t)]
print('equations with named-law/eq text in test name:',len(named),'/',T)
json.dump(dict(shapley_collapsed=sh,loo_collapsed=loo,unsolved=un),open('extras.json','w'),indent=1)
