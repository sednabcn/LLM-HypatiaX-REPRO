"""Deterministic runtime-aware dispatch for Exp2 Feynman extrapolation domains.

Durations are rounded wall-clock observations from Actions run 49559689189.
Unobserved domains use the median observed duration; update this table only
from recorded worker timings, not intuition.
"""
from __future__ import annotations

from statistics import median

OBSERVED_DOMAIN_MINUTES = {
    "feynman_electrostatics": 49.7,
    "feynman_magnetism": 20.1,
    "feynman_mechanics": 51.2,
    "feynman_optics": 41.4,
    "feynman_probability": 24.3,
    "feynman_quantum": 126.7,
    "feynman_thermodynamics": 104.9,
}
FALLBACK_MINUTES = median(OBSERVED_DOMAIN_MINUTES.values())


def balance_domains(domains: list[str], n_shards: int) -> tuple[list[list[str]], list[float]]:
    """Assign every domain once using stable longest-processing-time-first bins."""
    if n_shards < 1:
        raise ValueError("n_shards must be positive")
    if len(domains) != len(set(domains)):
        raise ValueError("domain assignments must be unique")
    if not domains:
        return [[] for _ in range(n_shards)], [0.0] * n_shards

    original_order = {domain: index for index, domain in enumerate(domains)}
    shards: list[list[str]] = [[] for _ in range(n_shards)]
    loads = [0.0] * n_shards
    weighted = sorted(
        domains,
        key=lambda domain: (-OBSERVED_DOMAIN_MINUTES.get(domain, FALLBACK_MINUTES),
                            original_order[domain]),
    )
    for domain in weighted:
        shard_index = min(range(n_shards), key=lambda index: (loads[index], index))
        shards[shard_index].append(domain)
        loads[shard_index] += OBSERVED_DOMAIN_MINUTES.get(domain, FALLBACK_MINUTES)

    # Preserve the registry order within each worker: stable logs and retries.
    for shard in shards:
        shard.sort(key=original_order.__getitem__)
    return shards, loads
