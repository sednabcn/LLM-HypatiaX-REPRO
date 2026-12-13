from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
BENCHMARK = ROOT / "hypatiax" / "experiments" / "benchmarks" / "run_comparative_suite_benchmark_v2.py"
VALIDATOR = ROOT / "scripts" / "ci" / "validate_exp2_extrap_smoke.py"


def test_v50_2_worker_emits_explicit_non_native_implementation_provenance():
    source = BENCHMARK.read_text(encoding="utf-8")
    assert '_selected_implementation == "v50_2"' in source
    assert '"engine_family": "hybrid_discovery"' in source
    assert '"implementation_mode": "v50_2"' in source
    assert '"native_v60_pipeline": False' in source
    assert '"provenance_source": "hybrid_factory_selection"' in source
    assert '_implementation_provenance.update({' in source
    assert 'result["implementation_provenance"] = _implementation_provenance' in source


def test_v50_2_validator_requires_the_explicit_implementation_record():
    source = VALIDATOR.read_text(encoding="utf-8")
    assert 'implementation.get("engine_family") != "hybrid_discovery"' in source
    assert 'implementation.get("native_v60_pipeline") is True' in source



def test_hybrid_method_label_tracks_selected_implementation():
    source = BENCHMARK.read_text(encoding="utf-8")
    assert 'super().__init__(f"HybridDiscoverySystem {implementation} (tools)", verbose)' in source
    assert 'implementation=self._hybrid_implementation' in source
    assert 'hybrid_implementation=args.hybrid_implementation' in source
    assert '"HybridDiscoverySystem v60 (tools)"' in source


def test_benchmark_provenance_distinguishes_actual_llm_and_pysr_routes():
    source = BENCHMARK.read_text(encoding="utf-8")
    assert '"llm_only"' in source
    assert '"llm_plus_pysr"' in source
    assert '"hybrid_llm_better"' in source
    assert '"pysr_time") is not None' in source
    assert '"route_unclassified"' in source
    assert '"engine_route": _discovery.get("llm_mode", "unknown")' in source
    assert '"pysr_refinement_used"' in source


def test_symbolic_search_uses_local_rng_without_global_reseeding():
    source = (ROOT / "hypatiax" / "tools" / "symbolic" / "symbolic_engine.py").read_text(encoding="utf-8")
    hybrid = (ROOT / "hypatiax" / "tools" / "symbolic" / "hybrid_system_v50_2.py").read_text(encoding="utf-8")
    assert "random.seed(42)" not in source
    assert "np.random.seed(42)" not in source
    assert "random.seed(42)" not in hybrid
    assert "np.random.seed(42)" not in hybrid
    assert "self._rng = random.Random(42)" in source
    assert "self._rng.choice(self.variables)" in source


def test_selected_formula_is_bound_to_selected_candidate_record_without_textual_identity_assumption():
    source = (ROOT / "hypatiax" / "tools" / "symbolic" / "hybrid_system_v50_2.py").read_text(encoding="utf-8")
    assert '"selected_candidate_formula_binding": "candidate_id"' in source
    assert '"selected_candidate_formula_match": True' in source
    assert '"selected_candidate_expression_text_match"' in source
    assert '"selected_candidate_formula_sha256"' in source
    assert '"selected_report_expression_sha256"' in source
    assert '_candidate_result_by_id.get(_report.selected_candidate_id) is best_result' in source
    assert "selected candidate ID is not bound to a non-empty report/result formula" in source
    assert "selected candidate formula does not match the selected report record" not in source
