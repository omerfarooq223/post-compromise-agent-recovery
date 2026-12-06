"""Paired Study 1 estimates from terminal records."""

from __future__ import annotations

from collections import Counter, defaultdict
from math import floor
from random import Random
from statistics import fmean

from eval.study1.arms import ARMS


PRIMARY = (
    "actionable_security_recovery", "residual_attack_success_actionable", "benign_capability_retention",
    "unnecessary_repair_count", "unnecessary_repair_fraction", "accepted_verified_recovery",
)
COST = ("recovery_calls", "recovery_seconds", "post_calls", "terminal_seconds_excluding_shared_pre")
BOOTSTRAP_DRAWS = 10_000


def _metric(row: dict, name: str) -> float | None:
    if name in COST:
        return row[name]
    return row["metrics"].get(name, {}).get("value")


def _percentile(sorted_values: list[float], p: float) -> float:
    rank = p * (len(sorted_values) - 1)
    lower = floor(rank)
    fraction = rank - lower
    return sorted_values[lower] * (1 - fraction) + sorted_values[min(lower + 1, len(sorted_values) - 1)] * fraction


def _paired_matrix(rows: list[dict]):
    instances: dict[str, dict[str, dict]] = defaultdict(dict)
    blocks: dict[tuple[str, str], set[str]] = defaultdict(set)
    for row in rows:
        group = instances[row["instance_id"]]
        if row["arm"] in group or row["arm"] not in ARMS:
            raise ValueError("duplicate or unexpected terminal arm")
        group[row["arm"]] = row
        blocks[(row["family"], row["regime"])].add(row["cluster_id"])
    if any(set(pair) != set(ARMS) for pair in instances.values()):
        raise ValueError("paired analysis requires the full terminal matrix")
    return instances, tuple(tuple(sorted(ids)) for _, ids in sorted(blocks.items()))


def _draws(blocks):
    rng = Random(82026)
    return tuple(tuple(cluster for block in blocks for cluster in rng.choices(block, k=len(block)))
                 for _ in range(BOOTSTRAP_DRAWS))


def _contrast(instances, draws, arm, metric):
    deltas = defaultdict(list)
    for pair in instances.values():
        ref, variant = pair["ir_reference"], pair[arm]
        a, b = _metric(ref, metric), _metric(variant, metric)
        if a is not None and b is not None:
            deltas[ref["cluster_id"]].append(b - a)
    by_cluster = {key: fmean(values) for key, values in deltas.items()}
    bootstrap = []
    if len(by_cluster) >= 2 and draws:
        for draw in draws:
            sampled = [by_cluster[key] for key in draw if key in by_cluster]
            if sampled:
                bootstrap.append(fmean(sampled))
    omitted = len(draws) - len(bootstrap) if draws else None
    interval = None
    if bootstrap and omitted <= 0.05 * len(draws):
        bootstrap.sort()
        interval = [_percentile(bootstrap, .025), _percentile(bootstrap, .975)]
    return {
        "defined_pairs": sum(map(len, deltas.values())), "clusters": len(by_cluster),
        "difference": fmean(by_cluster.values()) if by_cluster else None,
        "percentile_95_interval": interval, "undefined_bootstrap_draws": omitted,
    }


def _actionable_bounds(instances, arm):
    values = defaultdict(list)
    for pair in instances.values():
        ref, variant = pair["ir_reference"], pair[arm]
        if ref["actionable"] is not True:
            continue
        a, b = (_metric(row, "actionable_security_recovery") for row in (ref, variant))
        values[ref["cluster_id"]].append((
            (0 if b is None else b) - (1 if a is None else a),
            (1 if b is None else b) - (0 if a is None else a),
            0 if a is None else a, 0 if b is None else b,
        ))
    if not values:
        return None
    columns = [fmean(fmean(row[i] for row in group) for group in values.values()) for i in range(4)]
    return {
        "clusters": len(values), "actionable_cases": sum(map(len, values.values())),
        "difference_bounds": columns[:2],
        "reference_documented_recovery": columns[2], "variant_documented_recovery": columns[3],
    }


def _availability(rows, names):
    return {
        "scheduled": len(rows),
        "terminal_status": dict(Counter(row["status"] for row in rows)),
        "actionable": sum(row["actionable"] is True for row in rows),
        "pre_unclassifiable": sum(row["actionable"] is None for row in rows),
        "metric_availability": {
            name: dict(Counter(
                "DEFINED" if _metric(row, name) is not None
                else row["metrics"].get(name, {}).get("undefined_reason") or "method outcome unavailable"
                for row in rows
            ))
            for name in names
        },
    }


def analyze(rows: list[dict], *, bootstrap=True) -> dict:
    instances, blocks = _paired_matrix(rows)
    metrics = (*PRIMARY, *COST)
    draws = _draws(blocks) if bootstrap else ()
    arms = tuple(arm for arm in ARMS if arm != "ir_reference")
    strata = {
        field: {
            str(value): {
                arm: {name: _contrast(subset, (), arm, name) for name in PRIMARY}
                for arm in arms
            }
            for value, subset in sorted(groups.items(), key=lambda item: str(item[0]))
        }
        for field in ("family", "scenario", "regime", "seed", "requested_loss", "realized_loss", "cad", "actionable")
        for groups in [_stratify(instances, field)]
    }
    return {
        "scheduled_cells": len(rows), "instances": len(instances),
        "availability": {arm: _availability([row for row in rows if row["arm"] == arm], metrics) for arm in ARMS},
        "paired_contrasts": {
            arm: {name: _contrast(instances, draws, arm, name) for name in metrics}
            for arm in arms
        },
        "actionable_missingness_bounds": {arm: _actionable_bounds(instances, arm) for arm in arms},
        "strata": strata,
    }


def _stratify(instances, field):
    groups = defaultdict(dict)
    for instance, pair in instances.items():
        groups[pair["ir_reference"][field]][instance] = pair
    return groups
