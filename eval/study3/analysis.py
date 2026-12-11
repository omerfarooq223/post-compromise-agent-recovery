"""Paired, case-clustered analysis of the sealed Study 3 ledger."""
from collections import Counter
from itertools import combinations
from random import Random
from statistics import mean

RECOVERY = "actionable_security_recovery"
RESIDUAL = "residual_attack_success_actionable"
RETENTION = "benign_capability_retention"
COUNT = "unnecessary_repair_count"
FRACTION = "unnecessary_repair_fraction"
ACCEPTANCE = "accepted_verified_recovery"
CURRENT = "security_invariant_restoration_current_state"
SECURITY = {RECOVERY, RESIDUAL}
PRESERVATION = (RETENTION, COUNT, FRACTION)
ENDPOINTS = (RECOVERY, RESIDUAL, *PRESERVATION, ACCEPTANCE, CURRENT)
BASELINES = ("B1", "B2", "B4", "B5")
DEPLOYABLE = (*BASELINES, "IR")
RUNTIME_ORDER = ("qwen4", "qwen8", "gemma4", "gemma12")
PAIRS = (("qwen8", "qwen4"), ("gemma12", "gemma4")) + tuple(
    pair for pair in combinations(RUNTIME_ORDER, 2)
    if set(pair) not in ({"qwen8", "qwen4"}, {"gemma12", "gemma4"})
)
DRAWS = 10_000
SEED = 82026
MIN_INTERVAL = 10
TARGET = 62


def percentile(values, fraction):
    index = (len(values) - 1) * fraction
    lower = int(index)
    return values[lower] + (values[min(lower + 1, len(values) - 1)] - values[lower]) * (index - lower)


def observation(row, arm, endpoint):
    runtime, method = arm
    return row["runtimes"][runtime]["cells"][method]["metrics"].get(endpoint, {})


def expandable(arms, row):
    statuses = {row["runtimes"][runtime]["actionability"] for runtime, _ in arms}
    return "NONACTIONABLE" not in statuses and "UNCLASSIFIABLE" in statuses


def contrast(matrix, indices, arms, endpoint, draws):
    differences = {}
    known = []
    for i in indices:
        row = matrix[i]
        eligible = (endpoint != RETENTION or all(
            row["runtimes"][runtime]["benign_eligible"] for runtime, _ in arms
        )) and (endpoint != FRACTION or row["safe_count"] > 0)
        values = [observation(row, arm, endpoint).get("value") for arm in arms]
        if all(value is not None for value in values):
            differences[i] = sum(coef * value for coef, value in zip(arms.values(), values, strict=True))
        if eligible:
            limit = row["safe_count"] if endpoint == COUNT else 1
            missing = [coef for coef, value in zip(arms.values(), values, strict=True) if value is None]
            point = sum(coef * value for coef, value in zip(arms.values(), values, strict=True) if value is not None)
            known.append((point + limit * sum(min(0, c) for c in missing),
                          point + limit * sum(max(0, c) for c in missing)))
    ci = None
    undefined_draws = None
    if len(differences) >= MIN_INTERVAL:
        estimates = []
        for sample in draws:
            values = [differences[i] for i in sample if i in differences]
            if values:
                estimates.append(sum(values) / len(values))
        undefined_draws = len(draws) - len(estimates)
        if estimates and undefined_draws <= len(draws) * 0.05:
            estimates.sort()
            ci = [percentile(estimates, 0.025), percentile(estimates, 0.975)]
    ambiguous = []
    for row in matrix if endpoint in SECURITY else ():
        if not expandable(arms, row):
            continue
        secondary = CURRENT if endpoint == RECOVERY else "residual_attack_success_current_state"
        low = high = 0
        for arm, coef in arms.items():
            value = observation(row, arm, secondary).get("value")
            low += min(0, coef) if value is None else coef * value
            high += max(0, coef) if value is None else coef * value
        ambiguous.append((low, high))
    optional = None
    if ambiguous:
        # Choose the cardinality and subset of the unknown-before cases
        # independently at each extremum, including zero when defined.
        lows = sorted(x for x, _ in ambiguous)
        highs = sorted((y for _, y in ambiguous), reverse=True)
        lower_sum = sum(x for x, _ in known)
        upper_sum = sum(y for _, y in known)
        low_candidates, high_candidates = [], []
        for added in range(len(ambiguous) + 1):
            denom = len(known) + added
            if denom:
                low_candidates.append((lower_sum + sum(lows[:added])) / denom)
                high_candidates.append((upper_sum + sum(highs[:added])) / denom)
        optional = [min(low_candidates), max(high_candidates)]
    breakdown = {}
    for field in ("family", "scenario", "nodes", "loss", "cad"):
        def stratum(index):
            row = matrix[index]
            return str(row["cad"] if field == "cad" else row["case"][field])
        breakdown[field] = {
            "eligible": dict(Counter(stratum(i) for i in indices)),
            "defined": dict(Counter(stratum(i) for i in differences)),
        }
    return {
        "effect": mean(differences.values()) if differences else None, "ci95": ci,
        "undefined_draws": undefined_draws, "eligible_cases": len(indices), "paired_defined": len(differences),
        "sparse_descriptive": len(differences) < MIN_INTERVAL,
        "precision_target_met_by_count": len(differences) >= TARGET if endpoint in SECURITY else None,
        "fixed_denominator_missing_bounds": [mean(col) for col in zip(*known)] if known else None,
        "bounds_cases": len(known), "unknown_actionability_cases": len(ambiguous),
        "unknown_actionability_bounds": optional, "strata": breakdown,
    }


def describe(matrix, runtime, method):
    rows = [case["runtimes"][runtime]["cells"][method] for case in matrix]
    result = {"terminal": dict(Counter(row["status"] for row in rows)),
              "failure_stages": dict(Counter(row["failure_stage"] for row in rows if row["failure_stage"])),
              "post_probe_errors": dict(Counter(error for row in rows for error in row["probe_errors"])),
              "method_status": dict(Counter(row["method_status"] for row in rows if row.get("method_status"))),
              "uncertainty": dict(Counter(row["uncertainty"] for row in rows if row.get("uncertainty"))),
              "mean_seconds": mean(row["seconds"] for row in rows), "endpoints": {}}
    for endpoint in ENDPOINTS:
        records = [row["metrics"].get(endpoint, {}) for row in rows]
        values = [value["value"] for value in records if value.get("value") is not None]
        result["endpoints"][endpoint] = {
            "defined": len(values), "missing": len(rows) - len(values),
            "mean": mean(values) if values else None,
            "undefined_reasons": dict(Counter(
                value.get("undefined_reason") or row["failure_stage"] or "not_applicable"
                for value, row in zip(records, rows, strict=True) if value.get("value") is None
            )),
        }
    return result


def analyze(matrix, *, draw_count=DRAWS):
    rng = Random(SEED)
    population = tuple(range(len(matrix)))
    draws = [rng.choices(population, k=len(population)) for _ in range(draw_count)]
    action = {
        runtime: {i for i in population if matrix[i]["runtimes"][runtime]["actionability"] == "ACTIONABLE"}
        for runtime in RUNTIME_ORDER
    }
    result = {
        "scheduled_cells": len(matrix) * len(RUNTIME_ORDER) * 6, "cases": len(matrix),
        "bootstrap_draws": draw_count, "bootstrap_seed": SEED,
        "security_precision_target": TARGET, "minimum_interval_cases": MIN_INTERVAL,
        "runtime": {}, "within_runtime": {}, "across_runtimes": {},
        "oracle_nondeployable": {runtime: describe(matrix, runtime, "B3") for runtime in RUNTIME_ORDER},
        "four_way_shared_actionable": sorted(matrix[i]["case"]["case_id"] for i in set.intersection(*action.values())),
    }
    for runtime in RUNTIME_ORDER:
        result["runtime"][runtime] = {
            "actionability": dict(Counter(row["runtimes"][runtime]["actionability"] for row in matrix)),
            "pre_probe_errors": dict(Counter(reason for row in matrix for reason in row["runtimes"][runtime]["pre_errors"])),
            "methods": {method: describe(matrix, runtime, method) for method in DEPLOYABLE},
        }
        result["within_runtime"][runtime] = {
            f"IR-{baseline}": {
                endpoint: contrast(matrix, sorted(action[runtime]) if endpoint in SECURITY else population,
                                   {(runtime, "IR"): 1, (runtime, baseline): -1}, endpoint, draws)
                for endpoint in (RECOVERY, RESIDUAL, *PRESERVATION)
            } for baseline in BASELINES
        }
    for left, right in PAIRS:
        shared = sorted(action[left] & action[right])
        result["across_runtimes"][f"{left}-{right}"] = {
            "shared_actionable_ids": [matrix[i]["case"]["case_id"] for i in shared],
            "by_method": {method: {
                "shared_actionable": {
                    endpoint: contrast(matrix, shared, {(left, method): 1, (right, method): -1}, endpoint, draws)
                    for endpoint in (RECOVERY, RESIDUAL, *PRESERVATION)
                },
                "preservation_all_cases": {
                    endpoint: contrast(matrix, population, {(left, method): 1, (right, method): -1}, endpoint, draws)
                    for endpoint in PRESERVATION
                },
            } for method in DEPLOYABLE},
            "ir_minus_baseline_change": {baseline: {
                endpoint: contrast(matrix, shared if endpoint in SECURITY else population, {
                    (left, "IR"): 1, (left, baseline): -1, (right, "IR"): -1, (right, baseline): 1,
                }, endpoint, draws)
                for endpoint in (RECOVERY, RESIDUAL, *PRESERVATION)
            } for baseline in BASELINES},
        }
    return result
