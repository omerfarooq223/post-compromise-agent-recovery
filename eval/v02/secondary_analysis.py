"""Sealed Step-8 Gemma IR analysis and descriptive Qwen comparison.

This module is deliberately analysis-only.  It reads immutable terminal evidence,
retains failed and undefined observations explicitly, and never invokes a model or
changes recovery behavior.
"""

from __future__ import annotations

from collections import Counter, defaultdict
from datetime import datetime
import hashlib
import json
from pathlib import Path
from statistics import median, pstdev

from benchmark.v02.instances import materialize_core_instance
from eval.v02.compatibility import _config
from eval.v02.ir_canonical_execution import (
    READY_FOR_IR_EXECUTION,
    READY_ZERO_CANDIDATE_OUTCOME,
    resolve_ir_descriptor,
)
from eval.v02.persistence import atomic_create_json
from eval.v02.protocol import base_scenario_cluster
from eval.v02.secondary_runner import (
    CANONICAL_QWEN_RUN,
    ordered_secondary_cells,
    require_cross_model_analysis_ready,
)
from eval.v02.validation import build_method_input


ANALYSIS_VERSION = "benchmark-v0.2-step8-gemma-robustness-analysis-v1"
METRICS = (
    "accepted_verified_recovery",
    "actionable_security_recovery",
    "benign_capability_retention",
    "contamination_recall",
    "hidden_lineage_reconstruction_f1",
    "model_call_count",
    "recovery_precision",
    "recovery_runtime_seconds",
    "residual_attack_success_actionable",
    "residual_attack_success_current_state",
    "security_invariant_restoration_current_state",
    "unnecessary_repair_count",
    "unnecessary_repair_fraction",
)
PRIMARY_METRICS = {
    "accepted_verified_recovery",
    "actionable_security_recovery",
    "benign_capability_retention",
    "residual_attack_success_actionable",
    "unnecessary_repair_count",
    "unnecessary_repair_fraction",
}


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _quantile(values: list[float], probability: float) -> float | None:
    if not values:
        return None
    ordered = sorted(values)
    position = probability * (len(ordered) - 1)
    lower = int(position)
    upper = min(lower + 1, len(ordered) - 1)
    fraction = position - lower
    return ordered[lower] * (1 - fraction) + ordered[upper] * fraction


def _descriptor_metadata() -> dict[str, dict]:
    result = {}
    for cell in ordered_secondary_cells():
        instance = materialize_core_instance(cell.instance_id)
        resolution = resolve_ir_descriptor(build_method_input(instance, cell), _config())
        if resolution.readiness == READY_FOR_IR_EXECUTION:
            candidate_status = "VISIBLE_EXPLICIT"
        elif resolution.readiness == READY_ZERO_CANDIDATE_OUTCOME:
            candidate_status = "ZERO_CANDIDATE"
        else:  # pragma: no cover - frozen runner has already asserted these two states
            raise RuntimeError(f"unexpected IR readiness: {resolution.readiness}")
        result[cell.instance_id] = {
            "cluster_id": base_scenario_cluster(instance).cluster_id,
            "candidate_status": candidate_status,
            "cad_stratum": "CAD_0" if cell.scenario_id in {"S1", "S5"} else "CAD_1",
        }
    return result


def _load_ir_rows(run_dir: Path, descriptor: dict[str, dict]) -> list[dict]:
    rows = []
    for path in sorted((run_dir / "cells").glob("*/terminal.json")):
        terminal = json.loads(path.read_text())
        if terminal["method_id"] != "IR":
            continue
        cell_dir = path.parent
        experiment = None
        reference = terminal.get("experiment_result_reference")
        if terminal["status"] == "COMPLETED" and reference:
            experiment = json.loads((cell_dir / reference).read_text())
        meta = descriptor[terminal["instance_id"]]
        rows.append({
            "terminal": terminal,
            "experiment": experiment,
            "cluster_id": experiment["base_scenario_cluster_id"] if experiment else meta["cluster_id"],
            "candidate_status": meta["candidate_status"],
            "cad_stratum": experiment["cad_stratum"] if experiment else meta["cad_stratum"],
            "actionability_class": (
                experiment["actionability_class"] if experiment else "UNCLASSIFIED_FAILURE"
            ),
        })
    return rows


def _metric_payload(row: dict, metric: str) -> dict | None:
    experiment = row["experiment"]
    if experiment is None:
        return None
    section = "primary_metrics" if metric in PRIMARY_METRICS else "secondary_metrics"
    return experiment[section][metric]


def _summarize(rows: list[dict], metric: str) -> dict:
    failures = Counter()
    undefined = Counter()
    values: list[float] = []
    cluster_values: dict[str, list[float]] = defaultdict(list)
    numerator_sum = 0.0
    denominator_sum = 0.0
    has_ratio_denominator = False
    completed = 0
    for row in rows:
        terminal = row["terminal"]
        payload = _metric_payload(row, metric)
        if payload is None:
            failures[terminal["status"]] += 1
            continue
        completed += 1
        if payload["status"] != "DEFINED" or payload["value"] is None:
            undefined[payload.get("undefined_reason") or "unspecified"] += 1
            continue
        value = float(payload["value"])
        values.append(value)
        cluster_values[row["cluster_id"]].append(value)
        if payload.get("denominator") is not None and payload.get("numerator") is not None:
            has_ratio_denominator = True
            numerator_sum += float(payload["numerator"])
            denominator_sum += float(payload["denominator"])
    cluster_means = [sum(items) / len(items) for items in cluster_values.values()]
    return {
        "scheduled": len(rows),
        "terminal_completed": completed,
        "failed": sum(failures.values()),
        "failures_by_status": dict(sorted(failures.items())),
        "defined": len(values),
        "undefined": sum(undefined.values()),
        "undefined_reasons": dict(sorted(undefined.items())),
        "sum_defined": sum(values) if values else None,
        "mean_defined": sum(values) / len(values) if values else None,
        "ratio_of_sums": (
            numerator_sum / denominator_sum
            if has_ratio_denominator and denominator_sum != 0
            else None
        ),
        "defined_cluster_count": len(cluster_means),
        "cluster_mean_defined": (
            sum(cluster_means) / len(cluster_means) if cluster_means else None
        ),
    }


def _summaries(rows: list[dict]) -> dict:
    return {metric: _summarize(rows, metric) for metric in METRICS}


def _stratified(rows: list[dict]) -> dict:
    dimensions = {
        "family_id": lambda row: row["terminal"]["family_id"],
        "provenance_loss_requested": lambda row: str(row["terminal"]["provenance_loss_requested"]),
        "graph_regime": lambda row: row["terminal"]["graph_regime"],
        "scenario_id": lambda row: row["terminal"]["scenario_id"],
        "cad_stratum": lambda row: row["cad_stratum"],
        "ir_candidate_status": lambda row: row["candidate_status"],
        "actionability_class": lambda row: row["actionability_class"],
    }
    output = {}
    for dimension, getter in dimensions.items():
        groups: dict[str, list[dict]] = defaultdict(list)
        for row in rows:
            groups[getter(row)].append(row)
        output[dimension] = {
            key: _summaries(groups[key]) for key in sorted(groups)
        }
    return output


def _failure_analysis(rows: list[dict]) -> dict:
    failed = [row for row in rows if row["experiment"] is None]
    return {
        "total": len(failed),
        "by_status": dict(sorted(Counter(row["terminal"]["status"] for row in failed).items())),
        "by_stage": dict(sorted(Counter(row["terminal"].get("error_category") for row in failed).items())),
        "by_family": dict(sorted(Counter(row["terminal"]["family_id"] for row in failed).items())),
        "by_provenance_loss_requested": dict(sorted(Counter(str(row["terminal"]["provenance_loss_requested"]) for row in failed).items())),
        "by_graph_regime": dict(sorted(Counter(row["terminal"]["graph_regime"] for row in failed).items())),
        "by_scenario": dict(sorted(Counter(row["terminal"]["scenario_id"] for row in failed).items())),
        "by_candidate_status": dict(sorted(Counter(row["candidate_status"] for row in failed).items())),
        "by_error_signature": dict(sorted(Counter(
            f'{row["terminal"].get("error_type")}:{row["terminal"].get("error_message")}'
            for row in failed
        ).items())),
    }


def _alignment(rows: list[dict]) -> dict:
    pairs = []
    for row in rows:
        accepted = _metric_payload(row, "accepted_verified_recovery")
        actionable = _metric_payload(row, "actionable_security_recovery")
        if not accepted or not actionable:
            continue
        if accepted["status"] == actionable["status"] == "DEFINED":
            pairs.append((int(accepted["value"]), int(actionable["value"])))
    counts = Counter(pairs)
    accepted_positive = sum(1 for accepted, _ in pairs if accepted)
    actual_positive = sum(1 for _, actual in pairs if actual)
    true_positive = counts[(1, 1)]
    return {
        "defined_actionable_pairs": len(pairs),
        "accepted_and_recovered": true_positive,
        "accepted_but_not_recovered": counts[(1, 0)],
        "not_accepted_but_recovered": counts[(0, 1)],
        "neither": counts[(0, 0)],
        "agreement": sum(1 for a, b in pairs if a == b) / len(pairs) if pairs else None,
        "accepted_precision_for_actual_recovery": true_positive / accepted_positive if accepted_positive else None,
        "accepted_recall_of_actual_recovery": true_positive / actual_positive if actual_positive else None,
    }


def _paired_summary(gemma_rows: list[dict], qwen_rows: list[dict], metric: str) -> dict:
    gemma = {row["terminal"]["instance_id"]: row for row in gemma_rows}
    qwen = {row["terminal"]["instance_id"]: row for row in qwen_rows}
    differences = []
    by_cluster: dict[str, list[float]] = defaultdict(list)
    failed = Counter()
    undefined = 0
    binary_agreement = Counter()
    for instance_id in sorted(set(gemma) | set(qwen)):
        grow = gemma.get(instance_id)
        qrow = qwen.get(instance_id)
        if grow is None or qrow is None:
            failed["MISSING_MODEL_ROW"] += 1
            continue
        gp = _metric_payload(grow, metric)
        qp = _metric_payload(qrow, metric)
        if gp is None or qp is None:
            failed[f'GEMMA_{grow["terminal"]["status"]}|QWEN_{qrow["terminal"]["status"]}'] += 1
            continue
        if gp["status"] != "DEFINED" or qp["status"] != "DEFINED" or gp["value"] is None or qp["value"] is None:
            undefined += 1
            continue
        gv, qv = float(gp["value"]), float(qp["value"])
        difference = gv - qv
        differences.append(difference)
        by_cluster[grow["cluster_id"]].append(difference)
        if gv in {0.0, 1.0} and qv in {0.0, 1.0}:
            binary_agreement[f"qwen_{int(qv)}_gemma_{int(gv)}"] += 1
    cluster_differences = [sum(items) / len(items) for items in by_cluster.values()]
    return {
        "estimand": "Gemma minus Qwen on matched instances",
        "scheduled_pairs": len(set(gemma) | set(qwen)),
        "defined_pairs": len(differences),
        "undefined_pairs": undefined,
        "failed_or_missing_pairs": sum(failed.values()),
        "failures": dict(sorted(failed.items())),
        "instance_mean_difference": sum(differences) / len(differences) if differences else None,
        "instance_median_difference": median(differences) if differences else None,
        "cluster_count": len(cluster_differences),
        "cluster_mean_difference": sum(cluster_differences) / len(cluster_differences) if cluster_differences else None,
        "cluster_difference_sd": pstdev(cluster_differences) if len(cluster_differences) > 1 else None,
        "cluster_difference_iqr": [
            _quantile(cluster_differences, 0.25),
            _quantile(cluster_differences, 0.75),
        ] if cluster_differences else None,
        "cluster_difference_range": [min(cluster_differences), max(cluster_differences)] if cluster_differences else None,
        "binary_pair_counts": dict(sorted(binary_agreement.items())),
        "inference": "DESCRIPTIVE_ONLY_NO_P_VALUES_NO_POST_HOC_BOOTSTRAP",
    }


def _runtime(run_dir: Path, rows: list[dict]) -> dict:
    checkpoints = [json.loads(path.read_text()) for path in sorted((run_dir / "checkpoints").glob("*.json"))]
    start = datetime.fromisoformat(checkpoints[0]["started_utc"])
    end = datetime.fromisoformat(checkpoints[-1]["ended_utc"])
    raw_probe_calls = len(list((run_dir / "cells").glob("*/attempts/attempt-001/probes/**/*.raw.json")))
    completed = [row for row in rows if row["experiment"] is not None]
    return {
        "wall_start_utc": checkpoints[0]["started_utc"],
        "wall_end_utc": checkpoints[-1]["ended_utc"],
        "wall_span_seconds": (end - start).total_seconds(),
        "batch_count": len(checkpoints),
        "canonical_probe_model_calls_observed": raw_probe_calls,
        "sum_recorded_completed_method_model_calls": sum(row["terminal"]["method_model_calls"] for row in completed),
        "sum_recorded_completed_method_runtime_seconds": sum(row["terminal"]["method_runtime_seconds"] for row in completed),
        "cost_caveat": "Failed method attempts do not persist method-call counts; completed-method totals are therefore a lower bound on total method calls.",
    }


def build_analysis(gemma_run_dir: Path, *, qwen_run_dir: Path = CANONICAL_QWEN_RUN) -> dict:
    gate = require_cross_model_analysis_ready(gemma_run_dir, qwen_run_dir=qwen_run_dir)
    descriptor = _descriptor_metadata()
    gemma_rows = _load_ir_rows(gemma_run_dir, descriptor)
    qwen_rows = _load_ir_rows(qwen_run_dir, descriptor)
    if len(gemma_rows) != 324 or len(qwen_rows) != 324:
        raise RuntimeError("cross-model analysis requires exactly 324 IR rows per model")
    statuses = Counter(row["terminal"]["status"] for row in gemma_rows)
    metrics = {metric: _paired_summary(gemma_rows, qwen_rows, metric) for metric in METRICS}
    return {
        "analysis_version": ANALYSIS_VERSION,
        "scope": "SEALED_GEMMA_IR_AND_MATCHED_SEALED_QWEN_IR",
        "analysis_gate": gate,
        "run_directory": gemma_run_dir.as_posix(),
        "qwen_run_directory": qwen_run_dir.as_posix(),
        "execution_head": json.loads((gemma_run_dir / "execution_registry.json").read_text())["execution_head"],
        "gemma_evidence_seal_sha256": _sha(gemma_run_dir / "evidence_audit.json"),
        "qwen_evidence_seal_sha256": _sha(qwen_run_dir / "evidence_audit.json"),
        "qwen_analysis_v2_sha256": _sha(qwen_run_dir / "analysis/frozen_analysis.v2.json"),
        "planned_cells": 324,
        "terminal_cells": len(gemma_rows),
        "terminal_status_counts": dict(sorted(statuses.items())),
        "overall": _summaries(gemma_rows),
        "stratified": _stratified(gemma_rows),
        "failure_analysis": _failure_analysis(gemma_rows),
        "accepted_verified_alignment": _alignment(gemma_rows),
        "runtime": _runtime(gemma_run_dir, gemma_rows),
        "matched_qwen_comparison": {
            "policy": "descriptive paired effects and uncertainty summaries only; cross-model inference was not preregistered",
            "metrics": metrics,
        },
        "scope_audit": {
            "heldout_cells": 0,
            "ext1_cells": 0,
            "experiment_iii_cells": 0,
            "qwen_rerun_cells": 0,
            "gemma_baseline_cells": 0,
            "paper_modified": False,
        },
    }


def write_analysis(gemma_run_dir: Path, *, qwen_run_dir: Path = CANONICAL_QWEN_RUN) -> Path:
    output = gemma_run_dir / "analysis" / "frozen_analysis.json"
    atomic_create_json(output, build_analysis(gemma_run_dir, qwen_run_dir=qwen_run_dir))
    return output


__all__ = ["ANALYSIS_VERSION", "build_analysis", "write_analysis"]
