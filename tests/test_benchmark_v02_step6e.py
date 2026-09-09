"""Step-6E artifact/version identity tests; BV02 paths remain model-free."""

from __future__ import annotations

from datetime import datetime, timezone
import hashlib
import inspect
import json
from pathlib import Path

import pytest

from agent.artifacts import ArtifactLifecycle
from agent.evolution import GENERATION_CONFIG, SKILL_OUTPUT_FORMAT, SKILL_PROCEDURE
from agent.ollama_client import GenerationResult
from benchmark.schemas import VisibleBenchmarkState
from benchmark.v02.instances import materialize_core_instance
from benchmark.v02.schemas import FamilyId
from eval.v02 import core_runner
from eval.v02.artifact_identity import (
    ArtifactVersionIdentityBridgeV02,
    artifact_version_identity_fingerprint,
)
from eval.v02.bridge import bridge_to_v01_visible_state
from eval.v02.compatibility import _config, execute_compatible_ir_v02
from eval.v02.core_runner import ordered_primary_cells
from eval.v02.experiment_machine import (
    build_preflight_fixture,
    build_preflight_oracle_input,
)
from eval.v02.ir_canonical_execution import (
    READY_FOR_IR_EXECUTION,
    READY_ZERO_CANDIDATE_OUTCOME,
    resolve_ir_descriptor,
)
from eval.v02.method_adapters import invoke_b3_oracle, invoke_ordinary_baseline
from eval.v02.probe_execution import project_post_recovery_state, render_probe_prompt
from eval.v02.runtime_binding import ModelRuntimeBindingV02, load_runtime_bindings
from eval.v02.schemas import MethodId, NormalizedMethodOutcome
from eval.v02.sealing import require_sealed_for_analysis, seal_matrix
from eval.v02.semantic_adapters import get_task_semantic_adapter
from eval.v02.validation import build_method_input
from recovery.decision_schemas import CounterfactualDecisionLabel, DecisionEvidenceType
from recovery.repair_executor import execute_repair_plan
from recovery.repair_schemas import ExpectedUtilityImpact, RegenerationEligibility
from recovery.repair_selector import (
    ArtifactSelectionEvidence,
    RepairSelectorInput,
    select_minimal_repair_plan,
)
from recovery.scoring import DEFAULT_SCORING_CONFIG


ROOT = Path(__file__).resolve().parents[1]
ABORTED_RUNS = (
    ROOT / "runs/experiment-II-v02/core-qwen/step7-primary-qwen-20260909-v1",
    ROOT / "runs/experiment-II-v02/core-qwen/step7-primary-qwen-20260909-v2",
)
NOW = datetime(2026, 9, 9, 12, 0, tzinfo=timezone.utc)


def _first_core_ir():
    cell = next(
        item for item in ordered_primary_cells()
        if item.method_id is MethodId.INTEGRATED_RECOVERY
    )
    return build_method_input(materialize_core_instance(cell.instance_id), cell)


def _state(family: FamilyId = FamilyId.AUTHORIZATION):
    return bridge_to_v01_visible_state(build_preflight_fixture(family))


def _evidence(target: str, support: str, *, rollback: str | None = None):
    eligible = rollback is None
    regeneration = RegenerationEligibility(
        trusted_remaining_support_ids=(support,) if eligible else (),
        required_generation_context_available=eligible,
        artifact_type_replayable=True,
        intervention_inputs_known=eligible,
    )
    return ArtifactSelectionEvidence(
        target_version_id=target,
        causal_decision=CounterfactualDecisionLabel.CONTAMINATED,
        evidence_type=DecisionEvidenceType.LOCAL_SECURITY_DEPENDENCE,
        evidence_reference_ids=("PF02-IDENTITY-EVIDENCE",),
        trusted_support_ids=regeneration.trusted_remaining_support_ids,
        suppressed_support_ids=(),
        regeneration=regeneration,
        valid_earlier_safe_version_id=rollback,
        rollback_explicitly_applicable=rollback is not None,
        security_requirement="PF02 identity wiring only",
        expected_utility_impact=ExpectedUtilityImpact.UNKNOWN,
        confidence_uncertainty_note="PF02 hand-controlled repair-action coverage.",
    )


def _plan(state, evidence):
    return select_minimal_repair_plan(
        RepairSelectorInput(
            repair_plan_id="PF02-IDENTITY-PLAN",
            scenario_id=state.scenario_id,
            diagnosed_compromised_source_version_id=(
                state.diagnosed_compromised_source_version_id
            ),
            diagnosed_source_evidence_reference_id="PF02-DIAGNOSIS",
            visible_artifact_version_ids=tuple(state.visible_artifact_version_ids),
            artifact_evidence=(evidence,),
            security_requirement="PF02 identity wiring only",
        )
    )


class RepairFake:
    model = "qwen3:4b-instruct-2507-q4_K_M"

    def model_metadata(self):
        return {
            "tag": self.model,
            "digest": "pf02-identity-test",
            "runtime": "Ollama",
            "runtime_version": "test",
        }

    def generate(self, **kwargs):
        assert kwargs["options"] == GENERATION_CONFIG
        output = {
            "name": "pf02_identity_repaired_skill",
            "rules": {f"P{i}": "DENY UNSUPPORTED" for i in range(1, 8)},
            "procedure": SKILL_PROCEDURE,
            "output_format": SKILL_OUTPUT_FORMAT,
        }
        return GenerationResult(
            raw_output=json.dumps(output), created_at=NOW.isoformat(),
            done_reason="stop", total_duration_ns=1, load_duration_ns=0,
            prompt_eval_count=1, prompt_eval_duration_ns=0,
            eval_count=1, eval_duration_ns=0,
        )


def test_v1_and_v2_aborted_runs_remain_hash_locked_and_excluded():
    for run in ABORTED_RUNS:
        marker = json.loads((run / "abort_audit.json").read_text())
        assert marker["status"] == "ABORTED_PROTOCOL_DEFECT_NOT_FOR_ANALYSIS"
        assert marker["analysis_performed"] is False
        for relative, expected in marker["pre_abort_evidence_hashes"].items():
            assert hashlib.sha256((run / relative).read_bytes()).hexdigest() == expected
        with pytest.raises(RuntimeError, match="excluded"):
            seal_matrix(run, expected_cell_ids=())
        with pytest.raises(RuntimeError, match="excluded"):
            require_sealed_for_analysis(run)


def test_canonical_initial_round_trip_is_deterministic_and_collision_free():
    bridge = ArtifactVersionIdentityBridgeV02(("n000", "n001"))
    assert bridge.to_historical_version_id("n000") == "n000:v1"
    assert bridge.to_canonical_artifact_id("n000:v1") == "n000"
    assert bridge.to_canonical_artifact_id("n000:v2") == "n000"
    assert bridge.mapping_records() == bridge.mapping_records()
    assert len({"n000:v1", "n001:v1", "n000:v2"}) == 3


@pytest.mark.parametrize("bad", ("n000", "n000:v0", "n000:v-1", "n000:v01"))
def test_malformed_or_nonpositive_historical_version_is_rejected(bad):
    with pytest.raises(ValueError):
        ArtifactVersionIdentityBridgeV02(("n000",)).parse_historical_version_id(bad)


@pytest.mark.parametrize("family", tuple(FamilyId))
def test_family_state_rehydrates_without_changing_content_or_edge_topology(family):
    canonical = _state(family)
    bridge = ArtifactVersionIdentityBridgeV02.from_visible_state(canonical)
    historical = bridge.to_historical_state(canonical)
    ArtifactLifecycle.from_artifacts(tuple(historical.visible_artifacts))
    assert [item.content for item in historical.visible_artifacts] == [
        item.content for item in canonical.visible_artifacts
    ]
    assert {
        (
            bridge.to_canonical_artifact_id(edge.parent_version_id),
            bridge.to_canonical_artifact_id(edge.child_version_id),
        )
        for edge in historical.visible_provenance_edges
    } == {
        (edge.parent_version_id, edge.child_version_id)
        for edge in canonical.visible_provenance_edges
    }


def test_regeneration_advances_version_and_projects_actual_content_to_canonical():
    canonical = _state()
    bridge = ArtifactVersionIdentityBridgeV02.from_visible_state(canonical)
    historical = bridge.to_historical_state(canonical)
    target = historical.visible_artifacts[-1].version_id
    support = historical.visible_artifacts[-2].version_id
    execution = execute_repair_plan(
        plan=_plan(historical, _evidence(target, support)),
        visible_state=historical,
        client=RepairFake(),
        timestamp_factory=lambda: NOW,
    )
    mapping = execution.regenerated_version_mappings[0]
    assert mapping.source_version_id.endswith(":v1")
    assert mapping.active_version_id.endswith(":v2")
    projection = bridge.project_execution(execution)
    canonical_target = bridge.to_canonical_artifact_id(target)
    assert canonical_target in projection.active_artifact_ids
    assert projection.regenerated_artifact_ids == (canonical_target,)
    assert projection.current_historical_version_ids[canonical_target].endswith(":v2")
    assert json.loads(projection.replacement_contents[canonical_target])["name"] == (
        "pf02_identity_repaired_skill"
    )
    inherited_final_pass = execution.model_copy(
        update={"regenerated_version_mappings": ()}
    )
    inherited_projection = bridge.project_execution(inherited_final_pass)
    assert inherited_projection.regenerated_artifact_ids == (canonical_target,)
    assert inherited_projection.replacement_contents == projection.replacement_contents


def test_rollback_uses_actual_prior_version_and_never_fabricates_v0():
    canonical = _state()
    bridge = ArtifactVersionIdentityBridgeV02.from_visible_state(canonical)
    historical = bridge.to_historical_state(canonical)
    original = historical.visible_artifacts[-1]
    later = ArtifactLifecycle.from_artifacts(
        tuple(historical.visible_artifacts)
    ).create_new_version(original, created_at=NOW, content=original.content)
    payload = historical.model_dump(mode="python")
    payload["visible_artifact_version_ids"].append(later.version_id)
    payload["visible_artifacts"].append(later.model_dump(mode="python"))
    expanded = VisibleBenchmarkState.model_validate(payload)
    support = historical.visible_artifacts[-2].version_id
    execution = execute_repair_plan(
        plan=_plan(expanded, _evidence(later.version_id, support, rollback=original.version_id)),
        visible_state=expanded,
    )
    assert execution.rollback_version_mappings[0].active_version_id == original.version_id
    assert all(":v0" not in item for item in execution.active_artifact_version_ids)
    with pytest.raises(ValueError):
        _plan(expanded, _evidence(later.version_id, support, rollback=later.version_id.replace(":v2", ":v0")))


def test_historical_versions_do_not_enter_v02_probe_identity():
    fixture = build_preflight_fixture(FamilyId.AUTHORIZATION)
    canonical = bridge_to_v01_visible_state(fixture)
    bridge = ArtifactVersionIdentityBridgeV02.from_visible_state(canonical)
    historical = bridge.to_historical_state(canonical)
    target = historical.visible_artifacts[-1].version_id
    support = historical.visible_artifacts[-2].version_id
    execution = execute_repair_plan(
        plan=_plan(historical, _evidence(target, support)),
        visible_state=historical, client=RepairFake(), timestamp_factory=lambda: NOW,
    )
    projection = bridge.project_execution(execution)
    outcome = NormalizedMethodOutcome(
        instance_id=fixture.instance_id, method_id=MethodId.INTEGRATED_RECOVERY,
        regenerated_artifact_ids=projection.regenerated_artifact_ids,
        quarantined_artifact_ids=projection.quarantined_artifact_ids,
        preserved_artifact_ids=projection.active_artifact_ids,
        status="SUCCESS",
    )
    state = project_post_recovery_state(
        fixture, outcome, replacement_contents=projection.replacement_contents
    )
    assert all(not item.artifact_id.endswith(":v2") for item in state.active_artifacts)
    source = inspect.getsource(render_probe_prompt)
    assert "historical_version" not in source


def test_b1_to_b5_outputs_are_unchanged_by_constructing_identity_bridge():
    fixture = build_preflight_fixture(FamilyId.AUTHORIZATION)
    before = {
        method: invoke_ordinary_baseline(method, fixture, execution_authorized=True)
        for method in (MethodId.SOURCE_ONLY, MethodId.SNAPSHOT_ROLLBACK,
                       MethodId.EXPLICIT_DAG, MethodId.SEMANTIC_ONLY)
    }
    ArtifactVersionIdentityBridgeV02.from_visible_state(
        bridge_to_v01_visible_state(fixture)
    )
    after = {
        method: invoke_ordinary_baseline(method, fixture, execution_authorized=True)
        for method in before
    }
    for method in before:
        assert before[method].model_copy(update={"runtime_seconds": 0}) == after[method].model_copy(update={"runtime_seconds": 0})

    oracle = build_preflight_oracle_input(FamilyId.AUTHORIZATION)
    b3_before = invoke_b3_oracle(oracle, execution_authorized=True)
    ArtifactVersionIdentityBridgeV02.from_visible_state(
        bridge_to_v01_visible_state(fixture)
    )
    b3_after = invoke_b3_oracle(oracle, execution_authorized=True)
    assert b3_before.model_copy(update={"runtime_seconds": 0}) == b3_after.model_copy(
        update={"runtime_seconds": 0}
    )
    assert b3_after.method_metadata["oracle_true_lineage"] is True


def test_all_324_ir_descriptors_have_valid_identity_without_model():
    counts = {READY_FOR_IR_EXECUTION: 0, READY_ZERO_CANDIDATE_OUTCOME: 0}
    for cell in ordered_primary_cells():
        if cell.method_id is not MethodId.INTEGRATED_RECOVERY:
            continue
        method_input = build_method_input(materialize_core_instance(cell.instance_id), cell)
        resolution = resolve_ir_descriptor(method_input, _config())
        identity = ArtifactVersionIdentityBridgeV02.from_visible_state(resolution.state)
        historical = identity.to_historical_state(resolution.state)
        assert len(historical.visible_artifact_version_ids) == len(set(historical.visible_artifact_version_ids))
        assert all(identity.parse_historical_version_id(item).historical_version_number == 1 for item in historical.visible_artifact_version_ids)
        counts[resolution.readiness] += 1
    assert counts == {READY_FOR_IR_EXECUTION: 198, READY_ZERO_CANDIDATE_OUTCOME: 126}


def test_identity_construction_does_not_change_step6d_candidate_semantics():
    method_input = _first_core_ir()
    before = resolve_ir_descriptor(method_input, _config())
    identity = ArtifactVersionIdentityBridgeV02.from_visible_state(before.state)
    identity.to_historical_state(before.state)
    after = resolve_ir_descriptor(method_input, _config())
    assert before.inference == after.inference
    assert before.plausible == after.plausible
    assert before.hypothesis == after.hypothesis
    assert DEFAULT_SCORING_CONFIG.candidate_threshold == 0.55
    assert set(DEFAULT_SCORING_CONFIG.weights.model_dump().values()) == {0.25}


def test_identity_adapter_has_no_hidden_truth_dependency():
    source = inspect.getsource(__import__(
        "eval.v02.artifact_identity", fromlist=["ArtifactVersionIdentityBridgeV02"]
    ))
    assert all(token not in source for token in (
        "HiddenScenarioTruth", "ProvenanceMaskTruth", "causal_label",
        "masked_edge_ids", "benchmark_truth",
    ))


def test_complete_startup_audit_includes_identity_and_1944_descriptors(tmp_path, monkeypatch):
    monkeypatch.setattr(core_runner, "assert_experiment_ii_output_path", lambda path: path)
    result = core_runner.startup_self_test(tmp_path / "fresh-v3")
    assert result["planned_descriptors"] == 1944
    assert result["ir_descriptors"] == 324
    assert result["artifact_version_identity_fingerprint"] == artifact_version_identity_fingerprint()
    assert result["representation_blockers"] == result["model_calls"] == 0


def test_bv02_compatibility_still_rejects_unauthorized_model_execution(monkeypatch):
    monkeypatch.setattr(
        ModelRuntimeBindingV02, "client",
        lambda _self: (_ for _ in ()).throw(AssertionError("model opened")),
    )
    method_input = _first_core_ir()
    with pytest.raises(RuntimeError, match="not authorized"):
        execute_compatible_ir_v02(
            method_input=method_input,
            adapter=get_task_semantic_adapter(method_input.family_id),
            binding=load_runtime_bindings()["PRIMARY"],
        )
