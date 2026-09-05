"""Paired mask-block bootstrap and descriptive baseline tables, no new tests."""

from __future__ import annotations

from collections import Counter, defaultdict
from itertools import combinations
from random import Random
from statistics import mean, median, pstdev

from eval.final_baseline_metrics import FinalBaselineRow


def percentile(values: list[float], fraction: float) -> float | None:
    if not values:
        return None
    ordered = sorted(values)
    position = (len(ordered) - 1) * fraction
    lower = int(position)
    upper = min(lower + 1, len(ordered) - 1)
    return ordered[lower] + (ordered[upper] - ordered[lower]) * (position - lower)


def bootstrap_weights(protocol: dict) -> Counter:
    """Same draws for every group/method: never resample cells independently."""
    seeds = protocol["masking_seeds"]
    rng = Random(protocol["bootstrap_seed"])
    draws = Counter()
    for _ in range(protocol["bootstrap_resamples"]):
        selected = Counter(rng.choices(seeds, k=len(seeds)))
        draws[tuple(selected[s] for s in seeds)] += 1
    return draws


def summarize_values(samples: list[tuple[str, int, float | None]],
                     protocol: dict, draws: Counter) -> dict:
    """Macro over available scenarios, within-scenario weighted cell means."""
    seeds = protocol["masking_seeds"]
    blocks = defaultdict(lambda: defaultdict(list))
    for scenario, seed, value in samples:
        if value is not None:
            blocks[scenario][seed].append(value)
    totals = [[(sum(by_seed[s]), len(by_seed[s])) for s in seeds]
              for by_seed in blocks.values()]

    def estimate(weights):
        values = []
        for block in totals:
            n = sum(weight * count for weight, (_, count) in zip(weights, block))
            if n:
                values.append(sum(weight * total for weight, (total, _) in zip(weights, block)) / n)
        return mean(values) if values else None

    point = estimate([1] * len(seeds))
    bootstrap = []
    for weights, frequency in draws.items():
        value = estimate(weights)
        if value is not None:
            bootstrap.extend([value] * frequency)
    tail = (1 - protocol["confidence_level"]) / 2
    raw = [v for _, _, v in samples if v is not None]
    return {
        "mean": point,
        "ci": [percentile(bootstrap, tail), percentile(bootstrap, 1 - tail)],
        "valid_cell_count": len(raw), "scheduled_cell_count": len(samples),
        "available_scenario_count": len(blocks),
        "bootstrap_valid_replicates": len(bootstrap),
        "sum_of_cell_values": sum(raw) if raw else None,
    }


def summarize_group(rows: list[FinalBaselineRow], protocol: dict, draws: Counter) -> dict:
    keys = list(rows[0].metrics)
    metrics = {}
    for name in keys:
        stats = summarize_values([(r.scenario_id, r.masking_seed, r.metrics[name]) for r in rows], protocol, draws)
        counts = [r.rate_counts[name] for r in rows if name in r.rate_counts]
        n = sum(c.numerator for c in counts)
        d = sum(c.denominator for c in counts)
        stats.update(numerator=n if counts else None, denominator=d if counts else None,
                     pooled_ratio=n / d if d else None)
        metrics[name] = stats
    initially_failing = [r for r in rows if r.diagnostics.get("initial_security_failure")]
    runtime = [r.runtime_seconds for r in rows]
    return {
        "cells": len(rows), "successful": sum(r.status == "SUCCESS" for r in rows),
        "failed": sum(r.status != "SUCCESS" for r in rows),
        "oracle": rows[0].oracle if len({r.oracle for r in rows}) == 1 else None,
        "mean_realized_masking": mean([r.realized_masking for r in rows if r.realized_masking is not None]) if any(r.realized_masking is not None for r in rows) else None,
        "unique_visible_inputs": len({r.visible_input_sha256 for r in rows if r.visible_input_sha256}),
        "metrics": metrics,
        "restoration_given_initial_failure": {
            "numerator": sum(r.outcome == "RECOVERY_ACCEPTED" for r in initially_failing),
            "denominator": len(initially_failing),
        },
        "outcomes": dict(Counter(r.outcome for r in rows)),
        "runtime_seconds": {"mean": mean(runtime), "median": median(runtime),
                            "population_sd": pstdev(runtime), "min": min(runtime), "max": max(runtime)},
        "total_unnecessary_repairs": sum(r.metrics["unnecessary_repair_count"] or 0 for r in rows),
        "unnecessary_repairs_measured_cells": sum(r.metrics["unnecessary_repair_count"] is not None for r in rows),
    }


def aggregate_rows(rows: list[FinalBaselineRow], protocol: dict) -> dict:
    if not rows or len({r.cell_id for r in rows}) != len(rows):
        raise ValueError("rows must be nonempty with unique cell IDs")
    draws = bootstrap_weights(protocol)
    grouping = {
        "method": lambda r: r.method,
        "requested_loss": lambda r: str(r.requested_masking),
        "cad": lambda r: str(r.cad) if r.cad is not None else "controls",
        "method_requested_loss": lambda r: f"{r.method}|{r.requested_masking}",
        "method_cad": lambda r: f"{r.method}|{r.cad}" if r.cad is not None else f"{r.method}|controls",
        "scenario_method_requested_loss": lambda r: f"{r.scenario_id}|{r.method}|{r.requested_masking}",
        "cohort_method": lambda r: f"{'extension' if r.cad in (2, 3) else 'canonical'}|{r.method}",
    }
    result = {
        "statistical_plan": {
            "seed": protocol["bootstrap_seed"], "replicates": protocol["bootstrap_resamples"],
            "confidence_level": protocol["confidence_level"],
            "resampling_unit": "mask-seed block, all scenarios/losses/methods paired",
            "point_estimate": "equal-weight scenario macro mean; null cells omitted with coverage reported",
            "interval": "percentile; linearly interpolated empirical quantiles",
            "raw_counts": "numerator/denominator are pooled counts; pooled ratio need not equal macro mean",
            "caution": "Five seed blocks and duplicate masks; degenerate intervals are not certainty or task generalization. No significance tests.",
        },
        "planned_baseline_cells": protocol["experiment_size"]["baseline_cells"],
        "executed_cells": len(rows),
    }
    for name, key in grouping.items():
        groups = defaultdict(list)
        for row in rows:
            groups[key(row)].append(row)
        result[name] = {str(k): summarize_group(group, protocol, draws) for k, group in sorted(groups.items())}
    paired = {}
    methods = [m for m in protocol['methods'] if any(r.method == m for r in rows)]
    by_method = {m: {(r.scenario_id, r.requested_masking, r.masking_seed): r for r in rows if r.method == m} for m in methods}
    for left, right in combinations(methods, 2):
        summary = {}
        for metric in rows[0].metrics:
            samples = []
            for key in sorted(set(by_method[left]) & set(by_method[right])):
                a, b = by_method[left][key].metrics[metric], by_method[right][key].metrics[metric]
                samples.append((key[0], key[2], a - b if a is not None and b is not None else None))
            summary[metric] = summarize_values(samples, protocol, draws)
        paired[f"{left} minus {right}"] = summary
    result['paired_method_differences'] = paired
    return result
