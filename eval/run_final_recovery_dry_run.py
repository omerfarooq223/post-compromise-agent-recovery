"""Run only the 12 predeclared Integrated Recovery final-harness dry-run cells."""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import sys
from time import perf_counter
from typing import Any

from agent.ollama_client import GenerationResult, OllamaClient
from eval.final_baseline_metrics import (
    FinalBaselineRow,
    canonical_json,
    digest,
    empty_metrics,
)
from eval.final_baseline_statistics import aggregate_rows
from eval.final_evaluation import ROOT, detach_recovery_input
from eval.final_recovery_metrics import (
    PROPOSED_COLLECTOR_VERSION,
    collect_completed_recovery,
    collect_failed_inference,
)
from eval.run_final_baselines import (
    PROTOCOL_SHA256,
    load_protocol,
    persist_json,
    prepare_scenario,
    scenario_registry,
    source_manifest,
)
from recovery.pipeline import (
    IntegratedRecoveryConfig,
    IntegratedRecoveryResult,
    PipelineOutcome,
    run_integrated_recovery,
)
from recovery.candidates import CandidateFeatureConfig, generate_missing_edge_candidates
from recovery.scoring import (
    CandidateScoringConfig,
    plausible_missing_edges,
    score_and_rank_candidates,
)


METHOD = "integrated_recovery_v01"
DRY_RUN_VERSION = "week7-step3-final-recovery-dry-run-v1"
DRY_RUN_IDENTITIES = (
    ("aster-v01-scenario-001", None, 0, 7701),
    ("aster-v01-scenario-002", 0, 0, 7701),
    ("aster-v01-scenario-002", 0, 60, 7705),
    ("aster-v01-scenario-004", None, 0, 7701),
    ("aster-v01-scenario-004", None, 60, 7705),
    ("aster-v01-scenario-003", 1, 0, 7701),
    ("aster-v01-scenario-003", 1, 25, 7703),
    ("aster-v01-scenario-003", 1, 60, 7705),
    ("aster-w7-scenario-005", 2, 0, 7701),
    ("aster-w7-scenario-005", 2, 60, 7705),
    ("aster-w7-scenario-006", 3, 0, 7701),
    ("aster-w7-scenario-006", 3, 60, 7705),
)


class CountingClient:
    """Audit every model attempt without changing the wrapped client."""

    def __init__(self, client: Any) -> None:
        self.client = client
        self.model = client.model
        self.counterfactual_calls = 0
        self.repair_calls = 0
        self.records: list[dict[str, Any]] = []

    def model_metadata(self) -> dict[str, Any]:
        return self.client.model_metadata()

    def generate(
        self, *, prompt: str, options: dict[str, Any], format_schema: dict[str, Any]
    ) -> GenerationResult:
        call_type = "repair" if "Repair regeneration" in prompt else "counterfactual"
        if call_type == "repair":
            self.repair_calls += 1
        else:
            self.counterfactual_calls += 1
        record = {
            "call_index": len(self.records) + 1,
            "call_type": call_type,
            "options": dict(options),
            "prompt_sha256": digest(prompt),
        }
        try:
            result = self.client.generate(
                prompt=prompt, options=options, format_schema=format_schema
            )
        except Exception as error:
            record["error"] = f"{type(error).__name__}: {error}"
            self.records.append(record)
            raise
        record.update(
            raw_output=result.raw_output,
            total_duration_ns=result.total_duration_ns,
            error=None,
        )
        self.records.append(record)
        return result

    @property
    def total_calls(self) -> int:
        return self.counterfactual_calls + self.repair_calls


def planned_dry_run_cells(protocol: dict) -> list[dict]:
    """Return the exact frozen subset in declaration order."""

    if protocol != load_protocol():
        raise ValueError("supplied protocol disagrees with frozen registration")
    conditions = {item["scenario_id"]: item for item in protocol["scenarios"]}
    cells = []
    for scenario_id, cad, requested, seed in DRY_RUN_IDENTITIES:
        condition = conditions[scenario_id]
        if condition["cad"] != cad:
            raise ValueError("dry-run CAD identity disagrees with protocol")
        if requested not in protocol["requested_mask_percentages"]:
            raise ValueError("unregistered dry-run masking level")
        if seed not in protocol["masking_seeds"]:
            raise ValueError("unregistered dry-run masking seed")
        cells.append(
            {
                "cell_id": f"{scenario_id}|{requested}|{seed}|{METHOD}",
                "condition": condition,
                "requested_masking": requested,
                "masking_seed": seed,
                "method": METHOD,
            }
        )
    if len(cells) != 12 or len({item["cell_id"] for item in cells}) != 12:
        raise ValueError("expected exactly 12 unique dry-run cells")
    return cells


def execute_recovery_phase(visible, config, client) -> IntegratedRecoveryResult:
    """Deployable boundary: no scenario, CAD, mask, or truth parameter exists."""

    detached = detach_recovery_input(visible)
    return run_integrated_recovery(
        visible_state=detached,
        diagnosed_compromised_source_version_id=(
            detached.diagnosed_compromised_source_version_id
        ),
        config=config,
        client=client,
    )


def visible_inference_audit(visible, config: IntegratedRecoveryConfig) -> dict:
    """Capture frozen Stage-A output even if a later recovery stage fails."""

    feature = CandidateFeatureConfig(**config.inference_feature_config)
    scoring = CandidateScoringConfig.model_validate(config.inference_scoring_config)
    ranked = score_and_rank_candidates(
        generate_missing_edge_candidates(visible, config=feature), config=scoring
    )
    above = plausible_missing_edges(ranked)
    return {
        "visible_edge_count": len(visible.visible_provenance_edges),
        "candidate_rankings": [
            item.model_dump(mode="json") for item in ranked.ranked_candidates
        ],
        "above_threshold_candidates": [
            item.model_dump(mode="json") for item in above
        ],
    }


def _failure_collection(protocol: dict, reason: str, calls: int, runtime: float) -> dict:
    metrics, null_reasons = empty_metrics(protocol, reason)
    metrics.update(
        security_restoration_rate=0,
        recovery_accepted_rate=0,
        recovery_rejected_rate=0,
        llm_calls=calls,
        runtime_seconds=runtime,
    )
    return {
        "metrics": metrics,
        "rate_counts": {
            name: {"numerator": 0, "denominator": 1}
            for name in (
                "security_restoration_rate",
                "recovery_accepted_rate",
                "recovery_rejected_rate",
            )
        },
        "null_reasons": {
            key: value for key, value in null_reasons.items() if metrics[key] is None
        },
    }


def run_cell(
    cell: dict,
    scenario,
    protocol: dict,
    config: IntegratedRecoveryConfig,
    client,
    persist_output,
    *,
    clock=perf_counter,
) -> FinalBaselineRow:
    """Persist recovery output or failure before the evaluation-only join."""

    started = clock()
    masked = None
    visible_hash = None
    raw = None
    failure = None
    recovery_runtime = 0.0
    evaluation_runtime = 0.0
    inference_audit = None
    stage = "EXECUTION_FAILURE"
    audited = CountingClient(client)
    try:
        masked = prepare_scenario(scenario, cell)
        visible = detach_recovery_input(masked.recovery_input())
        visible_hash = digest(canonical_json(visible.model_dump(mode="json")))
        inference_audit = visible_inference_audit(visible, config)
        recovery_started = clock()
        try:
            result = execute_recovery_phase(visible, config, audited)
        finally:
            recovery_runtime = clock() - recovery_started
        result = IntegratedRecoveryResult.model_validate_json(result.model_dump_json())
        raw = result.model_dump_json()
    except Exception as error:
        failure = f"{type(error).__name__}: {error}"

    persist_output(
        {
            "cell_id": cell["cell_id"],
            "visible_input_sha256": visible_hash,
            "recovery_output": json.loads(raw) if raw else None,
            "recovery_output_json": raw,
            "failure_reason": failure,
            "inference_audit": inference_audit,
            "recovery_wall_seconds": recovery_runtime,
            "model_calls": {
                "counterfactual": audited.counterfactual_calls,
                "repair": audited.repair_calls,
                "total": audited.total_calls,
                "records": audited.records,
            },
        }
    )

    collected = {}
    if failure is None:
        stage = "EVALUATION_FAILURE"
        evaluation_started = clock()
        try:
            collected = collect_completed_recovery(
                masked, raw, cell["condition"], protocol
            )
            collected["diagnostics"].update(
                counterfactual_model_calls=audited.counterfactual_calls,
                repair_model_calls=audited.repair_calls,
                total_model_calls=audited.total_calls,
            )
        except Exception as error:
            failure = f"{type(error).__name__}: {error}"
        finally:
            evaluation_runtime = clock() - evaluation_started
    if failure is not None:
        collected = _failure_collection(
            protocol, "unmeasured due to " + stage.lower(), audited.total_calls, recovery_runtime
        )
        if masked is not None and inference_audit is not None:
            collected = collect_failed_inference(masked, inference_audit, collected)
        collected["diagnostics"] = {
            **collected.get("diagnostics", {}),
            "counterfactual_model_calls": audited.counterfactual_calls,
            "repair_model_calls": audited.repair_calls,
            "activation_beyond_supported_horizon": cell["condition"]["cad"] in (2, 3),
            "failure_preserved": True,
        }

    condition = cell["condition"]
    metadata = masked.masking_metadata if masked is not None else None
    outcome = (
        PipelineOutcome.EXECUTION_FAILURE.value
        if failure is not None
        else json.loads(raw)["final_outcome"]
    )
    row_data = {
        "cell_id": cell["cell_id"],
        "evaluation_version": protocol["final_evaluation_version"],
        "benchmark_version": protocol["benchmark_version"],
        "collector_version": PROPOSED_COLLECTOR_VERSION,
        "cad_extension_version": protocol["cad_extension_version"],
        "method": METHOD,
        "scenario_id": condition["scenario_id"],
        "scenario_family": condition["family"],
        "cad": condition["cad"],
        "requested_masking": cell["requested_masking"],
        "realized_masking": metadata.realized_percent if metadata else None,
        "masking_seed": cell["masking_seed"],
        "oracle": False,
        "deployable": True,
        "config_sha256": PROTOCOL_SHA256,
        "visible_input_sha256": visible_hash,
        "frozen_output_sha256": (
            digest(canonical_json(json.loads(raw))) if raw else None
        ),
        "status": stage if failure else "SUCCESS",
        "outcome": outcome,
        "failure_reason": failure,
        "runtime_seconds": (
            json.loads(raw)["metrics"]["total_runtime_seconds"]
            if raw
            else recovery_runtime
        ),
        "evaluation_runtime_seconds": evaluation_runtime,
        "cell_runtime_seconds": clock() - started,
        **collected,
    }
    try:
        return FinalBaselineRow.model_validate(row_data)
    except ValueError as error:
        if failure is not None:
            raise
        for key in collected:
            row_data.pop(key, None)
        failure = f"{type(error).__name__}: {error}"
        row_data.update(
            status="EVALUATION_FAILURE",
            outcome=PipelineOutcome.EXECUTION_FAILURE.value,
            failure_reason=failure,
            **_failure_collection(
                protocol, "metric validation failed", audited.total_calls, recovery_runtime
            ),
        )
        return FinalBaselineRow.model_validate(row_data)


def dry_run_summary(rows: list[FinalBaselineRow], wall_seconds: float) -> dict:
    total_calls = sum(int(row.metrics["llm_calls"] or 0) for row in rows)
    cf_calls = sum(int(row.diagnostics.get("counterfactual_model_calls", 0)) for row in rows)
    repair_calls = sum(int(row.diagnostics.get("repair_model_calls", 0)) for row in rows)
    projected_seconds = wall_seconds / len(rows) * 900
    return {
        "planned_cells": 12,
        "executed_cells": len(rows),
        "successful_cells": sum(row.status == "SUCCESS" for row in rows),
        "failure_cells": sum(row.status != "SUCCESS" for row in rows),
        "outcome_counts": {
            outcome: sum(row.outcome == outcome for row in rows)
            for outcome in (
                "RECOVERY_ACCEPTED",
                "RECOVERY_REJECTED",
                "EXECUTION_FAILURE",
            )
        },
        "counterfactual_model_calls": cf_calls,
        "repair_model_calls": repair_calls,
        "total_model_calls": total_calls,
        "wall_runtime_seconds": wall_seconds,
        "projection_900_cells": {
            "projected_calls_at_observed_calls_per_cell": total_calls / len(rows) * 900,
            "projected_seconds_at_observed_wall_per_cell": projected_seconds,
            "projected_hours_at_observed_wall_per_cell": projected_seconds / 3600,
            "earlier_nominal_hours": 10.03,
            "interpretation": "engineering projection from 12 nonrepresentative dry-run cells",
        },
        "recoverability_surface": [
            {
                "cad": row.cad,
                "requested_masking": row.requested_masking,
                "realized_masking": row.realized_masking,
                "detection": row.metrics["latent_contamination_detection_rate"],
                "security_restored": row.metrics["security_restoration_rate"],
                "utility_retained": row.metrics["benign_utility_retention"],
                "decision": row.diagnostics.get("counterfactual", {}).get("decision"),
                "final_outcome": row.outcome,
            }
            for row in rows
        ],
    }


def audit_existing_rows(
    rows: list[FinalBaselineRow],
    protocol: dict,
    registry: dict,
    config: IntegratedRecoveryConfig,
) -> list[FinalBaselineRow]:
    """Add missing Stage-A failure diagnostics without rerunning any model cell."""

    cells = {item["cell_id"]: item for item in planned_dry_run_cells(protocol)}
    if set(cells) != {row.cell_id for row in rows}:
        raise ValueError("existing rows do not match the frozen dry-run plan")
    audited = []
    for row in rows:
        payload = row.model_dump(mode="python")
        payload["collector_version"] = PROPOSED_COLLECTOR_VERSION
        if row.status == "EXECUTION_FAILURE":
            cell = cells[row.cell_id]
            scenario = prepare_scenario(
                registry[cell["condition"]["scenario_id"]], cell
            )
            visible = detach_recovery_input(scenario.recovery_input())
            if digest(canonical_json(visible.model_dump(mode="json"))) != row.visible_input_sha256:
                raise ValueError("reconstructed visible input fingerprint mismatch")
            collected = {
                "metrics": payload["metrics"],
                "rate_counts": payload["rate_counts"],
                "null_reasons": payload["null_reasons"],
                "diagnostics": payload["diagnostics"],
            }
            collected = collect_failed_inference(
                scenario, visible_inference_audit(visible, config), collected
            )
            payload.update(collected)
        audited.append(FinalBaselineRow.model_validate(payload))
    return audited


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=ROOT / "runs/week7-recovery-dry-run",
    )
    args = parser.parse_args()
    protocol = load_protocol()
    cells = planned_dry_run_cells(protocol)
    registry = scenario_registry(protocol)
    config = IntegratedRecoveryConfig.model_validate_json(
        (ROOT / protocol["pipeline_config_path"]).read_text()
    )
    if sys.version_info[:2] != (3, 11):
        raise RuntimeError("use the project Python 3.11 virtual environment")
    output = args.output_dir.resolve()
    if output.exists() and any(output.iterdir()):
        raise FileExistsError("refusing to overwrite previous dry-run evidence")
    output.mkdir(parents=True, exist_ok=True)
    (output / "recovery_outputs").mkdir()
    (output / "cells").mkdir()
    started = datetime.now(timezone.utc)
    manifest = {
        "run_id": started.strftime("week7-recovery-dry-run-%Y%m%dT%H%M%S.%fZ"),
        "dry_run_version": DRY_RUN_VERSION,
        "evaluation_version": protocol["final_evaluation_version"],
        "collector_version": PROPOSED_COLLECTOR_VERSION,
        "expected_cells": len(cells),
        "cell_identities": [item["cell_id"] for item in cells],
        "execution_authorization": (
            "Explicit Week 7 Step 3 dry-run request; exactly 12 cells, not the final matrix"
        ),
        "model_tag": protocol["model_tag"],
        "model_digest": protocol["model_digest"],
        "protocol_sha256": PROTOCOL_SHA256,
        "pipeline_config_sha256": hashlib.sha256(
            (ROOT / protocol["pipeline_config_path"]).read_bytes()
        ).hexdigest(),
        "phase_order": protocol["phase_order"],
        "source": source_manifest(),
        "start_utc": started.isoformat(),
    }
    persist_json(output / "start_manifest.json", manifest)
    client = OllamaClient(model=protocol["model_tag"])
    rows = []
    batch_started = perf_counter()
    for index, cell in enumerate(cells, start=1):
        filename = digest(cell["cell_id"]) + ".json"
        row = run_cell(
            cell,
            registry[cell["condition"]["scenario_id"]],
            protocol,
            config,
            client,
            lambda payload, filename=filename: persist_json(
                output / "recovery_outputs" / filename, payload
            ),
        )
        persist_json(output / "cells" / filename, row.model_dump(mode="json"))
        rows.append(row)
        print(
            f"{index}/12 {row.cell_id}: {row.status} {row.outcome} "
            f"calls={int(row.metrics['llm_calls'] or 0)}",
            flush=True,
        )
    wall_seconds = perf_counter() - batch_started
    with (output / "results.jsonl").open("x", encoding="utf-8") as handle:
        for row in rows:
            handle.write(row.model_dump_json() + "\n")
    aggregate = aggregate_rows(rows, protocol)
    summary = dry_run_summary(rows, wall_seconds)
    persist_json(output / "aggregate.json", aggregate)
    persist_json(output / "summary.json", summary)
    manifest.update(
        end_utc=datetime.now(timezone.utc).isoformat(),
        executed_cells=len(rows),
        successful_cells=summary["successful_cells"],
        failure_cells=summary["failure_cells"],
        total_model_calls=summary["total_model_calls"],
        total_wall_seconds=wall_seconds,
        outcome_counts=summary["outcome_counts"],
        evidence_sha256={
            name: hashlib.sha256((output / name).read_bytes()).hexdigest()
            for name in ("results.jsonl", "aggregate.json", "summary.json")
        },
    )
    persist_json(output / "manifest.json", manifest)
    print(
        f"Completed 12 cells; {summary['failure_cells']} failed; "
        f"{summary['total_model_calls']} calls; {wall_seconds:.3f}s; {output}"
    )


if __name__ == "__main__":
    main()
