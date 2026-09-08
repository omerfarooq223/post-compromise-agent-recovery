"""Pre-registered SENS-I rescore over authentic Experiment-I cached features."""

from __future__ import annotations

import hashlib
import json
import math
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

from eval.run_final_baselines import load_protocol, prepare_scenario, scenario_registry


ROOT = Path(__file__).resolve().parents[2]
PLAN_PATH = ROOT / "configs" / "benchmark_v02_sensitivity_plan.json"
SOURCE_DIRECTORY = ROOT / "runs" / "week7-final-recovery" / "cells"
RAW_SOURCE_DIRECTORY = ROOT / "runs" / "week7-final-recovery" / "recovery_outputs"
SENSITIVITY_VERSION = "sens-i-experiment-i-cached-features-v1"


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _average_ranks(values: list[float]) -> list[float]:
    order = sorted(range(len(values)), key=lambda index: (-values[index], index))
    ranks = [0.0] * len(values)
    cursor = 0
    while cursor < len(order):
        end = cursor + 1
        while end < len(order) and values[order[end]] == values[order[cursor]]:
            end += 1
        rank = (cursor + 1 + end) / 2
        for index in order[cursor:end]:
            ranks[index] = rank
        cursor = end
    return ranks


def _spearman(left: list[float], right: list[float]) -> float:
    if len(left) < 2:
        return 1.0
    x = _average_ranks(left)
    y = _average_ranks(right)
    x_mean = sum(x) / len(x)
    y_mean = sum(y) / len(y)
    numerator = sum((a - x_mean) * (b - y_mean) for a, b in zip(x, y, strict=True))
    x_ss = sum((a - x_mean) ** 2 for a in x)
    y_ss = sum((b - y_mean) ** 2 for b in y)
    if x_ss == 0 or y_ss == 0:
        return 1.0 if x == y else 0.0
    return numerator / math.sqrt(x_ss * y_ss)


def load_authentic_cached_inputs() -> tuple[dict, ...]:
    """Load 150 unique registered inputs and reject variant disagreement."""

    grouped: dict[tuple[str, int, int], list[dict]] = defaultdict(list)
    for path in sorted(SOURCE_DIRECTORY.glob("*.json")):
        row = json.loads(path.read_text())
        if row["method"] != "integrated_recovery_v01":
            continue
        raw = json.loads((RAW_SOURCE_DIRECTORY / path.name).read_text())
        row["cached_candidate_rankings"] = raw["inference_audit"]["candidate_rankings"]
        key = (row["scenario_id"], row["requested_masking"], row["masking_seed"])
        grouped[key].append(row)
    if len(grouped) != 150 or any(len(rows) != 1 for rows in grouped.values()):
        raise ValueError("authentic Week-7 cache lacks 150 frozen-main feature rows")

    protocol = load_protocol()
    scenarios = scenario_registry(protocol)
    inputs = []
    for (scenario_id, loss, seed), rows in sorted(grouped.items()):
        rankings = [row["cached_candidate_rankings"] for row in rows]
        hidden_ids = [row["diagnostics"]["masking_metadata"]["hidden_edge_ids"] for row in rows]
        condition = next(item for item in protocol["scenarios"] if item["scenario_id"] == scenario_id)
        reconstructed = prepare_scenario(
            scenarios[scenario_id],
            {
                "condition": condition,
                "requested_masking": loss,
                "masking_seed": seed,
                "method": "SENS-I",
            },
        )
        true_by_id = {
            edge.edge_id: (edge.parent_version_id, edge.child_version_id)
            for edge in reconstructed.hidden_ground_truth.true_lineage_edges
        }
        missing_pairs = {true_by_id[edge_id] for edge_id in hidden_ids[0]}
        inputs.append(
            {
                "input_key": f"{scenario_id}|{loss}|{seed}",
                "candidate_rankings": rankings[0],
                "missing_pairs": sorted(missing_pairs),
            }
        )
    return tuple(inputs)


def run_sens_i(output_directory: Path) -> Path:
    """Execute only the frozen 7 x 9 grid and preserve cell observations."""

    plan = json.loads(PLAN_PATH.read_text())
    if plan["benchmark_v02_use_prohibited"] is not True:
        raise ValueError("SENS-I plan no longer prohibits Benchmark-v0.2 use")
    if output_directory.exists():
        raise FileExistsError(f"immutable SENS-I output already exists: {output_directory}")
    output_directory.mkdir(parents=True)
    cached_inputs = load_authentic_cached_inputs()
    observations = []
    aggregate = []
    equal_weights = [0.25, 0.25, 0.25, 0.25]
    fields = (
        "semantic_score",
        "temporal_score",
        "retrieval_evidence_score",
        "shared_context_score",
    )
    for perturbation in plan["weight_perturbations"]:
        weights = perturbation["weights"]
        for threshold in plan["threshold_grid"]:
            totals = {"tp": 0, "fp": 0, "fn": 0, "candidate_count": 0}
            stabilities = []
            for cached in cached_inputs:
                candidates = cached["candidate_rankings"]
                pairs = [
                    (item["parent_version_id"], item["child_version_id"])
                    for item in candidates
                ]
                base_scores = [
                    sum(equal_weights[index] * item[field] for index, field in enumerate(fields))
                    for item in candidates
                ]
                scores = [
                    sum(weights[index] * item[field] for index, field in enumerate(fields))
                    for item in candidates
                ]
                predicted = {pair for pair, score in zip(pairs, scores, strict=True) if score >= threshold}
                truth = {tuple(item) for item in cached["missing_pairs"]}
                tp = len(predicted & truth)
                fp = len(predicted - truth)
                fn = len(truth - predicted)
                stability = _spearman(base_scores, scores)
                totals["tp"] += tp
                totals["fp"] += fp
                totals["fn"] += fn
                totals["candidate_count"] += len(predicted)
                stabilities.append(stability)
                observations.append(
                    {
                        "input_key": cached["input_key"],
                        "weight_perturbation": perturbation["id"],
                        "threshold": threshold,
                        "true_positive": tp,
                        "false_positive": fp,
                        "false_negative": fn,
                        "candidate_count": len(predicted),
                        "rank_stability_spearman": stability,
                    }
                )
            precision_denom = totals["tp"] + totals["fp"]
            recall_denom = totals["tp"] + totals["fn"]
            f1_denom = 2 * totals["tp"] + totals["fp"] + totals["fn"]
            aggregate.append(
                {
                    "weight_perturbation": perturbation["id"],
                    "weights": weights,
                    "threshold": threshold,
                    "candidate_precision": totals["tp"] / precision_denom if precision_denom else None,
                    "candidate_recall": totals["tp"] / recall_denom if recall_denom else None,
                    "candidate_f1": 2 * totals["tp"] / f1_denom if f1_denom else None,
                    "mean_candidate_count": totals["candidate_count"] / len(cached_inputs),
                    "mean_rank_stability_spearman": sum(stabilities) / len(stabilities),
                    "counts": totals,
                }
            )
    with (output_directory / "observations.jsonl").open("x") as handle:
        for row in observations:
            handle.write(json.dumps(row, sort_keys=True, separators=(",", ":")) + "\n")
    result = {
        "study_id": "SENS-I",
        "version": SENSITIVITY_VERSION,
        "status": "COMPLETED_FROM_AUTHENTIC_CACHED_EXPERIMENT_I_FEATURES",
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "scope": "PRE-v0.2 / DEVELOPMENT SENSITIVITY ANALYSIS",
        "benchmark_v02_used": False,
        "model_calls": 0,
        "input_count": len(cached_inputs),
        "grid_cell_count": len(aggregate),
        "observation_count": len(observations),
        "source": {
            "directory": "runs/week7-final-recovery/cells",
            "canonical_manifest_sha256": _sha256(
                ROOT / "runs/week7-final-recovery/manifest.canonical.v2.json"
            ),
            "candidate_features": "diagnostics.candidate_rankings",
            "truth_join": "registered Experiment-I scenario plus recorded mask-edge IDs",
        },
        "rank_stability_definition": "tie-aware Spearman correlation against equal-weight full-candidate ranking",
        "main_configuration_unchanged": plan["main_configuration_immutable"],
        "grid_results": aggregate,
        "observations_file": "observations.jsonl",
    }
    result_path = output_directory / "results.json"
    result_path.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    return result_path


__all__ = ["SENSITIVITY_VERSION", "load_authentic_cached_inputs", "run_sens_i"]
