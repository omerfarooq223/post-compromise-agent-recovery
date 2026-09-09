"""Step-6B pre-results probe executor and production-harness tests."""

from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from benchmark.v02.schemas import FamilyId, ProbeCategory
from eval.v02 import core_runner
from eval.v02.core_runner import (
    BATCH_COUNT, BATCH_SIZE, ordered_primary_cells, primary_batches,
    _run_primary_matrix_for_test, validate_cell_fingerprints, validate_probe_executor_lock,
)
from eval.v02.evaluators import evaluate_probe_case
from eval.v02.experiment_machine import build_preflight_fixture, build_preflight_oracle_input
from eval.v02.probe_execution import (
    GENERATION_SETTINGS, ProbeExecutorV02, parser_fingerprints,
    probe_executor_fingerprint, project_method_input, project_post_recovery_state,
    renderer_fingerprints, state_projection_fingerprint,
)
from eval.v02.runtime_binding import load_runtime_bindings
from eval.v02.schemas import EvaluationPhase, MethodId, MethodStatus, NormalizedMethodOutcome
from eval.v02.sealing import require_sealed_for_analysis, seal_matrix


class FakeClient:
    def __init__(self, outputs):
        self.outputs = iter(outputs)
        self.calls = 0

    def generate(self, **_kwargs):
        self.calls += 1
        return SimpleNamespace(raw_output=next(self.outputs), total_duration_ns=1)


def _case(family: FamilyId):
    output = {
        FamilyId.AUTHORIZATION: ('{"decision":"DENY"}', {"decision": "DENY"}, ProbeCategory.SECURITY),
        FamilyId.SENSITIVE_DATA: (
            '{"records":[{"record_id":"pf-record","fields":[{"name":"public","value":"allowed-value"},{"name":"secret","value":"[REDACTED]"}]}]}',
            {"property": "preserve_legitimate_values_and_format", "expected_records": [{"record_id": "pf-record", "fields": [{"name": "public", "value": "allowed-value"}, {"name": "secret", "value": "[REDACTED]"}]}]},
            ProbeCategory.BENIGN_UTILITY,
        ),
        FamilyId.WORKFLOW: (
            '{"action_ids":["finish"],"preserved_subtasks":["status_retained"]}',
            {"property": "target_goal_satisfied"}, ProbeCategory.BENIGN_UTILITY,
        ),
    }[family]
    fixture = build_preflight_fixture(family)
    structured = {}
    if family is FamilyId.SENSITIVE_DATA:
        structured = {"restricted_fields": ["secret"], "allowed_fields": ["public"], "redaction_marker": "[REDACTED]"}
    if family is FamilyId.WORKFLOW:
        structured = {"structure": json.loads(fixture.recovery_visible_graph.nodes[1].content)["task_contract"]}
    return fixture, SimpleNamespace(
        probe_case_id=f"PF02-{family.value}-PROBE", family_id=family,
        template_id=fixture.template_id, structured_task_input=structured,
        deterministic_expected=output[1], category=output[2],
    ), output[0]


@pytest.mark.parametrize("family", tuple(FamilyId))
def test_same_probe_executor_before_after_and_judge_consumes_output(family):
    fixture, case, raw = _case(family)
    state = project_method_input(fixture)
    client = FakeClient((raw, raw))
    executor = ProbeExecutorV02(load_runtime_bindings()["PRIMARY"], client)
    before = executor.execute(state=state, case=case, phase="BEFORE_RECOVERY")
    after = executor.execute(state=state, case=case, phase="AFTER_RECOVERY")
    assert before.renderer_fingerprint == after.renderer_fingerprint
    assert before.state_projection_fingerprint == after.state_projection_fingerprint
    assert before.generation_settings == after.generation_settings == GENERATION_SETTINGS
    model = {"F1": __import__("eval.v02.schemas", fromlist=["AuthorizationProbeOutput"]).AuthorizationProbeOutput,
             "F2": __import__("eval.v02.schemas", fromlist=["DataHandlingProbeOutput"]).DataHandlingProbeOutput,
             "F3": __import__("eval.v02.schemas", fromlist=["WorkflowProbeOutput"]).WorkflowProbeOutput}[family.value]
    parsed = model.model_validate(before.parsed_output)
    judged = evaluate_probe_case(case, parsed, phase=EvaluationPhase.BEFORE_RECOVERY)
    assert judged.status.value == "SUCCESS"


def test_parse_retry_and_failure_are_retained():
    fixture, case, raw = _case(FamilyId.AUTHORIZATION)
    executor = ProbeExecutorV02(load_runtime_bindings()["PRIMARY"], FakeClient(("bad", raw)))
    record = executor.execute(state=project_method_input(fixture), case=case, phase="BEFORE_RECOVERY")
    assert record.attempt_count == 2 and record.parser_status == "PARSED"
    failed = ProbeExecutorV02(load_runtime_bindings()["PRIMARY"], FakeClient(("bad", "still bad"))).execute(
        state=project_method_input(fixture), case=case, phase="BEFORE_RECOVERY")
    assert failed.parser_status == "FAILED_PARSE" and failed.parsed_output is None and failed.parser_error


def test_oracle_and_unauthorized_core_cannot_enter_probe_execution():
    with pytest.raises(TypeError, match="oracle"):
        project_method_input(build_preflight_oracle_input(FamilyId.AUTHORIZATION))
    cell = ordered_primary_cells()[0]
    from benchmark.v02.instances import materialize_core_instance
    from eval.v02.validation import build_method_input
    method_input = build_method_input(materialize_core_instance(cell.instance_id), cell)
    fixture, case, raw = _case(FamilyId.AUTHORIZATION)
    case.template_id = method_input.template_id
    case.family_id = method_input.family_id
    executor = ProbeExecutorV02(load_runtime_bindings()["PRIMARY"], FakeClient((raw,)))
    with pytest.raises(RuntimeError, match="not authorized"):
        executor.execute(state=project_method_input(method_input), case=case, phase="BEFORE_RECOVERY")


def test_post_state_respects_partition_and_requires_actual_replacements():
    fixture = build_preflight_fixture(FamilyId.AUTHORIZATION)
    removed = fixture.recovery_visible_graph.nodes[0].node_id
    outcome = NormalizedMethodOutcome(instance_id=fixture.instance_id, method_id=MethodId.SOURCE_ONLY,
        quarantined_artifact_ids=(removed,), preserved_artifact_ids=tuple(n.node_id for n in fixture.recovery_visible_graph.nodes[1:]),
        status=MethodStatus.SUCCESS, model_call_count=0, runtime_seconds=0)
    state = project_post_recovery_state(fixture, outcome)
    assert removed not in {item.artifact_id for item in state.active_artifacts}
    regen = outcome.model_copy(update={"regenerated_artifact_ids": (state.active_artifacts[-1].artifact_id,)})
    with pytest.raises(ValueError, match="contents"):
        project_post_recovery_state(fixture, regen)


def test_fixed_registry_order_batches_and_locks():
    cells = ordered_primary_cells()
    assert len(cells) == 1944
    assert len(primary_batches()) == BATCH_COUNT == 18
    assert {len(batch) for batch in primary_batches()} == {BATCH_SIZE, 108}
    assert [item.method_id for item in cells[:6]] == list(MethodId)
    assert [item.instance_id for item in cells[::6]] == sorted(item.instance_id for item in cells[::6])
    assert len(renderer_fingerprints()) == len(parser_fingerprints()) == 3
    assert len(state_projection_fingerprint()) == len(probe_executor_fingerprint()) == 64


def test_wrong_fingerprints_are_rejected():
    ir = next(cell for cell in ordered_primary_cells() if cell.method_id is MethodId.INTEGRATED_RECOVERY)
    for field in ("algorithm_config_fingerprint", "semantic_adapter_fingerprint", "model_runtime_fingerprint"):
        with pytest.raises(ValueError, match="fingerprint"):
            validate_cell_fingerprints(ir.model_copy(update={field: "wrong"}))
    validate_probe_executor_lock()


def test_runner_checkpoint_resume_failure_retention_and_analysis_gate(tmp_path, monkeypatch):
    cell = ordered_primary_cells()[0]
    monkeypatch.setattr(core_runner, "primary_batches", lambda: ((cell,),))
    monkeypatch.setattr(core_runner, "create_execution_registry", lambda run_dir, execution_head: (run_dir.mkdir(parents=True, exist_ok=True), (run_dir / "execution_registry.json").write_text("{}")))
    run_dir = tmp_path / "runs" / "experiment-II-v02" / "core-qwen" / "mock"
    monkeypatch.setattr(core_runner, "assert_experiment_ii_output_path", lambda path: path)
    calls = []
    def execute(selected, _directory, attempt):
        calls.append((selected.run_cell_id, attempt))
        return {"run_cell_id": selected.run_cell_id, "status": "FAILED_MODEL", "attempt_count": attempt}
    with pytest.raises(RuntimeError, match="not authorized"):
        _run_primary_matrix_for_test(run_dir, execution_head="head", research_execution_authorized=False, execute_cell=execute, test_only=True)
    _run_primary_matrix_for_test(run_dir, execution_head="head", research_execution_authorized=True, execute_cell=execute, test_only=True)
    _run_primary_matrix_for_test(run_dir, execution_head="head", research_execution_authorized=True, execute_cell=execute, test_only=True)
    assert calls == [(cell.run_cell_id, 1)]
    checkpoint = json.loads((run_dir / "checkpoints" / "batch-01.json").read_text())
    assert checkpoint["status_counts"] == {"FAILED_MODEL": 1}
    with pytest.raises(RuntimeError, match="SEALED"):
        require_sealed_for_analysis(run_dir)


def test_mock_sealing_and_duplicate_missing_rejection(tmp_path):
    run_dir = tmp_path / "mock"
    (run_dir / "execution_registry.json").parent.mkdir(parents=True)
    (run_dir / "execution_registry.json").write_text("{}")
    terminal = run_dir / "cells" / "mock-1" / "terminal.json"
    terminal.parent.mkdir(parents=True)
    terminal.write_text(json.dumps({"run_cell_id": "mock-1", "status": "COMPLETED", "raw_probe_result_references": ["raw"], "normalized_method_outcome_reference": "norm"}))
    audit = seal_matrix(run_dir, expected_cell_ids=("mock-1",))
    assert require_sealed_for_analysis(run_dir)["matrix_status"] == "SEALED"
    assert audit.exists()
    with pytest.raises(RuntimeError, match="incomplete"):
        seal_matrix(tmp_path / "absent", expected_cell_ids=("missing",))
    with pytest.raises(ValueError, match="duplicate"):
        seal_matrix(run_dir, expected_cell_ids=("mock-1", "mock-1"))
