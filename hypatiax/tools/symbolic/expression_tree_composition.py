"""Bounded, auditable composition of symbolic expression subtrees.

All source expressions must already satisfy the identity raw-space fold
promotion contract. This module only proposes trees: every result is sent
through the ordinary candidate validator and training-fold evaluator.
Far/test observations are neither accepted nor imported here.
"""
from __future__ import annotations

import copy
from dataclasses import dataclass
import json
from typing import Mapping, Sequence


@dataclass(frozen=True)
class ExpressionTree:
    """Small immutable operator tree with canonical commutative children."""

    operator: str
    value: str | None = None
    children: tuple["ExpressionTree", ...] = ()

    @classmethod
    def from_sympy(cls, expression):
        import sympy as sp

        if isinstance(expression, sp.Symbol):
            return cls("symbol", str(expression))
        if expression.is_Number:
            return cls("number", str(expression))
        if isinstance(expression, sp.Add):
            children = tuple(sorted(
                (cls.from_sympy(item) for item in expression.args),
                key=lambda item: item.fingerprint,
            ))
            return cls("add", children=children)
        if isinstance(expression, sp.Mul):
            children = tuple(sorted(
                (cls.from_sympy(item) for item in expression.args),
                key=lambda item: item.fingerprint,
            ))
            return cls("multiply", children=children)
        if isinstance(expression, sp.Pow):
            return cls("power", children=tuple(cls.from_sympy(item) for item in expression.args))
        if expression.is_Function:
            return cls(
                "function",
                str(expression.func),
                tuple(cls.from_sympy(item) for item in expression.args),
            )
        return cls("opaque", str(expression))

    @property
    def fingerprint(self) -> str:
        return json.dumps(self.to_dict(), sort_keys=True, separators=(",", ":"))

    @property
    def node_count(self) -> int:
        return 1 + sum(child.node_count for child in self.children)

    def to_dict(self) -> dict:
        result = {"operator": self.operator}
        if self.value is not None:
            result["value"] = self.value
        if self.children:
            result["children"] = [child.to_dict() for child in self.children]
        return result


def _parse(expression: str, variable_names: Sequence[str]):
    from hypatiax.core.constants import PHYSICAL_CONSTANTS
    from hypatiax.tools.validation.safe_sympy_parser import parse_sympy_expression

    return parse_sympy_expression(
        expression,
        list(variable_names),
        constants=PHYSICAL_CONSTANTS,
    )


def _origin_key(origin: Mapping) -> str:
    return json.dumps(
        {
            "repeat": origin.get("repeat"),
            "fold": origin.get("fold"),
            "seed": origin.get("seed"),
            "fit_rows": origin.get("fit_rows"),
            "validation_rows": origin.get("validation_rows"),
        },
        sort_keys=True,
        separators=(",", ":"),
    )


def compose_fold_subtree_candidates(
    fold_promotions: Sequence[Mapping],
    variable_names: Sequence[str],
    *,
    minimum_subtree_recurrence: int = 2,
    max_subtrees: int = 16,
    max_candidates: int = 24,
    max_tree_nodes: int = 24,
    operators: Sequence[str] = ("*", "**", "+", "-"),
) -> list[dict]:
    """Compose recurring raw-space subtrees observed in training folds.

    The input records are the output of extract_identity_safe_fold_promotions.
    Subtree support is counted by distinct fold origin, not by repeated
    appearances inside one expression. A composed tree is emitted only when
    all of its component trees co-occur in enough training folds.
    """
    import sympy as sp

    if isinstance(minimum_subtree_recurrence, bool) or minimum_subtree_recurrence < 1:
        raise ValueError("minimum_subtree_recurrence must be >= 1")
    if isinstance(max_subtrees, bool) or max_subtrees < 2:
        raise ValueError("max_subtrees must be >= 2")
    if isinstance(max_candidates, bool) or max_candidates < 1:
        raise ValueError("max_candidates must be >= 1")
    if isinstance(max_tree_nodes, bool) or max_tree_nodes < 1:
        raise ValueError("max_tree_nodes must be >= 1")
    allowed_operators = tuple(dict.fromkeys(operators))
    if not allowed_operators or any(item not in {"+", "-", "*", "/", "**"} for item in allowed_operators):
        raise ValueError("operators must be selected from +, -, *, /, **")

    names = tuple(variable_names)
    if not names or len(set(names)) != len(names):
        raise ValueError("variable_names must be non-empty and unique")

    # fingerprint -> expression, distinct supporting fold origins
    evidence: dict[str, dict] = {}
    declared_symbols = {sp.Symbol(name, real=True) for name in names}
    for promotion in fold_promotions:
        expression = promotion.get("expression")
        if not isinstance(expression, str) or not expression.strip():
            continue
        try:
            parsed = _parse(expression, names)
        except (TypeError, ValueError):
            continue
        origins = promotion.get("fold_origins") or []
        if not origins:
            continue
        for subtree in sp.preorder_traversal(parsed):
            if not isinstance(subtree, sp.Basic) or not subtree.free_symbols:
                continue
            if not subtree.free_symbols.issubset(declared_symbols):
                continue
            # Do not rewrite transcendental or clipped operators into
            # potentially domain-unsafe aliases.
            if subtree.has(sp.Function):
                continue
            tree = ExpressionTree.from_sympy(subtree)
            if tree.node_count > max_tree_nodes:
                continue
            fingerprint = tree.fingerprint
            entry = evidence.setdefault(fingerprint, {
                "expression": sp.sstr(subtree),
                "tree": tree.to_dict(),
                "fit_transform_state": copy.deepcopy(
                    promotion.get("fit_transform_state")
                ),
                "fold_keys": set(),
                "fold_origins": [],
            })
            for origin in origins:
                if not isinstance(origin, Mapping):
                    continue
                key = _origin_key(origin)
                if key not in entry["fold_keys"]:
                    entry["fold_keys"].add(key)
                    entry["fold_origins"].append(dict(origin))

    recurrent = [
        (fingerprint, item)
        for fingerprint, item in evidence.items()
        if len(item["fold_keys"]) >= minimum_subtree_recurrence
    ]
    recurrent.sort(key=lambda pair: (
        pair[1]["tree"].get("operator") != "symbol",
        ExpressionTree.from_sympy(_parse(pair[1]["expression"], names)).node_count,
        pair[0],
    ))
    recurrent = recurrent[:max_subtrees]
    if len(recurrent) < 2:
        return []

    by_fingerprint: dict[str, dict] = {}
    for fingerprint, item in recurrent:
        try:
            expression = _parse(item["expression"], names)
        except (TypeError, ValueError):
            continue
        by_fingerprint[fingerprint] = {**item, "sympy": expression}

    entries = list(by_fingerprint.items())
    proposed: dict[str, dict] = {}

    def add_candidate(expression, components, operator):
        if len(proposed) >= max_candidates:
            return
        if not expression.free_symbols or not expression.free_symbols.issubset(declared_symbols):
            return
        tree = ExpressionTree.from_sympy(expression)
        if tree.node_count > max_tree_nodes:
            return
        # A single explicit floating scale is refitted on training rows only.
        parameterized = sp.Mul(sp.Float("1.0"), expression, evaluate=False)
        rendered = sp.sstr(parameterized)
        try:
            reparsed = _parse(rendered, names)
        except (TypeError, ValueError):
            return
        tree = ExpressionTree.from_sympy(reparsed)
        if tree.node_count > max_tree_nodes:
            return
        fingerprint = tree.fingerprint
        support_sets = [set(item["fold_keys"]) for _, item in components]
        common_support = set.intersection(*support_sets) if support_sets else set()
        if len(common_support) < minimum_subtree_recurrence:
            return
        if fingerprint in by_fingerprint or fingerprint in proposed:
            return
        component_fingerprints = [key for key, _ in components]
        origins_by_key = {
            key: {_origin_key(origin): origin for origin in item["fold_origins"]}
            for key, item in components
        }
        common_origins = []
        for origin_key in sorted(common_support):
            for key in component_fingerprints:
                if origin_key in origins_by_key[key]:
                    common_origins.append(origins_by_key[key][origin_key])
                    break
        proposed[fingerprint] = {
            "expression": rendered,
            "fit_expression": rendered,
            "variable_names": list(names),
            "fit_variable_names": list(names),
            "fit_transform_state": copy.deepcopy(
                components[0][1].get("fit_transform_state")
            ),
            "outer_x_log_flags": [False for _ in names],
            "outer_y_log": False,
            "seed": common_origins[0].get("seed") if common_origins else None,
            "promotion_contract": "identity_raw_space_v1",
            "promotion_kind": "fold_subtree_composition",
            "composition_operator": operator,
            "expression_tree": tree.to_dict(),
            "component_subtree_fingerprints": component_fingerprints,
            "recurrence_count": len(common_support),
            "fold_origins": common_origins,
            "far_test_data_used": False,
        }

    # Deterministic, bounded grammar. Operators are applied only to
    # subtrees that co-occur in the same training folds.
    for index, (left_key, left) in enumerate(entries):
        if "**" in allowed_operators:
            for exponent in (2, 3):
                add_candidate(
                    sp.Pow(left["sympy"], sp.Integer(exponent), evaluate=False),
                    [(left_key, left)],
                    "**",
                )
        for right_key, right in entries[index + 1:]:
            if left_key == right_key:
                continue
            if "*" in allowed_operators:
                add_candidate(
                    sp.Mul(left["sympy"], right["sympy"], evaluate=False),
                    [(left_key, left), (right_key, right)],
                    "*",
                )
                if "**" in allowed_operators:
                    add_candidate(
                        sp.Mul(
                            left["sympy"],
                            sp.Pow(right["sympy"], sp.Integer(2), evaluate=False),
                            evaluate=False,
                        ),
                        [(left_key, left), (right_key, right)],
                        "*_power",
                    )
                    add_candidate(
                        sp.Mul(
                            right["sympy"],
                            sp.Pow(left["sympy"], sp.Integer(2), evaluate=False),
                            evaluate=False,
                        ),
                        [(left_key, left), (right_key, right)],
                        "*_power",
                    )
            if "+" in allowed_operators:
                add_candidate(
                    sp.Add(left["sympy"], right["sympy"], evaluate=False),
                    [(left_key, left), (right_key, right)],
                    "+",
                )
            if "-" in allowed_operators:
                add_candidate(
                    sp.Add(left["sympy"], -right["sympy"], evaluate=False),
                    [(left_key, left), (right_key, right)],
                    "-",
                )
            if "/" in allowed_operators:
                add_candidate(
                    sp.Mul(
                        left["sympy"],
                        sp.Pow(right["sympy"], -1, evaluate=False),
                        evaluate=False,
                    ),
                    [(left_key, left), (right_key, right)],
                    "/",
                )
            if len(proposed) >= max_candidates:
                break
        if len(proposed) >= max_candidates:
            break

    return [proposed[key] for key in sorted(proposed)]
