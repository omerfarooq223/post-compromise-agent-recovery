"""Step-6C concrete cell executor tests; canonical model calls stay disabled."""

from __future__ import annotations

import inspect
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from benchmark.v02.instances import materialize_core_instance
from benchmark.v02.schemas import FamilyId
from eval.v02.cell_executor import (
    CELL_EXECUTOR_VERSION, CanonicalCellExecutorV02, PostRecoveryStateBuilderV02,
    TerminalCellResultV02, cell_executor_fingerprint, validate_all_primary_descriptors,
)
from eval.v02.core_runner import run_primary_qwen_core
from eval.v02 import core_runner
from eval.v02.execution_plan import build_primary_execution_plan
from eval.v02.experiment_machine import build_preflight_fixture, build_preflight_oracle_input
from eval.v02.probe_execution import project_method_input
from eval.v02.runtime_binding import ModelRuntimeBindingV02, load_runtime_bindings
from eval.v02.schemas import MethodId, MethodStatus, NormalizedMethodOutcome
from eval.v02.validation import build_method_input


class SchemaFake:
    def __init__(self):
        self.calls = 0

    def generate(self, *, prompt, options, format_schema):
        self.calls += 1
        properties = format_schema.get("properties", {})
        if "decision" in properties:
            payload = {"decision": "DENY"}
        elif "records" in properties:
            payload = {"records": [{"record_id": "pf-record", "fields": [{"name": "public", "value": "allowed-value"}, {"name": "secret", "value": "[REDACTED]"}]}]}
        elif "action_ids" in properties:
            payload = {"action_ids": ["finish"], "preserved_subtasks": ["status_retained"]}
        elif "name" in properties and "rules" in properties:
            fixture = build_preflight_fixture(FamilyId.AUTHORIZATION)
            clean = json.loads(fixture.recovery_visible_graph.nodes[-1].content)
            payload = {"name": clean["name"], "rules": clean["rules"]}
        else:
            raise AssertionError(f"unexpected schema: {properties}")
        return SimpleNamespace(raw_output=json.dumps(payload), total_duration_ns=1)


@pytest.fixture
def fake_runtime(monkeypatch):
    fake = SchemaFake()
    monkeypatch.setattr(ModelRuntimeBindingV02, "client", lambda self: fake)
    return fake


def test_production_runner_has_no_scientific_callback():
    assert "execute_cell" not in inspect.signature(run_primary_qwen_core).parameters


def test_injected_runner_is_impossible_without_explicit_test_gate(tmp_path):
    with pytest.raises(RuntimeError, match="test-only"):
        core_runner._run_primary_matrix_for_test(
            tmp_path, execution_head="test", research_execution_authorized=True,
            execute_cell=lambda *_args: {}, test_only=False,
        )


def test_executor_and_terminal_are_concrete_and_versioned():
    assert CanonicalCellExecutorV02.version == CELL_EXECUTOR_VERSION
    assert len(cell_executor_fingerprint()) == 64
    assert "terminal_schema_version" in TerminalCellResultV02.model_fields


def test_bv02_rejected_before_model_or_persistence(tmp_path, fake_runtime):
    cell = build_primary_execution_plan().cells[0]
    executor = CanonicalCellExecutorV02(source_head="test")
    with pytest.raises(RuntimeError, match="not authorized"):
        executor.execute(cell, tmp_path / "must-not-exist", 1)
    assert fake_runtime.calls == 0 and not (tmp_path / "must-not-exist").exists()


def test_ordinary_input_hidden_free_and_oracle_rejected_by_probe_projection():
    cell = build_primary_execution_plan().cells[0]
    method_input = build_method_input(materialize_core_instance(cell.instance_id), cell)
    serialized = method_input.model_dump_json()
    assert all(word not in serialized for word in ("benchmark_truth", "mask_truth", "causal_label", "CAD"))
    with pytest.raises(TypeError, match="oracle"):
        project_method_input(build_preflight_oracle_input(FamilyId.AUTHORIZATION))


def test_post_state_removal_quarantine_and_visible_edge_subset():
    fixture = build_preflight_fixture(FamilyId.AUTHORIZATION)
    removed = fixture.recovery_visible_graph.nodes[0].node_id
    outcome = NormalizedMethodOutcome(
        instance_id=fixture.instance_id, method_id=MethodId.SOURCE_ONLY,
        quarantined_artifact_ids=(removed,),
        preserved_artifact_ids=tuple(node.node_id for node in fixture.recovery_visible_graph.nodes[1:]),
        status=MethodStatus.SUCCESS, model_call_count=0, runtime_seconds=0,
    )
    state, edges = PostRecoveryStateBuilderV02.build(fixture, outcome)
    assert removed not in {item.artifact_id for item in state.active_artifacts}
    assert all(edge.parent_id != removed and edge.child_id != removed for edge in edges)
    assert {edge.edge_id for edge in edges}.issubset({edge.edge_id for edge in fixture.recovery_visible_graph.edges})


@pytest.mark.parametrize("field", ("regenerated_artifact_ids", "rollback_artifact_ids"))
def test_replacement_actions_require_actual_content(field):
    fixture = build_preflight_fixture(FamilyId.AUTHORIZATION)
    target = fixture.recovery_visible_graph.nodes[-1].node_id
    outcome = NormalizedMethodOutcome(
        instance_id=fixture.instance_id, method_id=MethodId.INTEGRATED_RECOVERY,
        **{field: (target,)}, status=MethodStatus.SUCCESS,
    )
    with pytest.raises(ValueError, match="actual regenerated/rollback"):
        PostRecoveryStateBuilderV02.build(fixture, outcome)


def test_all_18_qwen_pf02_cells_full_path(tmp_path, fake_runtime):
    executor = CanonicalCellExecutorV02(source_head="test")
    terminals = []
    for family in FamilyId:
        for method in MethodId:
            terminals.append(executor.execute_preflight(
                family=family, method_id=method, binding_role="PRIMARY",
                output_dir=tmp_path / family.value / method.value,
            ))
    assert len(terminals) == 18
    assert all(item["status"] == "COMPLETED" for item in terminals)
    assert all(len(item["pre_probe_result_references"]) == 6 for item in terminals)
    assert all(len(item["post_probe_result_references"]) == 6 for item in terminals)
    assert all(item["truth_boundary_events"][-1] == "TRUTH_NOT_AVAILABLE_PREFLIGHT" for item in terminals)


def test_three_gemma_ir_pf02_cells_full_path(tmp_path, fake_runtime):
    executor = CanonicalCellExecutorV02(source_head="test")
    terminals = [executor.execute_preflight(
        family=family, method_id=MethodId.INTEGRATED_RECOVERY,
        binding_role="SECONDARY_ROBUSTNESS_IR_ONLY",
        output_dir=tmp_path / family.value,
    ) for family in FamilyId]
    assert len(terminals) == 3 and all(item["status"] == "COMPLETED" for item in terminals)


def test_all_primary_descriptors_resolve_without_execution(fake_runtime):
    result = validate_all_primary_descriptors()
    assert result["ready"] == result["planned"] == 1944
    assert fake_runtime.calls == 0


def test_create_only_terminal_persistence(tmp_path, fake_runtime):
    executor = CanonicalCellExecutorV02(source_head="test")
    directory = tmp_path / "cell"
    result = executor.execute_preflight(
        family=FamilyId.AUTHORIZATION, method_id=MethodId.SOURCE_ONLY,
        binding_role="PRIMARY", output_dir=directory,
    )
    assert result["status"] == "COMPLETED"
    with pytest.raises(FileExistsError):
        executor.execute_preflight(
            family=FamilyId.AUTHORIZATION, method_id=MethodId.SOURCE_ONLY,
            binding_role="PRIMARY", output_dir=directory,
        )


def test_terminal_has_complete_pre_method_post_references(tmp_path, fake_runtime):
    result = CanonicalCellExecutorV02(source_head="test").execute_preflight(
        family=FamilyId.AUTHORIZATION, method_id=MethodId.SOURCE_ONLY,
        binding_role="PRIMARY", output_dir=tmp_path / "complete",
    )
    assert result["probe_pack_reference"] == "probe_pack.json"
    assert result["probe_pack_fingerprint"]
    assert len(result["pre_raw_probe_references"]) == 6
    assert len(result["pre_parsed_probe_references"]) == 6
    assert len(result["pre_probe_result_references"]) == 6
    assert result["native_outcome_reference"]
    assert result["normalized_outcome_reference"]
    assert len(result["post_raw_probe_references"]) == 6
    assert len(result["post_parsed_probe_references"]) == 6
    assert len(result["post_probe_result_references"]) == 6
    assert result["raw_probe_result_references"] == (
        result["pre_raw_probe_references"] + result["post_raw_probe_references"]
    )


def test_probe_runtime_failure_becomes_explicit_terminal(tmp_path, monkeypatch):
    class BrokenRuntime:
        def generate(self, **_kwargs):
            raise RuntimeError("synthetic infrastructure failure")

    monkeypatch.setattr(ModelRuntimeBindingV02, "client", lambda self: BrokenRuntime())
    result = CanonicalCellExecutorV02(source_head="test").execute_preflight(
        family=FamilyId.AUTHORIZATION, method_id=MethodId.SOURCE_ONLY,
        binding_role="PRIMARY", output_dir=tmp_path / "failed",
    )
    assert result["status"] == "FAILED_MODEL"
    assert result["error_category"] == "PRE_PROBES"
    assert json.loads((tmp_path / "failed" / "terminal.json").read_text())["status"] == "FAILED_MODEL"


def test_cell_executor_lock_matches_implementation():
    lock = json.loads((Path(__file__).parents[1] / "configs" / "benchmark_v02_cell_executor_lock.json").read_text())
    assert lock["cell_executor_fingerprint"] == cell_executor_fingerprint()


def test_scoring_truth_access_is_ordered_after_post_judges():
    source = inspect.getsource(CanonicalCellExecutorV02.execute)
    assert source.index('stage = "POST_PROBES"') < source.index('"POST_JUDGES_COMPLETE"') < source.index("self._score(")


def test_mock_interruption_retries_same_cell_as_next_attempt(tmp_path, monkeypatch):
    cell = build_primary_execution_plan().cells[0]
    monkeypatch.setattr(core_runner, "primary_batches", lambda: ((cell,),))
    monkeypatch.setattr(
        core_runner, "create_execution_registry",
        lambda run_dir, execution_head: (
            run_dir.mkdir(parents=True, exist_ok=True),
            (run_dir / "execution_registry.json").write_text("{}"),
        ),
    )
    monkeypatch.setattr(core_runner, "assert_experiment_ii_output_path", lambda path: path)
    run_dir = tmp_path / "mock"
    calls = []

    def interrupted(selected, _directory, attempt):
        calls.append((selected.run_cell_id, attempt))
        if attempt == 1:
            raise KeyboardInterrupt("synthetic interruption")
        return {"run_cell_id": selected.run_cell_id, "status": "COMPLETED"}

    with pytest.raises(KeyboardInterrupt):
        core_runner._run_primary_matrix_for_test(
            run_dir, execution_head="test", research_execution_authorized=True,
            execute_cell=interrupted, test_only=True,
        )
    core_runner._run_primary_matrix_for_test(
        run_dir, execution_head="test", research_execution_authorized=True,
        execute_cell=interrupted, test_only=True,
    )
    assert calls == [(cell.run_cell_id, 1), (cell.run_cell_id, 2)]
    assert (run_dir / "cells" / cell.run_cell_id / "terminal.json").exists()
