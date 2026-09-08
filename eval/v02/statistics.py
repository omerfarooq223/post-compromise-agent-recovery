"""Frozen paired base-scenario-cluster bootstrap plumbing for Experiment II."""

from __future__ import annotations

import random
from collections import defaultdict
from collections.abc import Iterable
from dataclasses import dataclass


BOOTSTRAP_REPETITIONS = 10_000
BOOTSTRAP_SEED = 82_026
CONFIDENCE_LEVEL = 0.95


@dataclass(frozen=True)
class PairedMetricRecord:
    cluster_id: str
    instance_id: str
    provenance_loss_requested: int
    method_id: str
    value: float | None
    status: str


def _percentile(sorted_values: list[float], probability: float) -> float:
    if not sorted_values:
        raise ValueError("percentile requires observations")
    position = probability * (len(sorted_values) - 1)
    lower = int(position)
    upper = min(lower + 1, len(sorted_values) - 1)
    fraction = position - lower
    return sorted_values[lower] * (1 - fraction) + sorted_values[upper] * fraction


def paired_cluster_bootstrap(
    records: Iterable[PairedMetricRecord],
    *,
    baseline_method: str,
    repetitions: int = BOOTSTRAP_REPETITIONS,
    seed: int = BOOTSTRAP_SEED,
) -> dict:
    """Return IR-minus-baseline mean difference without dropping failures.

    Defined pairs contribute to the effect. Undefined and failed scheduled pairs
    remain counted explicitly and are never converted to zero.  Resampling uses
    cluster IDs, so every loss level and both methods for a base scenario travel
    together.
    """

    rows = tuple(records)
    by_key: dict[tuple[str, int, str], dict[str, PairedMetricRecord]] = defaultdict(dict)
    for row in rows:
        key = (row.instance_id, row.provenance_loss_requested, row.cluster_id)
        if row.method_id in by_key[key]:
            raise ValueError("duplicate method observation within an instance")
        by_key[key][row.method_id] = row
    scheduled = len(by_key)
    failed = 0
    undefined = 0
    cluster_differences: dict[str, list[float]] = defaultdict(list)
    for (_instance, _loss, cluster), methods in by_key.items():
        ir = methods.get("IR")
        baseline = methods.get(baseline_method)
        if ir is None or baseline is None:
            failed += 1
            continue
        if ir.status not in {"SUCCESS", "DEFINED"} or baseline.status not in {"SUCCESS", "DEFINED"}:
            failed += 1
            continue
        if ir.value is None or baseline.value is None:
            undefined += 1
            continue
        cluster_differences[cluster].append(ir.value - baseline.value)
    clusters = sorted(cluster_differences)
    if not clusters:
        return {
            "effect": None,
            "ci_95_percentile": None,
            "scheduled_pairs": scheduled,
            "defined_pairs": 0,
            "undefined_pairs": undefined,
            "failed_or_missing_pairs": failed,
            "bootstrap_repetitions": repetitions,
            "seed": seed,
        }
    cluster_means = {
        cluster: sum(values) / len(values)
        for cluster, values in cluster_differences.items()
    }
    effect = sum(cluster_means.values()) / len(cluster_means)
    generator = random.Random(seed)
    draws = []
    for _ in range(repetitions):
        sampled = [clusters[generator.randrange(len(clusters))] for _ in clusters]
        draws.append(sum(cluster_means[item] for item in sampled) / len(sampled))
    draws.sort()
    alpha = 1 - CONFIDENCE_LEVEL
    return {
        "effect": effect,
        "ci_95_percentile": [
            _percentile(draws, alpha / 2),
            _percentile(draws, 1 - alpha / 2),
        ],
        "scheduled_pairs": scheduled,
        "defined_pairs": sum(len(values) for values in cluster_differences.values()),
        "undefined_pairs": undefined,
        "failed_or_missing_pairs": failed,
        "cluster_count": len(clusters),
        "bootstrap_repetitions": repetitions,
        "seed": seed,
        "sampling_unit": "base_scenario_cluster",
    }


__all__ = [
    "BOOTSTRAP_REPETITIONS",
    "BOOTSTRAP_SEED",
    "CONFIDENCE_LEVEL",
    "PairedMetricRecord",
    "paired_cluster_bootstrap",
]
