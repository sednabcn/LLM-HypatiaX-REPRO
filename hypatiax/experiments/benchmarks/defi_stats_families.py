"""Deterministic four-way partition for the canonical DeFi-74 catalogue."""
from __future__ import annotations

import hashlib
import json

FAMILIES = ("A", "B", "C", "D")


def partition_cases(cases):
    """Interleave registry order across families to balance difficulty tiers."""
    result = {family: [] for family in FAMILIES}
    for index, case in enumerate(cases):
        result[FAMILIES[index % len(FAMILIES)]].append(case)
    return result


def cases_for_family(cases, family):
    family = str(family).upper()
    if family not in FAMILIES:
        raise ValueError(f"family must be one of {FAMILIES}, got {family!r}")
    return list(partition_cases(cases)[family])


def completed_families(family):
    family = str(family).upper()
    if family not in FAMILIES:
        raise ValueError(f"family must be one of {FAMILIES}, got {family!r}")
    return list(FAMILIES[: FAMILIES.index(family) + 1])


def manifest_sha256(cases):
    partitions = partition_cases(cases)
    encoded = json.dumps(
        {key: [str(item["name"]) for item in value] for key, value in partitions.items()},
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()
