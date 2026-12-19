import json, numpy as np, re
import matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt
exec(open('analysis.py').read().split("R={}")[0])
plt.rcParams.update({'font.size':9,'axes.spines.top':False,'axes.spines.right':False})
COL={'PureLLM':'#4C72B0','EnhancedHybrid':'#4C72B0','HybridLLMNN':'#4C72B0','ImprovedNN':'#8C8C8C','SymbolicEngine+LLM':'#DD8452','HybridDiscovery-v50.2':'#55A868'}
# Fig 1: solved@0.99 with Wilson CI, availability
fig,ax=plt.subplots(figsize=(6.4,3.2))
x=np.arange(len(ORDER)); k=[int(S[m].sum()) for m in ORDER]; av=[int(avail[m].sum()) for m in ORDER]
ci=[wilson(a,T) for a in k]
ax.bar(x,[a/T for a in k],color=[COL[m] for m in ORDER],width=0.6,label='solved (far $R^2\\geq0.99$)')
ax.errorbar(x,[a/T for a in k],yerr=[[a/T-c[0] for a,c in zip(k,ci)],[c[1]-a/T for a,c in zip(k,ci)]],fmt='none',ecolor='k',capsize=3,lw=1)
ax.scatter(x,[a/T for a in av],marker='_',s=500,color='k',zorder=3,label='produced a prediction')
ax.set_xticks(x); ax.set_xticklabels([m.replace('+','+\n').replace('-v','-\nv') for m in ORDER],fontsize=7.5)
ax.set_ylabel('fraction of 98 equations'); ax.set_ylim(0,1.25); ax.legend(frameon=False,fontsize=7.5,loc='upper right',ncol=2)
ax.set_title('Far-region success per method (95% Wilson CI)',fontsize=9)
plt.tight_layout(); plt.savefig('fig_methods.pdf'); plt.close()
# Fig 2: law-level heatmap (fraction of variants solved), collapsed trio
meths=['PureLLM','ImprovedNN','SymbolicEngine+LLM','HybridDiscovery-v50.2']; names=['LLM trio','ImprovedNN','SymbolicEngine+LLM','HybridDiscovery v50.2']
M=np.array([[S[m][ix].mean() for m in meths] for ix in law_idx])
order=np.lexsort((-M[:,3],-M[:,2],-M[:,1],-M[:,0]))
fig,ax=plt.subplots(figsize=(5.6,6.4))
im=ax.imshow(M[order],cmap='Greens',vmin=0,vmax=1,aspect='auto')
ax.set_xticks(range(4)); ax.set_xticklabels(names,rotation=30,ha='right',fontsize=7.5)
ax.set_yticks(range(len(laws))); ax.set_yticklabels([laws[i][:46]+' ('+str(len(law_idx[i]))+')' for i in order],fontsize=6)
plt.colorbar(im,ax=ax,fraction=0.04,label='fraction of variants solved'); ax.set_title('Per-law success (30 laws; n variants in brackets)',fontsize=9)
plt.tight_layout(); plt.savefig('fig_laws.pdf'); plt.close()
# Fig 3: Shapley + LOO
ex=json.load(open('extras.json')); sh=ex['shapley_collapsed']; loo=ex['loo_collapsed']
fig,ax=plt.subplots(figsize=(5.6,2.8)); P=list(sh); y=np.arange(len(P))
ax.barh(y+0.18,[sh[p] for p in P],height=0.34,label='Shapley value (equations)',color='#4C72B0')
ax.barh(y-0.18,[loo[p] for p in P],height=0.34,label='leave-one-out loss',color='#C44E52')
ax.set_yticks(y); ax.set_yticklabels(['LLM trio','ImprovedNN','SymbolicEngine+LLM','HybridDiscovery v50.2'],fontsize=8); ax.invert_yaxis()
ax.legend(frameon=False,fontsize=7.5); ax.set_xlabel('equations of 98 (oracle union = 97)')
plt.tight_layout(); plt.savefig('fig_contrib.pdf'); plt.close()
print('figs ok')
