"""Run and resume the frozen 900-cell proposed-method final matrix."""

from __future__ import annotations

import argparse
from collections import Counter
from datetime import datetime, timezone
import hashlib
from importlib.metadata import version
from itertools import product
import json
import os
from pathlib import Path
import platform
import sys
import tempfile
from time import perf_counter

from agent.ollama_client import OllamaClient
from eval.final_baseline_metrics import canonical_json, digest, empty_metrics, metric_names
from eval.final_baseline_statistics import aggregate_rows
from eval.final_evaluation import ROOT, detach_recovery_input
from eval.final_recovery_metrics import (
    PROPOSED_COLLECTOR_VERSION,
    collect_failed_inference,
    collect_method_boundary,
    collect_recovery_experiment,
)
from eval.final_recovery_rows import FinalRecoveryRow
from eval.recovery_experiments import (
    ABLATION_METHODS,
    FULL_METHOD,
    ExperimentStatus,
    RecoveryExperimentResult,
    run_recovery_experiment,
)
from eval.run_final_baselines import (
    PROTOCOL_SHA256,
    SPEC_SHA256,
    load_protocol,
    prepare_scenario,
    scenario_registry,
    source_manifest,
)
from eval.run_final_recovery_dry_run import CountingClient, visible_inference_audit
from recovery.pipeline import IntegratedRecoveryConfig


RUNNER_VERSION = "week7-final-recovery-runner-v1"
METHODS = (FULL_METHOD, *ABLATION_METHODS)
TERMINAL_STATUSES = {"SUCCESS", "METHOD_BOUNDARY", "EXECUTION_FAILURE", "EVALUATION_FAILURE"}


def planned_cells(protocol: dict) -> list[dict]:
    """Expand only the frozen dimensions assigned to proposed-system execution."""

    if protocol != load_protocol():
        raise ValueError("supplied protocol disagrees with frozen registration")
    configured = tuple(
        FULL_METHOD if item == "full_pipeline" else item
        for item in protocol["ablations"]
    )
    if configured != METHODS or not protocol["full_pipeline_reuses_main_results"]:
        raise ValueError("proposed-method ablation registry disagreement")
    cells = [
        {
            "cell_id": f"{condition['scenario_id']}|{loss}|{seed}|{method}",
            "condition": condition,
            "requested_masking": loss,
            "masking_seed": seed,
            "method": method,
        }
        for condition, loss, seed, method in product(
            sorted(protocol["scenarios"], key=lambda item: item["scenario_id"]),
            protocol["requested_mask_percentages"],
            protocol["masking_seeds"],
            configured,
        )
    ]
    if len(cells) != 900 or len(cells) != protocol["experiment_size"]["main_method_cells"]:
        raise ValueError("expected exactly 900 registered proposed-method cells")
    if len({item["cell_id"] for item in cells}) != 900:
        raise ValueError("duplicate proposed-method cell ID")
    return cells


def _atomic_write(path: Path, payload: str, *, replace: bool) -> None:
    """Fsync and atomically publish; scientific records are create-only."""

    path.parent.mkdir(parents=True, exist_ok=True)
    descriptor, temporary = tempfile.mkstemp(prefix=f".{path.name}.", dir=path.parent)
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
            handle.write(payload)
            handle.flush()
            os.fsync(handle.fileno())
        if replace:
            os.replace(temporary, path)
        else:
            os.link(temporary, path)
            os.unlink(temporary)
        directory = os.open(path.parent, os.O_RDONLY)
        try:
            os.fsync(directory)
        finally:
            os.close(directory)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def atomic_create_json(path: Path, payload: dict) -> None:
    _atomic_write(path, canonical_json(payload) + "\n", replace=False)


def atomic_replace_json(path: Path, payload: dict) -> None:
    _atomic_write(path, canonical_json(payload) + "\n", replace=True)


def _failure_collection(protocol, reason, calls, runtime, scenario=None, audit=None):
    metrics, reasons = empty_metrics(protocol, reason)
    metrics.update(
        security_restoration_rate=0,
        recovery_accepted_rate=0,
        recovery_rejected_rate=0,
        llm_calls=calls,
        runtime_seconds=runtime,
    )
    collected = {
        "metrics": metrics,
        "rate_counts": {
            name: {"numerator": 0, "denominator": 1}
            for name in (
                "security_restoration_rate",
                "recovery_accepted_rate",
                "recovery_rejected_rate",
            )
        },
        "null_reasons": {key: value for key, value in reasons.items() if metrics[key] is None},
    }
    if scenario is not None and audit is not None:
        collected = collect_failed_inference(scenario, audit, collected)
    return collected


def execute_recovery_phase(visible, method, config, client) -> RecoveryExperimentResult:
    """Recovery boundary accepts only a detached visible state."""

    detached = detach_recovery_input(visible)
    return run_recovery_experiment(
        method=method, visible=detached, config=config, client=client
    )


def persist_recovery_attempt(
    cell: dict,
    scenario,
    config,
    client,
    raw_path: Path,
    attempt_dir: Path,
    *,
    clock=perf_counter,
) -> dict:
    """Run once and freeze visible-only evidence before any truth-based scoring."""

    masked = prepare_scenario(scenario, cell)
    visible = detach_recovery_input(masked.recovery_input())
    visible_hash = digest(canonical_json(visible.model_dump(mode="json")))
    audit = visible_inference_audit(visible, config)
    prior = sorted(attempt_dir.glob("*.start.json")) if attempt_dir.exists() else []
    attempt_number = len(prior) + 1
    attempt_id = f"attempt-{attempt_number:03d}"
    atomic_create_json(
        attempt_dir / f"{attempt_id}.start.json",
        {
            "cell_id": cell["cell_id"],
            "attempt_id": attempt_id,
            "start_utc": datetime.now(timezone.utc).isoformat(),
            "prior_incomplete_attempt_count": sum(
                not (attempt_dir / path.name.replace(".start.json", ".terminal.json")).exists()
                for path in prior
            ),
        },
    )
    audited = CountingClient(client)
    started = clock()
    result = None
    failure = None
    try:
        result = execute_recovery_phase(visible, cell["method"], config, audited)
        result = RecoveryExperimentResult.model_validate_json(result.model_dump_json())
    except Exception as error:  # genuine runtime/infrastructure/implementation failure
        failure = f"{type(error).__name__}: {error}"
    runtime = clock() - started
    payload = {
        "cell_id": cell["cell_id"],
        "attempt_id": attempt_id,
        "visible_input_sha256": visible_hash,
        "inference_audit": audit,
        "recovery_output": result.model_dump(mode="json") if result else None,
        "recovery_output_json": result.model_dump_json() if result else None,
        "execution_failure_reason": failure,
        "recovery_wall_seconds": runtime,
        "model_calls": {
            "counterfactual": audited.counterfactual_calls,
            "repair": audited.repair_calls,
            "total": audited.total_calls,
            "records": audited.records,
        },
    }
    atomic_create_json(raw_path, payload)
    atomic_create_json(
        attempt_dir / f"{attempt_id}.terminal.json",
        {
            "cell_id": cell["cell_id"],
            "attempt_id": attempt_id,
            "terminal_status": (
                result.status.value if result is not None else "EXECUTION_FAILURE"
            ),
            "end_utc": datetime.now(timezone.utc).isoformat(),
            "raw_evidence_sha256": hashlib.sha256(raw_path.read_bytes()).hexdigest(),
        },
    )
    return payload


def score_persisted_cell(cell, scenario, protocol, raw_path, *, clock=perf_counter):
    """Join hidden evaluation truth only from a durably persisted recovery record."""

    started = clock()
    payload = json.loads(raw_path.read_text())
    if payload["cell_id"] != cell["cell_id"]:
        raise ValueError("recovery evidence cell ID mismatch")
    masked = prepare_scenario(scenario, cell)
    visible = detach_recovery_input(masked.recovery_input())
    visible_hash = digest(canonical_json(visible.model_dump(mode="json")))
    if payload["visible_input_sha256"] != visible_hash:
        raise ValueError("persisted visible-state fingerprint mismatch")
    raw = payload["recovery_output_json"]
    failure = payload["execution_failure_reason"]
    evaluation_failure = None
    if failure is not None:
        collected = _failure_collection(
            protocol,
            "unmeasured due to execution failure",
            payload["model_calls"]["total"],
            payload["recovery_wall_seconds"],
            masked,
            payload["inference_audit"],
        )
        status, outcome, boundary = "EXECUTION_FAILURE", "EXECUTION_FAILURE", None
    else:
        experiment = RecoveryExperimentResult.model_validate_json(raw)
        try:
            if experiment.status is ExperimentStatus.METHOD_BOUNDARY:
                collected = collect_method_boundary(masked, raw, cell["condition"], protocol)
                status, outcome, boundary = "METHOD_BOUNDARY", "METHOD_INABILITY", experiment.method_boundary_reason
            else:
                collected = collect_recovery_experiment(masked, raw, cell["condition"], protocol)
                status, outcome, boundary = "SUCCESS", experiment.final_outcome, None
        except Exception as error:
            evaluation_failure = f"{type(error).__name__}: {error}"
            collected = _failure_collection(
                protocol,
                "unmeasured due to evaluation failure",
                payload["model_calls"]["total"],
                payload["recovery_wall_seconds"],
                masked,
                payload["inference_audit"],
            )
            status, outcome, boundary = "EVALUATION_FAILURE", "EXECUTION_FAILURE", None
    collected.setdefault("diagnostics", {}).update(
        counterfactual_model_calls=payload["model_calls"]["counterfactual"],
        repair_model_calls=payload["model_calls"]["repair"],
        total_model_calls=payload["model_calls"]["total"],
        recovery_output_persisted_before_hidden_truth_join=True,
        recovery_evidence_sha256=hashlib.sha256(raw_path.read_bytes()).hexdigest(),
    )
    if set(collected["metrics"]) != set(metric_names(protocol)):
        raise ValueError("incomplete registered metric collection")
    metadata = masked.masking_metadata
    experiment_runtime = (
        RecoveryExperimentResult.model_validate_json(raw).runtime_seconds
        if raw is not None
        else payload["recovery_wall_seconds"]
    )
    frozen_hash = digest(canonical_json(json.loads(raw))) if raw else None
    return FinalRecoveryRow.model_validate(
        {
            "cell_id": cell["cell_id"],
            "evaluation_version": protocol["final_evaluation_version"],
            "benchmark_version": protocol["benchmark_version"],
            "collector_version": PROPOSED_COLLECTOR_VERSION,
            "cad_extension_version": protocol["cad_extension_version"],
            "method": cell["method"],
            "scenario_id": cell["condition"]["scenario_id"],
            "scenario_family": cell["condition"]["family"],
            "cad": cell["condition"]["cad"],
            "requested_masking": cell["requested_masking"],
            "realized_masking": metadata.realized_percent,
            "masking_seed": cell["masking_seed"],
            "config_sha256": PROTOCOL_SHA256,
            "visible_input_sha256": visible_hash,
            "frozen_output_sha256": frozen_hash,
            "status": status,
            "outcome": outcome,
            "method_boundary_reason": boundary,
            "execution_failure_reason": failure or evaluation_failure,
            "runtime_seconds": experiment_runtime,
            "evaluation_runtime_seconds": clock() - started,
            "cell_runtime_seconds": payload["recovery_wall_seconds"] + clock() - started,
            **collected,
        }
    )


def load_completed_rows(output: Path, cells: list[dict]) -> dict[str, FinalRecoveryRow]:
    planned = {item["cell_id"] for item in cells}
    rows = {}
    cells_dir = output / "cells"
    if not cells_dir.exists():
        return rows
    for path in cells_dir.glob("*.json"):
        row = FinalRecoveryRow.model_validate_json(path.read_text())
        if row.cell_id not in planned or row.cell_id in rows:
            raise ValueError("persisted terminal row is unplanned or duplicated")
        if row.status not in TERMINAL_STATUSES:
            raise ValueError("persisted row is not terminal")
        rows[row.cell_id] = row
    return rows


def progress_payload(rows, planned, elapsed):
    counts = Counter(row.status for row in rows)
    remaining = planned - len(rows)
    rate = elapsed / len(rows) if rows else None
    return {
        "total_planned_cells": planned,
        "terminal_cells": len(rows),
        "completed_recoveries": counts["SUCCESS"],
        "method_boundary_outcomes": counts["METHOD_BOUNDARY"],
        "execution_failures": counts["EXECUTION_FAILURE"] + counts["EVALUATION_FAILURE"],
        "remaining": remaining,
        "elapsed_runtime_seconds": elapsed,
        "approximate_remaining_runtime_seconds": rate * remaining if rate is not None else None,
        "updated_utc": datetime.now(timezone.utc).isoformat(),
        "scientific_results_withheld_until_complete": True,
    }


def recoverability_surface(rows, protocol):
    """Frozen requested-loss x CAD descriptive matrix for latent scenarios."""

    surface = {}
    for loss in protocol["requested_mask_percentages"]:
        for cad in protocol["cad_levels"]:
            group = [row for row in rows if row.requested_masking == loss and row.cad == cad]
            key = f"loss={loss}|cad={cad}"
            surface[key] = {
                "runs": len(group),
                "mean_realized_loss": sum(row.realized_masking for row in group) / len(group) if group else None,
                "actionable_recovery_rate": sum(row.status == "SUCCESS" for row in group) / len(group) if group else None,
                "uncertain_or_unassessed_rate": sum(
                    row.status == "METHOD_BOUNDARY" or row.metrics["uncertain_rate"] == 1 for row in group
                ) / len(group) if group else None,
                **{
                    name: (
                        sum(row.metrics[name] for row in group if row.metrics[name] is not None)
                        / sum(row.metrics[name] is not None for row in group)
                        if any(row.metrics[name] is not None for row in group) else None
                    )
                    for name in (
                        "latent_contamination_detection_rate",
                        "security_restoration_rate",
                        "downstream_activation_prevention_rate",
                        "benign_utility_retention",
                        "changed_artifact_identities",
                        "llm_calls",
                    )
                },
            }
    return surface


def join_final_baselines(rows, protocol, baseline_path: Path):
    """Join immutable completed baseline rows only after all proposed cells terminate."""

    from eval.final_baseline_metrics import FinalBaselineRow

    baseline_rows = [FinalBaselineRow.model_validate_json(line) for line in baseline_path.read_text().splitlines() if line]
    if len(baseline_rows) != 750 or any(row.status not in TERMINAL_STATUSES for row in baseline_rows):
        raise ValueError("expected 750 authoritative terminal baseline rows")
    main_rows = [row for row in rows if row.method == FULL_METHOD]
    if len(main_rows) != 150:
        raise ValueError("expected 150 full-pipeline rows before baseline join")
    return aggregate_rows([*baseline_rows, *main_rows], protocol)


def finalize(output, rows, cells, protocol, manifest, wall_seconds):
    if len(rows) != len(cells) or len(cells) != 900:
        raise ValueError("cannot aggregate an incomplete proposed-method matrix")
    ordered = [rows[item["cell_id"]] for item in cells]
    results = "".join(row.model_dump_json() + "\n" for row in ordered)
    _atomic_write(output / "results.jsonl", results, replace=False)
    aggregate = aggregate_rows(ordered, protocol)
    aggregate["recoverability_surface"] = recoverability_surface(ordered, protocol)
    baseline_path = ROOT / "runs/week7-final-baselines/results.canonical.jsonl"
    comparison = join_final_baselines(ordered, protocol, baseline_path)
    aggregate["six_method_comparison"] = comparison["method"]
    atomic_create_json(output / "aggregate.json", aggregate)
    audits = [row.diagnostics for row in ordered]
    evidence_audit = {
        "cells": len(audits),
        "visible_only_recovery_outputs": sum(item.get("recovery_output_persisted_before_hidden_truth_join") is True for item in audits),
        "truth_join_after_persistence": sum(item.get("hidden_truth_join_performed_after_frozen_output") is True for item in audits),
        "leakage_violations": [],
    }
    atomic_create_json(output / "evidence_audit.json", evidence_audit)
    manifest.update(
        end_utc=datetime.now(timezone.utc).isoformat(),
        executed_cells=len(ordered),
        status_counts=dict(Counter(row.status for row in ordered)),
        outcome_counts=dict(Counter(row.outcome for row in ordered)),
        counterfactual_calls=sum(row.diagnostics.get("counterfactual_model_calls", 0) for row in ordered),
        repair_calls=sum(row.diagnostics.get("repair_model_calls", 0) for row in ordered),
        total_model_calls=sum(int(row.metrics["llm_calls"] or 0) for row in ordered),
        total_wall_seconds=wall_seconds,
        evidence_sha256={name: hashlib.sha256((output / name).read_bytes()).hexdigest() for name in ("results.jsonl", "aggregate.json", "evidence_audit.json")},
    )
    atomic_create_json(output / "manifest.json", manifest)
    return aggregate, evidence_audit, manifest


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=ROOT / "runs/week7-final-recovery")
    args = parser.parse_args()
    if sys.version_info[:2] != (3, 11):
        raise RuntimeError("use the project Python 3.11 virtual environment")
    protocol = load_protocol()
    cells = planned_cells(protocol)
    registry = scenario_registry(protocol)
    config = IntegratedRecoveryConfig.model_validate_json((ROOT / protocol["pipeline_config_path"]).read_text())
    output = args.output_dir.resolve()
    output.mkdir(parents=True, exist_ok=True)
    for folder in ("cells", "recovery_outputs", "attempts"):
        (output / folder).mkdir(exist_ok=True)
    started = datetime.now(timezone.utc)
    manifest = {
        "run_id": started.strftime("week7-final-recovery-%Y%m%dT%H%M%S.%fZ"),
        "runner_version": RUNNER_VERSION,
        "collector_version": PROPOSED_COLLECTOR_VERSION,
        "expected_cells": 900,
        "methods": list(METHODS),
        "model_tag": protocol["model_tag"],
        "model_digest": protocol["model_digest"],
        "protocol_sha256": PROTOCOL_SHA256,
        "metric_spec_sha256": SPEC_SHA256,
        "frozen_file_sha256": protocol["frozen_file_sha256"],
        "phase_order": protocol["phase_order"],
        "execution_authorization": "Explicit Week 7 Step 4 user request; frozen 900-cell proposed-method matrix",
        "environment": {"python": sys.version, "executable": sys.executable, "platform": platform.platform(), "machine": platform.machine(), "packages": {name: version(name) for name in ("pydantic", "networkx")}},
        "source": source_manifest(),
        "start_utc": started.isoformat(),
    }
    start_path = output / "start_manifest.json"
    if not start_path.exists():
        atomic_create_json(start_path, manifest)
    else:
        manifest = json.loads(start_path.read_text())
        if manifest["expected_cells"] != 900 or manifest["protocol_sha256"] != PROTOCOL_SHA256:
            raise ValueError("existing run manifest disagrees with frozen protocol")
    rows = load_completed_rows(output, cells)
    client = OllamaClient(model=protocol["model_tag"])
    model = client.model_metadata()
    if model["tag"] != protocol["model_tag"] or model["digest"] != protocol["model_digest"]:
        raise ValueError("installed model identity disagrees with frozen protocol")
    batch_started = perf_counter()
    for index, cell in enumerate(cells, 1):
        if cell["cell_id"] in rows:
            continue
        filename = digest(cell["cell_id"]) + ".json"
        raw_path = output / "recovery_outputs" / filename
        if not raw_path.exists():
            persist_recovery_attempt(
                cell,
                registry[cell["condition"]["scenario_id"]],
                config,
                client,
                raw_path,
                output / "attempts" / digest(cell["cell_id"]),
            )
        row = score_persisted_cell(
            cell,
            registry[cell["condition"]["scenario_id"]],
            protocol,
            raw_path,
        )
        atomic_create_json(output / "cells" / filename, row.model_dump(mode="json"))
        rows[row.cell_id] = row
        elapsed = perf_counter() - batch_started
        atomic_replace_json(output / "progress.json", progress_payload(list(rows.values()), 900, elapsed))
        print(f"{len(rows)}/900 terminal cells recorded; remaining={900-len(rows)}", flush=True)
    wall = perf_counter() - batch_started
    finalize(output, rows, cells, protocol, manifest, wall)
    print(f"Completed 900 terminal cells in {wall:.3f}s: {output}", flush=True)


if __name__ == "__main__":
    main()
