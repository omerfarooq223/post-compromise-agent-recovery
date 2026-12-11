"""Frozen, paired analysis of the Study 2 terminal ledger."""
from __future__ import annotations

from collections import Counter, defaultdict
from random import Random
from statistics import mean

from eval.study2.development import POLICY

RECOVERY = "actionable_security_recovery"
RETENTION = "benign_capability_retention"
REPAIR = "unnecessary_repair_fraction"
METRICS = (RECOVERY, RETENTION, REPAIR, "unnecessary_repair_count", "residual_attack_success_actionable")
SI, SF, EI, EF, SB = "sparse/IR", f"sparse/{POLICY}", "enriched/IR", f"enriched/{POLICY}", "sparse/B1"
CONTRASTS = {
    "sparse_policy": {SF: 1, SI: -1}, "enriched_policy": {EF: 1, EI: -1},
    "evidence_under_ir": {EI: 1, SI: -1}, "evidence_under_fallback": {EF: 1, SF: -1},
    "interaction": {EF: 1, EI: -1, SF: -1, SI: 1},
    "sparse_fallback_vs_b1": {SF: 1, SB: -1}, "sparse_ir_vs_b1": {SI: 1, SB: -1},
}
BOOTSTRAP_SEED = 207231
BOOTSTRAP_DRAWS = 10_000


def metric(row, name):
    return row["metrics"].get(name, {}).get("value")


def percentile(values, fraction):
    pos = (len(values) - 1) * fraction
    lower = int(pos)
    return values[lower] + (values[min(lower + 1, len(values) - 1)] - values[lower]) * (pos - lower)


def contrast(matrix, population, coefficients, name, draws):
    values = {}
    counts = Counter()
    bounds = []
    for index in population:
        data = matrix[index]
        observations = {cell: metric(data["cells"][cell], name) for cell in coefficients}
        if all(value is not None for value in observations.values()):
            values[index] = sum(coef * observations[cell] for cell, coef in coefficients.items())
            counts[data["shape"]] += 1
        eligible = (
            (name == RECOVERY and data["pre_actionable"] is True)
            or (name == RETENTION and data["pre_benign_eligible"])
            or name == REPAIR
        )
        if eligible:
            observed = sum(coef * observations[cell] for cell, coef in coefficients.items()
                           if observations[cell] is not None)
            missing = [coef for cell, coef in coefficients.items() if observations[cell] is None]
            bounds.append((observed + sum(min(0, coef) for coef in missing),
                           observed + sum(max(0, coef) for coef in missing)))
    interval = None
    undefined_draws = None
    reason = "no matched observations"
    if values and draws:
        reason = "fewer than two informative clusters in a represented stratum"
        if min(counts.values()) >= 2:
            estimates = []
            for sample in draws:
                sampled = [values[i] for i in sample if i in values]
                if sampled:
                    estimates.append(mean(sampled))
            undefined_draws = len(draws) - len(estimates)
            reason = "more than 5% undefined bootstrap draws"
            if undefined_draws <= 0.05 * len(draws):
                estimates.sort()
                interval = [percentile(estimates, 0.025), percentile(estimates, 0.975)]
                reason = None
    if not draws and values:
        reason = "descriptive contrast"
    return {
        "difference": mean(values.values()) if values else None, "ci95": interval, "ci_reason": reason,
        "scheduled_clusters": len(population), "matched_clusters": len(values),
        "scheduled_by_stratum": dict(Counter(matrix[i]["shape"] for i in population)),
        "matched_by_stratum": dict(counts), "undefined_draws": undefined_draws,
        "bounds": [mean(column) for column in zip(*bounds)] if bounds else None,
        "bounds_clusters": len(bounds),
    }


def analyze(matrix, *, draw_count=BOOTSTRAP_DRAWS):
    strata = defaultdict(list)
    for index, row in enumerate(matrix):
        strata[row["shape"]].append(index)
    rng = Random(BOOTSTRAP_SEED)
    draws = [tuple(i for block in strata.values() for i in rng.choices(block, k=len(block)))
             for _ in range(draw_count)]
    populations = {
        "all": list(range(len(matrix))),
        "sparse_zero": [i for i, data in enumerate(matrix) if data["sparse_zero"] is True],
        "sparse_nominated": [i for i, data in enumerate(matrix) if data["sparse_zero"] is False],
        "sparse_zero_carryover_restricted_value": [
            i for i, data in enumerate(matrix)
            if data["sparse_zero"] is True and data["carryover"] and data["pre_restricted_failure"]
        ],
        **{f"shape_{name}": indices for name, indices in strata.items()},
    }
    availability = {}
    for cell in (SI, SF, EI, EF, SB):
        rows = [data["cells"][cell] for data in matrix]
        known = [data["cells"][cell] for data in matrix if data["pre_actionable"] is True]
        availability[cell] = {
            "terminal": dict(Counter(row["status"] for row in rows)),
            "failure_stages": dict(Counter(row["failure_stage"] for row in rows if row.get("failure_stage"))),
            "pipeline_dispositions": dict(Counter(row["disposition"] for row in rows if row.get("disposition"))),
            "probe_errors": dict(Counter(reason for row in rows for reason in row.get("post_probe_errors", []))),
            "pre_actionable": len(known),
            "documented_successes": sum(metric(row, RECOVERY) == 1 for row in known),
            "unresolved_actionable": sum(metric(row, RECOVERY) is None for row in known),
            "defined": {name: sum(metric(row, name) is not None for row in rows) for name in METRICS},
            "undefined_reasons": {name: dict(Counter(
                row["metrics"].get(name, {}).get("undefined_reason") or row.get("failure_stage") or "unavailable"
                for row in rows if metric(row, name) is None
            )) for name in METRICS},
        }
    return {
        "clusters": len(matrix), "bootstrap_seed": BOOTSTRAP_SEED, "bootstrap_draws": draw_count,
        "pre_actionability": dict(Counter(str(data["pre_actionable"]) for data in matrix)),
        "pre_failure_reasons_by_stratum": {shape: dict(Counter(
            reason for i in indexes for reason in matrix[i]["pre_failure_reasons"]
        )) for shape, indexes in strata.items()},
        "nomination_transitions": dict(Counter(
            f"{data['sparse_zero']}/{data['enriched_zero']}" for data in matrix
        )), "availability": availability,
        "contrasts": {
            name: {endpoint: {
                key: contrast(matrix, cases, coeff, endpoint, draws if name in {"all", "sparse_zero", "sparse_nominated"} else ())
                for key, coeff in CONTRASTS.items()
            } for endpoint in METRICS} for name, cases in populations.items()
        },
    }
