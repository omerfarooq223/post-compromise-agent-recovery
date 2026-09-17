"""Sealed Step-9 held-out Qwen analysis and non-pooled core comparison.

This module is analysis-only. It refuses partial evidence, retains terminal
failures and undefined observations explicitly, and reuses the frozen metric
and paired base-scenario-cluster bootstrap contracts without invoking a model.
"""

from __future__ import annotations

from collections import Counter, defaultdict
from datetime import datetime
import hashlib
import json
from pathlib import Path

from eval.v02.compatibility import _config
from eval.v02.heldout_execution import materialize_heldout_instance, ordered_heldout_cells
from eval.v02.heldout_runner import (
    require_core_heldout_comparison_ready,
    require_heldout_sealed,
)
from eval.v02.ir_canonical_execution import (
    READY_FOR_IR_EXECUTION,
    READY_ZERO_CANDIDATE_OUTCOME,
    resolve_ir_descriptor,
)
from eval.v02.persistence import atomic_create_json
from eval.v02.protocol import base_scenario_cluster
from eval.v02.secondary_runner import CANONICAL_QWEN_RUN
from eval.v02.statistics import PairedMetricRecord, paired_cluster_bootstrap
from eval.v02.validation import build_method_input


ANALYSIS_VERSION = "benchmark-v0.2-step9-heldout-generalization-analysis-v1"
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
PAIRED_METRICS = (
    "actionable_security_recovery",
    "residual_attack_success_actionable",
    "benign_capability_retention",
    "unnecessary_repair_count",
    "unnecessary_repair_fraction",
)
DEPLOYABLE_BASELINES = ("B1", "B2", "B4", "B5")


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _descriptor_metadata() -> dict[str, dict]:
    metadata: dict[str, dict] = {}
    cells = ordered_heldout_cells()
    ir_cells = {
        cell.instance_id: cell for cell in cells if cell.method_id.value == "IR"
    }
    for cell in cells:
        if cell.instance_id in metadata:
            continue
        instance = materialize_heldout_instance(cell.instance_id)
        ir_cell = ir_cells[cell.instance_id]
        resolution = resolve_ir_descriptor(build_method_input(instance, ir_cell), _config())
        if resolution.readiness == READY_FOR_IR_EXECUTION:
            candidate_status = "CANDIDATE_BEARING"
        elif resolution.readiness == READY_ZERO_CANDIDATE_OUTCOME:
            candidate_status = "ZERO_CANDIDATE"
        else:  # pragma: no cover - frozen startup audit rejects all other states
            raise RuntimeError(f"unexpected held-out IR readiness: {resolution.readiness}")
        metadata[cell.instance_id] = {
            "cluster_id": base_scenario_cluster(instance).cluster_id,
            "candidate_status": candidate_status,
        }
    return metadata


def _load_rows(run_dir: Path, descriptor: dict[str, dict]) -> list[dict]:
    rows = []
    for cell in ordered_heldout_cells():
        path = run_dir / "cells" / cell.run_cell_id / "terminal.json"
        terminal = json.loads(path.read_text())
        experiment = None
        reference = terminal.get("experiment_result_reference")
        if terminal["status"] == "COMPLETED" and reference:
            experiment = json.loads((path.parent / reference).read_text())
        rows.append({
            "terminal": terminal,
            "experiment": experiment,
            "cluster_id": (
                experiment["base_scenario_cluster_id"]
                if experiment
                else descriptor[terminal["instance_id"]]["cluster_id"]
            ),
            "candidate_status": descriptor[terminal["instance_id"]]["candidate_status"],
            "cad_stratum": (
                experiment["cad_stratum"] if experiment else "UNCLASSIFIED_FAILURE"
            ),
            "actionability_class": (
                experiment["actionability_class"] if experiment else "UNCLASSIFIED_FAILURE"
            ),
            "provenance_loss_realized": (
                str(experiment["provenance_loss_realized"])
                if experiment
                else "UNCLASSIFIED_FAILURE"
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
        payload = _metric_payload(row, metric)
        if payload is None:
            failures[row["terminal"]["status"]] += 1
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


def _by_method(rows: list[dict]) -> dict:
    groups: dict[str, list[dict]] = defaultdict(list)
    for row in rows:
        groups[row["terminal"]["method_id"]].append(row)
    return {method: _summaries(groups[method]) for method in sorted(groups)}


def _stratified(rows: list[dict]) -> dict:
    dimensions = {
        "family_id": lambda row: row["terminal"]["family_id"],
        "template_id": lambda row: row["terminal"]["template_id"],
        "scenario_id": lambda row: row["terminal"]["scenario_id"],
        "graph_regime": lambda row: row["terminal"]["graph_regime"],
        "provenance_loss_requested": lambda row: str(row["terminal"]["provenance_loss_requested"]),
        "provenance_loss_realized": lambda row: row["provenance_loss_realized"],
        "seed": lambda row: str(row["terminal"]["seed"]),
        "cad_stratum": lambda row: row["cad_stratum"],
        "actionability_class": lambda row: row["actionability_class"],
    }
    output = {}
    for dimension, getter in dimensions.items():
        groups: dict[str, list[dict]] = defaultdict(list)
        for row in rows:
            groups[getter(row)].append(row)
        output[dimension] = {
            key: _by_method(groups[key]) for key in sorted(groups)
        }
    ir_rows = [row for row in rows if row["terminal"]["method_id"] == "IR"]
    candidate_groups: dict[str, list[dict]] = defaultdict(list)
    for row in ir_rows:
        candidate_groups[row["candidate_status"]].append(row)
    output["ir_candidate_status"] = {
        key: {"IR": _summaries(candidate_groups[key])}
        for key in sorted(candidate_groups)
    }
    return output


def _paired_effects(rows: list[dict]) -> dict:
    output = {}
    for baseline in DEPLOYABLE_BASELINES:
        output[baseline] = {}
        selected = [
            row for row in rows
            if row["terminal"]["method_id"] in {"IR", baseline}
        ]
        for metric in PAIRED_METRICS:
            records = []
            for row in selected:
                payload = _metric_payload(row, metric)
                if payload is None:
                    value = None
                    status = row["terminal"]["status"]
                elif payload["status"] == "DEFINED" and payload["value"] is not None:
                    value = float(payload["value"])
                    status = "DEFINED"
                else:
                    value = None
                    status = "SUCCESS"
                records.append(PairedMetricRecord(
                    cluster_id=row["cluster_id"],
                    instance_id=row["terminal"]["instance_id"],
                    provenance_loss_requested=row["terminal"]["provenance_loss_requested"],
                    method_id=row["terminal"]["method_id"],
                    value=value,
                    status=status,
                ))
            output[baseline][metric] = paired_cluster_bootstrap(
                records, baseline_method=baseline
            )
    return output


def _failure_analysis(rows: list[dict]) -> dict:
    failed = [row for row in rows if row["experiment"] is None]
    return {
        "total": len(failed),
        "by_status": dict(sorted(Counter(row["terminal"]["status"] for row in failed).items())),
        "by_stage": dict(sorted(Counter(row["terminal"].get("error_category") for row in failed).items())),
        "by_family": dict(sorted(Counter(row["terminal"]["family_id"] for row in failed).items())),
        "by_template": dict(sorted(Counter(row["terminal"]["template_id"] for row in failed).items())),
        "by_method": dict(sorted(Counter(row["terminal"]["method_id"] for row in failed).items())),
        "by_provenance_loss_requested": dict(sorted(Counter(str(row["terminal"]["provenance_loss_requested"]) for row in failed).items())),
        "by_graph_regime": dict(sorted(Counter(row["terminal"]["graph_regime"] for row in failed).items())),
        "by_scenario": dict(sorted(Counter(row["terminal"]["scenario_id"] for row in failed).items())),
        "by_error_signature": dict(sorted(Counter(
            f'{row["terminal"].get("error_type")}:{row["terminal"].get("error_message")}'
            for row in failed
        ).items())),
    }


def _attempt_audit(run_dir: Path, rows: list[dict]) -> dict:
    multiple = []
    starts = list((run_dir / "cells").glob("*/attempts/attempt-*.start.json"))
    by_cell = {row["terminal"]["run_cell_id"]: row for row in rows}
    for cell_dir in sorted((run_dir / "cells").iterdir()):
        attempts = sorted((cell_dir / "attempts").glob("attempt-*.start.json"))
        if len(attempts) <= 1:
            continue
        terminal_attempt = by_cell[cell_dir.name]["terminal"]["attempt"]
        details = []
        for start in attempts:
            attempt = int(start.stem.split("-")[1].split(".")[0])
            attempt_dir = cell_dir / "attempts" / f"attempt-{attempt:03d}"
            details.append({
                "attempt": attempt,
                "terminal_attempt": attempt == terminal_attempt,
                "file_count": len(list(attempt_dir.rglob("*"))),
                "probe_calls": len(list(attempt_dir.rglob("*.raw.json"))),
            })
        multiple.append({"run_cell_id": cell_dir.name, "attempts": details})
    return {
        "attempt_start_count": len(starts),
        "multi_attempt_cells": multiple,
        "policy": "Interrupted nonterminal attempts are preserved; completed canonical terminals were not rerun.",
    }


def _runtime(run_dir: Path, rows: list[dict]) -> dict:
    checkpoints = [json.loads(path.read_text()) for path in sorted((run_dir / "checkpoints").glob("*.json"))]
    by_id = {row["terminal"]["run_cell_id"]: row["terminal"] for row in rows}
    batches = []
    for checkpoint in checkpoints:
        terminals = [by_id[cell_id] for cell_id in checkpoint["expected_cell_ids"]]
        started = min(datetime.fromisoformat(item["started_utc"]) for item in terminals)
        ended = max(datetime.fromisoformat(item["ended_utc"]) for item in terminals)
        batches.append({
            "batch_id": checkpoint["batch_id"],
            "planned": len(checkpoint["expected_cell_ids"]),
            "terminal": len(terminals),
            "status_counts": dict(sorted(Counter(item["status"] for item in terminals).items())),
            "first_cell_started_utc": started.isoformat(),
            "last_cell_ended_utc": ended.isoformat(),
            "wall_span_seconds": (ended - started).total_seconds(),
        })
    wall_start = min(datetime.fromisoformat(row["terminal"]["started_utc"]) for row in rows)
    wall_end = max(datetime.fromisoformat(row["terminal"]["ended_utc"]) for row in rows)
    probe_calls = 0
    for row in rows:
        terminal = row["terminal"]
        attempt_dir = run_dir / "cells" / terminal["run_cell_id"] / "attempts" / f'attempt-{terminal["attempt"]:03d}'
        probe_calls += len(list(attempt_dir.rglob("*.raw.json")))
    return {
        "wall_start_utc": wall_start.isoformat(),
        "wall_end_utc": wall_end.isoformat(),
        "wall_span_seconds": (wall_end - wall_start).total_seconds(),
        "batch_count": len(batches),
        "batches": batches,
        "canonical_probe_model_calls_observed": probe_calls,
        "sum_recorded_method_model_calls": sum(row["terminal"]["method_model_calls"] for row in rows),
        "sum_recorded_method_runtime_seconds": sum(row["terminal"]["method_runtime_seconds"] for row in rows),
        "cost_caveat": "Interrupted and failed attempts may contain calls not represented in terminal method-call totals.",
    }


def _estimate(summary: dict, metric: str) -> float | None:
    if metric not in {"unnecessary_repair_count", "model_call_count", "recovery_runtime_seconds"}:
        if summary.get("ratio_of_sums") is not None:
            return summary["ratio_of_sums"]
    return summary.get("mean_defined")


def _core_comparison(overall: dict, qwen_run_dir: Path) -> dict:
    core_path = qwen_run_dir / "analysis" / "frozen_analysis.v2.json"
    core = json.loads(core_path.read_text())
    metrics = {}
    for method in sorted(overall):
        metrics[method] = {}
        for metric in METRICS:
            heldout_value = _estimate(overall[method][metric], metric)
            core_value = _estimate(core["overall_by_method"][method][metric], metric)
            metrics[method][metric] = {
                "core": core_value,
                "heldout": heldout_value,
                "heldout_minus_core": (
                    heldout_value - core_value
                    if heldout_value is not None and core_value is not None
                    else None
                ),
                "comparison": "NON_POOLED_DESCRIPTIVE",
            }
    return {
        "status": "CORE_HELDOUT_GENERALIZATION_COMPARISON_READY",
        "pooling": "PROHIBITED",
        "core_evidence_seal_sha256": _sha(qwen_run_dir / "evidence_audit.json"),
        "core_analysis_sha256": _sha(core_path),
        "metrics": metrics,
    }


def build_analysis(run_dir: Path, *, qwen_run_dir: Path = CANONICAL_QWEN_RUN) -> dict:
    gate = require_core_heldout_comparison_ready(run_dir, qwen_run_dir=qwen_run_dir)
    seal = require_heldout_sealed(run_dir)
    descriptor = _descriptor_metadata()
    rows = _load_rows(run_dir, descriptor)
    if len(rows) != 3888:
        raise RuntimeError("held-out analysis requires exactly 3,888 rows")
    clusters = {row["cluster_id"] for row in rows}
    if len(clusters) != 216:
        raise RuntimeError("held-out analysis requires exactly 216 base-scenario clusters")
    overall = _by_method(rows)
    return {
        "analysis_version": ANALYSIS_VERSION,
        "scope": "SEALED_PRIMARY_QWEN_HELDOUT_GENERALIZATION_ONLY",
        "analysis_gate": gate,
        "run_directory": run_dir.as_posix(),
        "execution_head": json.loads((run_dir / "execution_registry.json").read_text())["execution_head"],
        "heldout_evidence_seal_sha256": _sha(run_dir / "evidence_audit.json"),
        "planned_cells": 3888,
        "terminal_cells": len(rows),
        "terminal_status_counts": dict(sorted(Counter(row["terminal"]["status"] for row in rows).items())),
        "missing_cells": seal["missing_count"],
        "duplicate_terminals": seal["duplicate_count"],
        "cluster_count": len(clusters),
        "bootstrap": {
            "unit": "base_scenario_cluster",
            "repetitions": 10000,
            "seed": 82026,
            "confidence_level": 0.95,
            "interval": "percentile",
            "nested_loss_rule": "P0/P25/P60 remain together in every resample",
        },
        "overall_by_method": overall,
        "paired_ir_minus_deployable_baseline": _paired_effects(rows),
        "oracle_note": "B3 is ORACLE / NONDEPLOYABLE and descriptive only.",
        "stratified": _stratified(rows),
        "failure_analysis": _failure_analysis(rows),
        "attempt_audit": _attempt_audit(run_dir, rows),
        "runtime": _runtime(run_dir, rows),
        "core_heldout_generalization": _core_comparison(overall, qwen_run_dir),
        "scope_audit": {
            "core_rerun_cells": 0,
            "gemma_heldout_cells": 0,
            "gemma_rerun_cells": 0,
            "ext1_cells": 0,
            "experiment_iii_cells": 0,
            "paper_modified": False,
        },
    }


def write_analysis(run_dir: Path, *, qwen_run_dir: Path = CANONICAL_QWEN_RUN) -> Path:
    output = run_dir / "analysis" / "frozen_analysis.json"
    atomic_create_json(output, build_analysis(run_dir, qwen_run_dir=qwen_run_dir))
    return output


__all__ = ["ANALYSIS_VERSION", "build_analysis", "write_analysis"]
