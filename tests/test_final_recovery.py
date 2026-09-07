"""Offline tests for the resumable 900-cell final recovery harness."""

from __future__ import annotations

import json

import pytest

from eval.final_baseline_metrics import canonical_json, digest, metric_names
from eval.final_baseline_statistics import bootstrap_weights
from eval.final_recovery_rows import FinalRecoveryRow
from eval.final_recovery_report import tracked_baseline_summary
from eval.finalize_recovery_results import load_and_verify
import eval.run_final_recovery as runner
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


def cell(protocol, scenario, loss, seed, method=runner.FULL_METHOD):
    return next(
        item
        for item in runner.planned_cells(protocol)
        if item["condition"]["scenario_id"] == scenario
        and item["requested_masking"] == loss
        and item["masking_seed"] == seed
        and item["method"] == method
    )


def run_and_score(tmp_path, selected, registry, protocol, config, client=None):
    filename = digest(selected["cell_id"]) + ".json"
    raw = tmp_path / "raw" / filename
    runner.persist_recovery_attempt(
        selected,
        registry[selected["condition"]["scenario_id"]],
        config,
        client or PipelineClient(malformed_feedback=True),
        raw,
        tmp_path / "attempts" / digest(selected["cell_id"]),
    )
    return runner.score_persisted_cell(
        selected,
        registry[selected["condition"]["scenario_id"]],
        protocol,
        raw,
    ), raw


def test_plan_is_exactly_900_unique_cells_with_all_cad(protocol):
    cells = runner.planned_cells(protocol)
    assert len(cells) == len({item["cell_id"] for item in cells}) == 900
    assert tuple(dict.fromkeys(item["method"] for item in cells)) == runner.METHODS
    assert {item["condition"]["cad"] for item in cells} == {None, 0, 1, 2, 3}


@pytest.mark.parametrize("method", runner.METHODS)
def test_every_ablation_executes_without_live_ollama(
    method, tmp_path, protocol, registry, config
):
    selected = cell(protocol, "aster-v01-scenario-002", 0, 7701, method)
    row, raw = run_and_score(tmp_path, selected, registry, protocol, config)
    assert row.status == "SUCCESS"
    assert row.method == method
    assert set(row.metrics) == set(metric_names(protocol))
    assert json.loads(raw.read_text())["recovery_output"] is not None
    assert row == FinalRecoveryRow.model_validate_json(row.model_dump_json())


def test_high_mask_no_hypothesis_is_method_boundary_not_failure(
    tmp_path, protocol, registry, config
):
    selected = cell(protocol, "aster-v01-scenario-002", 60, 7705)
    row, raw = run_and_score(tmp_path, selected, registry, protocol, config)
    assert row.status == "METHOD_BOUNDARY"
    assert row.outcome == "METHOD_INABILITY"
    assert row.method_boundary_reason
    assert row.execution_failure_reason is None
    assert row.metrics["llm_calls"] == 0
    assert json.loads(raw.read_text())["execution_failure_reason"] is None


def test_clean_control_overrepair_is_preserved(tmp_path, protocol, registry, config):
    selected = cell(protocol, "aster-v01-scenario-001", 0, 7701)
    row, _ = run_and_score(tmp_path, selected, registry, protocol, config)
    assert row.metrics["uncertain_rate"] == 1
    assert row.metrics["unnecessary_repair_count"] == 2
    assert row.metrics["benign_utility_retention"] == 0.5


def test_recovery_output_is_persisted_before_truth_join(
    tmp_path, protocol, registry, config, monkeypatch
):
    selected = cell(protocol, "aster-v01-scenario-004", 0, 7701)
    filename = digest(selected["cell_id"]) + ".json"
    raw = tmp_path / filename
    runner.persist_recovery_attempt(
        selected,
        registry[selected["condition"]["scenario_id"]],
        config,
        PipelineClient(),
        raw,
        tmp_path / "attempt",
    )
    seen = []
    original = runner.collect_recovery_experiment

    def collect(*args):
        assert raw.exists()
        seen.append(True)
        return original(*args)

    monkeypatch.setattr(runner, "collect_recovery_experiment", collect)
    row = runner.score_persisted_cell(
        selected,
        registry[selected["condition"]["scenario_id"]],
        protocol,
        raw,
    )
    assert seen and row.diagnostics["recovery_output_persisted_before_hidden_truth_join"]


def test_genuine_failure_is_distinct_and_terminal(tmp_path, protocol, registry, config):
    class Broken(PipelineClient):
        def model_metadata(self):
            raise RuntimeError("runtime unavailable")

    selected = cell(protocol, "aster-v01-scenario-002", 0, 7701)
    row, _ = run_and_score(tmp_path, selected, registry, protocol, config, Broken())
    assert row.status == "EXECUTION_FAILURE"
    assert row.outcome == "EXECUTION_FAILURE"
    assert row.execution_failure_reason == "RuntimeError: runtime unavailable"
    assert row.method_boundary_reason is None


def test_checkpoint_loading_preserves_success_and_failure(
    tmp_path, protocol, registry, config
):
    success_cell = cell(protocol, "aster-v01-scenario-002", 0, 7701)
    failed_cell = cell(protocol, "aster-v01-scenario-002", 0, 7701, "no_counterfactual_validation")
    success, _ = run_and_score(tmp_path / "a", success_cell, registry, protocol, config)

    class Broken(PipelineClient):
        def model_metadata(self):
            raise RuntimeError("preserve me")

    failed, _ = run_and_score(tmp_path / "b", failed_cell, registry, protocol, config, Broken())
    cells_dir = tmp_path / "run" / "cells"
    runner.atomic_create_json(cells_dir / (digest(success.cell_id) + ".json"), success.model_dump(mode="json"))
    runner.atomic_create_json(cells_dir / (digest(failed.cell_id) + ".json"), failed.model_dump(mode="json"))
    loaded = runner.load_completed_rows(tmp_path / "run", runner.planned_cells(protocol))
    assert loaded[success.cell_id].status == "SUCCESS"
    assert loaded[failed.cell_id].status == "EXECUTION_FAILURE"


def test_existing_recovery_output_can_be_scored_without_rerun(
    tmp_path, protocol, registry, config
):
    selected = cell(protocol, "aster-v01-scenario-003", 0, 7701)
    row, raw = run_and_score(tmp_path, selected, registry, protocol, config)
    second = runner.score_persisted_cell(
        selected,
        registry[selected["condition"]["scenario_id"]],
        protocol,
        raw,
    )
    assert second.metrics == row.metrics
    assert len(list((tmp_path / "attempts" / digest(selected["cell_id"])).glob("*.start.json"))) == 1


def test_recoverability_surface_has_all_twenty_frozen_groups(
    tmp_path, protocol, registry, config
):
    selected = cell(protocol, "aster-v01-scenario-003", 0, 7701)
    row, _ = run_and_score(tmp_path, selected, registry, protocol, config)
    surface = runner.recoverability_surface([row], protocol)
    assert len(surface) == 20
    assert surface["loss=0|cad=1"]["runs"] == 1
    assert surface["loss=60|cad=3"]["runs"] == 0


def test_bootstrap_and_serialization_are_reproducible(protocol):
    assert bootstrap_weights(protocol) == bootstrap_weights(json.loads(json.dumps(protocol)))
    assert canonical_json({"cells": runner.planned_cells(protocol)}) == canonical_json(
        {"cells": runner.planned_cells(json.loads(json.dumps(protocol)))}
    )


def test_atomic_create_refuses_to_replace_terminal_evidence(tmp_path):
    target = tmp_path / "record.json"
    runner.atomic_create_json(target, {"value": 1})
    with pytest.raises(FileExistsError):
        runner.atomic_create_json(target, {"value": 2})
    assert json.loads(target.read_text()) == {"value": 1}


def test_tracked_baseline_fallback_has_all_five_methods():
    summary = tracked_baseline_summary(
        runner.ROOT / "reports/milestones/week7_baseline_results.md"
    )
    assert len(summary) == 5
    assert summary["full_descendant_deletion"]["oracle"] is True
    assert summary["source_only_deletion"]["metrics"]["security_restoration_rate"] == 0.3333
