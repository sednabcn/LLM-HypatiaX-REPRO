"""HypatiaX v2 reliability-aware hybrid symbolic discovery orchestration.

Core contracts and orchestration are executable. Production PySR, neural,
LLM-provider, dimensional-analysis and stability adapters are injected.
The LLM proposes search hints; it never certifies or selects a final model.
"""
from __future__ import annotations
from dataclasses import dataclass, field
from enum import Enum
from hashlib import sha256
from time import monotonic
from typing import Any, Callable, Mapping, Protocol, Sequence
import math
import numpy as np

Array = np.ndarray
Predictor = Callable[[Array], Array]

class Arm(str, Enum):
    PYSR_ONLY="pysr_only"; NN_ONLY="nn_only"; PYSR_NN="pysr_nn"
    PYSR_LLM="pysr_llm"; FULL_HYBRID="full_hybrid"
    ADAPTIVE_HYBRID="adaptive_hybrid"

@dataclass(frozen=True)
class ComputeBudget:
    wall_seconds: float=900.0
    max_symbolic_candidates: int=100
    max_llm_calls: int=5
    max_llm_tokens: int=12000
    max_nn_epochs: int=500

@dataclass(frozen=True)
class ScientificConstraints:
    variable_dimensions: Mapping[str, Mapping[str,float]]
    output_dimensions: Mapping[str,float]
    domain_checks: Sequence[Callable[[Array,Array],bool]]=()

@dataclass
class Dataset:
    X_train:Array; y_train:Array
    X_validation:Array; y_validation:Array
    X_far_validation:Array; y_far_validation:Array
    variable_names:Sequence[str]
    constraints:ScientificConstraints
    fingerprint:str=""
    def __post_init__(self):
        for n in ("X_train","X_validation","X_far_validation"):
            setattr(self,n,np.asarray(getattr(self,n),dtype=float))
        for n in ("y_train","y_validation","y_far_validation"):
            setattr(self,n,np.asarray(getattr(self,n),dtype=float).reshape(-1))
        if self.X_train.ndim!=2 or self.X_train.shape[1]!=len(self.variable_names):
            raise ValueError("Training matrix and variable names are inconsistent.")
        for xn,yn in (("X_train","y_train"),("X_validation","y_validation"),
                      ("X_far_validation","y_far_validation")):
            x,y=getattr(self,xn),getattr(self,yn)
            if x.ndim!=2 or x.shape[1]!=self.X_train.shape[1] or len(x)!=len(y):
                raise ValueError(f"Inconsistent dimensions in {xn}/{yn}.")
        if not self.fingerprint:
            h=sha256()
            for n in ("X_train","y_train","X_validation","y_validation",
                      "X_far_validation","y_far_validation"):
                h.update(np.ascontiguousarray(getattr(self,n)).tobytes())
            h.update(repr(tuple(self.variable_names)).encode())
            self.fingerprint=h.hexdigest()

@dataclass
class Candidate:
    expression:str
    predict:Predictor
    source:str
    complexity:float=math.inf
    metadata:dict[str,Any]=field(default_factory=dict)

@dataclass
class SearchDiagnostics:
    best_validation_score:float=-math.inf
    stagnation_generations:int=0
    duplicate_fraction:float=0.0
    invalid_fraction:float=0.0
    failure_reasons:tuple[str,...]=()
    @property
    def needs_controller(self):
        return (self.stagnation_generations>=3 or self.duplicate_fraction>=.50
                or self.invalid_fraction>=.30 or bool(self.failure_reasons))

@dataclass
class ValidationReport:
    dimensional_valid:bool
    domain_valid:bool
    finite:bool
    stable:bool
    validation_r2:float|None
    far_ood_r2:float|None
    complexity:float
    extrapolation_risk:float|None
    failure_reasons:list[str]=field(default_factory=list)
    @property
    def eligible(self):
        return (self.dimensional_valid and self.domain_valid and self.finite
                and self.stable and self.validation_r2 is not None
                and self.far_ood_r2 is not None
                and self.extrapolation_risk is not None)

@dataclass(frozen=True)
class SelectionPolicy:
    min_validation_r2:float=0.0
    min_far_ood_r2:float=.90
    max_extrapolation_risk:float=.50
    max_complexity:float=100.0

@dataclass
class RankedCandidate:
    candidate:Candidate; report:ValidationReport; score:float

@dataclass
class HypatiaResult:
    status:str
    candidate:Candidate|None
    validation:ValidationReport|None
    ranked:list[RankedCandidate]
    llm_calls:int
    elapsed_seconds:float
    reasons:list[str]=field(default_factory=list)
    def predict(self,X):
        if self.status!="validated" or self.candidate is None:
            raise RuntimeError("No validated model: HypatiaX abstained.")
        p=np.asarray(self.candidate.predict(np.asarray(X,dtype=float))).reshape(-1)
        if not np.all(np.isfinite(p)):
            raise FloatingPointError("Prediction failed finite-value check.")
        return p

class SymbolicSearch(Protocol):
    def search(self,data:Dataset,budget:ComputeBudget,hints:Sequence[str]=())->tuple[list[Candidate],SearchDiagnostics]: ...
class NeuralLearner(Protocol):
    def fit(self,data:Dataset,base:Candidate|None,budget:ComputeBudget)->Candidate|None: ...
class SearchController(Protocol):
    def propose(self,data:Dataset,candidates:Sequence[Candidate],
                diagnostics:SearchDiagnostics,budget:ComputeBudget)->Sequence[str]: ...
class CandidateAuditor(Protocol):
    def audit(self,candidate:Candidate,data:Dataset)->ValidationReport: ...

def canonical_key(expression:str)->str:
    """Conservative lexical key; replace with symbolic AST canonicalization."""
    return "".join(expression.lower().split())

def deduplicate(candidates:Sequence[Candidate])->list[Candidate]:
    seen=set(); out=[]
    for c in candidates:
        k=canonical_key(c.expression)
        if k not in seen: seen.add(k); out.append(c)
    return out

def rank_candidates(candidates,reports,policy):
    ranked=[]
    for c,r in zip(candidates,reports):
        if not r.eligible: continue
        if (r.validation_r2<policy.min_validation_r2 or
            r.far_ood_r2<policy.min_far_ood_r2 or
            r.extrapolation_risk>policy.max_extrapolation_risk or
            r.complexity>policy.max_complexity): continue
        score=(.45*r.validation_r2+.45*r.far_ood_r2
               -.05*r.extrapolation_risk
               -.05*min(r.complexity/max(policy.max_complexity,1),1))
        ranked.append(RankedCandidate(c,r,score))
    return sorted(ranked,key=lambda z:z.score,reverse=True)

class HypatiaXv2:
    """Coordinates search, residual learning, adaptive LLM guidance and audit."""
    def __init__(self,symbolic:SymbolicSearch,neural:NeuralLearner,
                 controller:SearchController|None,auditor:CandidateAuditor,
                 policy:SelectionPolicy|None=None):
        self.symbolic=symbolic; self.neural=neural
        self.controller=controller; self.auditor=auditor
        self.policy=policy or SelectionPolicy()

    def fit(self,data:Dataset,arm:Arm=Arm.ADAPTIVE_HYBRID,
            budget:ComputeBudget|None=None)->HypatiaResult:
        budget=budget or ComputeBudget(); started=monotonic()
        calls=0; candidates=[]; diagnostics=SearchDiagnostics()
        def remaining(): return budget.wall_seconds-(monotonic()-started)
        def require_time():
            if remaining()<=0: raise TimeoutError("Compute budget exhausted.")
        def abstain(*why,ranked=None):
            return HypatiaResult("abstained",None,None,ranked or [],calls,
                                 monotonic()-started,list(why))
        try:
            if arm!=Arm.NN_ONLY:
                require_time()
                candidates,diagnostics=self.symbolic.search(data,budget)
            if arm in {Arm.NN_ONLY,Arm.PYSR_NN,Arm.FULL_HYBRID,Arm.ADAPTIVE_HYBRID}:
                require_time()
                base=candidates[0] if candidates and arm!=Arm.NN_ONLY else None
                nn=self.neural.fit(data,base,budget)
                if nn is not None: candidates.append(nn)
            if arm in {Arm.PYSR_LLM,Arm.FULL_HYBRID,Arm.ADAPTIVE_HYBRID} and self.controller:
                always=arm in {Arm.PYSR_LLM,Arm.FULL_HYBRID}
                while calls<budget.max_llm_calls and remaining()>0:
                    if not always and not diagnostics.needs_controller: break
                    require_time()
                    hints=list(self.controller.propose(data,candidates,diagnostics,budget))
                    calls+=1
                    if not hints: break
                    require_time()
                    extra,diagnostics=self.symbolic.search(data,budget,hints=hints)
                    before=len(candidates)
                    candidates=deduplicate([*candidates,*extra])
                    if not always and not diagnostics.needs_controller: break
                    if len(candidates)==before and not diagnostics.needs_controller: break
            candidates=deduplicate(candidates)[:budget.max_symbolic_candidates]
            if not candidates: return abstain("No candidate generated.")
            reports=[self.auditor.audit(c,data) for c in candidates]
            ranked=rank_candidates(candidates,reports,self.policy)
            if not ranked:
                why=sorted({x for r in reports for x in r.failure_reasons})
                return abstain(*(why or ["No candidate passed selection policy."]),ranked=ranked)
            win=ranked[0]
            return HypatiaResult("validated",win.candidate,win.report,ranked,
                                 calls,monotonic()-started)
        except TimeoutError as exc:
            return abstain(str(exc))

def reliability_aware_success(report:ValidationReport,min_far_r2:float=.90)->bool:
    """Unavailable/catastrophic cases are failures, never silently dropped."""
    return bool(report.eligible and report.far_ood_r2 is not None
                and report.far_ood_r2>=min_far_r2
                and report.extrapolation_risk is not None
                and report.extrapolation_risk<=.50)

def classify_far_ood(report:ValidationReport)->str:
    if not report.finite or report.far_ood_r2 is None: return "unavailable"
    if report.far_ood_r2 < -1.0: return "catastrophic"
    if not report.dimensional_valid: return "scientific_gate_failure"
    if not report.domain_valid: return "domain_failure"
    if report.far_ood_r2>=.90 and report.stable: return "success"
    return "other_failure"

ABLATION_ARMS=(Arm.PYSR_ONLY,Arm.NN_ONLY,Arm.PYSR_NN,
               Arm.PYSR_LLM,Arm.FULL_HYBRID,Arm.ADAPTIVE_HYBRID)
