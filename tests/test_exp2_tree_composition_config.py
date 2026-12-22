from hypatiax.experiments.benchmarks.exp2_tree_composition_config import (
    fold_subtree_composition_enabled,
)


def test_fold_subtree_composition_is_disabled_by_default(monkeypatch):
    monkeypatch.delenv("HYPATIAX_ENABLE_FOLD_SUBTREE_COMPOSITION", raising=False)
    assert fold_subtree_composition_enabled() is False


def test_fold_subtree_composition_requires_explicit_opt_in(monkeypatch):
    monkeypatch.setenv("HYPATIAX_ENABLE_FOLD_SUBTREE_COMPOSITION", "0")
    assert fold_subtree_composition_enabled() is False
    monkeypatch.setenv("HYPATIAX_ENABLE_FOLD_SUBTREE_COMPOSITION", "1")
    assert fold_subtree_composition_enabled() is True
