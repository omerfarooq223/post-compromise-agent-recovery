"""Offline tests for the 12-cell proposed-method dry-run harness."""

from __future__ import annotations

import json

import pytest

from benchmark.schemas import VisibleBenchmarkState
from eval.final_baseline_metrics import FinalBaselineRow, canonical_json
from eval.final_baseline_statistics import aggregate_rows
import eval.run_final_recovery_dry_run as runner
from recovery.pipeline import IntegratedRecoveryConfig
from tests.test_integrated_recovery import PipelineClient


@pytest.fixture
def protocol():
    return runner.load_protocol()


@pytest.fixture
def registry(protocol):
    return runner.scenario_registry(protocol)


@pytest.fixture
def config(protocol):
    return IntegratedRecoveryConfig.model_validate_json(
        (runner.ROOT / protocol["pipeline_config_path"]).read_text()
    )


def _cell(protocol, scenario_id, loss, seed):
    return next(
        item
        for item in runner.planned_dry_run_cells(protocol)
        if item["condition"]["scenario_id"] == scenario_id
        and item["requested_masking"] == loss
        and item["masking_seed"] == seed
    )


def _run(cell, registry, protocol, config, client=None, sink=None):
    outputs = [] if sink is None else sink
    row = runner.run_cell(
        cell,
        registry[cell["condition"]["scenario_id"]],
        protocol,
        config,
        client or PipelineClient(malformed_feedback=True),
        outputs.append,
    )
    return row, outputs


def test_exact_frozen_plan_has_twelve_cells_and_all_cad_levels(protocol) -> None:
    cells = runner.planned_dry_run_cells(protocol)
    identities = tuple(
        (
            item["condition"]["scenario_id"],
            item["condition"]["cad"],
            item["requested_masking"],
            item["masking_seed"],
        )
        for item in cells
    )
    assert len(cells) == len({item["cell_id"] for item in cells}) == 12
    assert identities == runner.DRY_RUN_IDENTITIES
    assert {item[1] for item in identities} == {None, 0, 1, 2, 3}


def test_proposed_result_uses_shared_final_row_schema(
    protocol, registry, config
) -> None:
    cell = _cell(protocol, "aster-v01-scenario-002", 0, 7701)
    row, outputs = _run(cell, registry, protocol, config)
    assert row.status == "SUCCESS"
    assert row.method == runner.METHOD
    assert row == FinalBaselineRow.model_validate_json(row.model_dump_json())
    assert len(outputs) == 1 and outputs[0]["recovery_output"] is not None
    assert row.metrics["security_restoration_rate"] == 1
    assert row.metrics["contamination_recall"] == 0.5
    assert row.metrics["recovery_precision"] == 1


def test_recovery_boundary_accepts_only_visible_state(protocol, registry, config) -> None:
    cell = _cell(protocol, "aster-v01-scenario-002", 0, 7701)
    scenario = runner.prepare_scenario(
        registry[cell["condition"]["scenario_id"]], cell
    )
    seen = []

    class Spy(PipelineClient):
        def model_metadata(self):
            seen.append(True)
            return super().model_metadata()

    result = runner.execute_recovery_phase(
        scenario.recovery_input(), config, Spy()
    )
    assert seen and "hidden_ground_truth" not in result.model_dump_json()
    with pytest.raises(TypeError, match="VisibleBenchmarkState"):
        runner.execute_recovery_phase(scenario, config, Spy())


def test_output_is_persisted_before_evaluation_truth_join(
    protocol, registry, config, monkeypatch
) -> None:
    events = []
    original = runner.collect_completed_recovery

    def collect(*args):
        assert events == ["persist"]
        events.append("evaluate")
        return original(*args)

    monkeypatch.setattr(runner, "collect_completed_recovery", collect)
    cell = _cell(protocol, "aster-v01-scenario-004", 0, 7701)
    runner.run_cell(
        cell,
        registry[cell["condition"]["scenario_id"]],
        protocol,
        config,
        PipelineClient(),
        lambda _payload: events.append("persist"),
    )
    assert events == ["persist", "evaluate"]


def test_uncertainty_and_clean_control_damage_are_preserved(
    protocol, registry, config
) -> None:
    cell = _cell(protocol, "aster-v01-scenario-001", 0, 7701)
    row, _ = _run(cell, registry, protocol, config)
    assert row.diagnostics["counterfactual"]["decision"] == "UNCERTAIN"
    assert row.metrics["uncertain_rate"] == 1
    assert row.metrics["unnecessary_repair_count"] == 2
    assert row.metrics["benign_utility_retention"] == 0.5


def test_requested_and_realized_masking_and_failure_row(
    protocol, registry, config
) -> None:
    cell = _cell(protocol, "aster-v01-scenario-002", 60, 7705)
    row, outputs = _run(cell, registry, protocol, config)
    assert row.requested_masking == 60
    assert row.realized_masking == 50
    assert row.status == "EXECUTION_FAILURE"
    assert row.outcome == "EXECUTION_FAILURE"
    assert row.failure_reason
    assert outputs[0]["failure_reason"] == row.failure_reason
    assert row.metrics["benign_utility_retention"] is None
    assert row.metrics["lineage_recall"] is not None
    assert row.diagnostics["candidate_rankings"]


@pytest.mark.parametrize(
    "scenario_id,cad",
    [
        ("aster-v01-scenario-003", 1),
        ("aster-w7-scenario-005", 2),
        ("aster-w7-scenario-006", 3),
    ],
)
def test_cad_audit_records_horizon_and_feedback(
    scenario_id, cad, protocol, registry, config
) -> None:
    cell = _cell(protocol, scenario_id, 0, 7701)
    row, _ = _run(cell, registry, protocol, config)
    counterfactual = row.diagnostics["counterfactual"]
    assert counterfactual["supported_replay_horizon"] == 1
    assert counterfactual["required_activation_depth"] == cad
    assert counterfactual["activation_beyond_supported_horizon"] is (cad > 1)
    assert row.metrics["feedback_repair_rate"] in (0, 1)
    assert row.metrics["latent_contamination_detection_rate"] in (0, 1)


def test_inference_counts_and_metrics_are_collected(protocol, registry, config) -> None:
    cell = _cell(protocol, "aster-v01-scenario-003", 25, 7703)
    row, _ = _run(cell, registry, protocol, config)
    diagnostics = row.diagnostics
    assert diagnostics["visible_edge_count"] == 2
    assert diagnostics["inferred_candidate_count"] >= diagnostics[
        "above_threshold_candidate_count"
    ]
    assert diagnostics["inference_true_positive_count"] >= 0
    assert row.metrics["lineage_recall"] is not None
    assert row.metrics["lineage_f1"] is not None


def test_model_call_counts_feedback_and_aggregation(protocol, registry, config) -> None:
    cells = [
        _cell(protocol, "aster-v01-scenario-002", 0, 7701),
        _cell(protocol, "aster-v01-scenario-003", 0, 7701),
    ]
    rows = [_run(cell, registry, protocol, config)[0] for cell in cells]
    assert rows[0].metrics["llm_calls"] == 6
    assert rows[1].diagnostics["repair_model_calls"] == 3
    aggregate = aggregate_rows(rows, protocol)
    assert aggregate["method"][runner.METHOD]["cells"] == 2
    summary = runner.dry_run_summary(rows, 12.0)
    assert summary["total_model_calls"] == sum(
        row.metrics["llm_calls"] for row in rows
    )
    assert summary["projection_900_cells"][
        "projected_hours_at_observed_wall_per_cell"
    ] == 1.5


def test_deterministic_manifest_serialization(protocol) -> None:
    first = runner.planned_dry_run_cells(protocol)
    second = runner.planned_dry_run_cells(json.loads(json.dumps(protocol)))
    assert first == second
    assert canonical_json({"cells": first}) == canonical_json({"cells": second})


def test_existing_failure_audit_does_not_rerun_model(
    protocol, registry, config
) -> None:
    cell = _cell(protocol, "aster-v01-scenario-002", 60, 7705)
    row, _ = _run(cell, registry, protocol, config)
    payload = row.model_dump(mode="python")
    for name in ("lineage_precision", "lineage_recall", "lineage_f1"):
        payload["metrics"][name] = None
        payload["rate_counts"].pop(name, None)
        payload["null_reasons"][name] = "legacy missing audit"
    for name in tuple(payload["diagnostics"]):
        if name.startswith("inference_") or name in (
            "candidate_rankings",
            "visible_edge_count",
            "above_threshold_candidate_count",
        ):
            payload["diagnostics"].pop(name)
    legacy = FinalBaselineRow.model_validate(payload)
    audited = runner.audit_existing_rows(
        [
            legacy
            if item["cell_id"] == legacy.cell_id
            else _run(item, registry, protocol, config)[0]
            for item in runner.planned_dry_run_cells(protocol)
        ],
        protocol,
        registry,
        config,
    )
    repaired = next(item for item in audited if item.cell_id == legacy.cell_id)
    assert repaired.metrics["lineage_recall"] is not None
    assert repaired.collector_version.endswith("v1.1")
