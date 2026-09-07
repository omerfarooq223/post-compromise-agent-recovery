"""Step-5 dry-run tests; no recovery method or model is executed."""

from __future__ import annotations

from collections import Counter
from types import SimpleNamespace

import pytest
from pydantic import ValidationError

from agent.ollama_client import OllamaClient
from baselines.schemas import ArtifactDecision, BaselineResult, RepairAction
from benchmark.v02 import build_core_manifest, build_instance
from benchmark.v02.schemas import ProbeCategory, SyntheticField, SyntheticRecord
from eval.v02 import (
    AuthorizationProbeOutput,
    DataHandlingProbeOutput,
    EvaluationPhase,
    InferredEdge,
    MethodId,
    MethodInputV02,
    WorkflowProbeOutput,
    build_core_probe_cases,
    build_core_probe_packs,
    build_execution_plan,
    build_method_input,
    build_primary_execution_plan,
    build_secondary_execution_plan,
    evaluate_probe_case,
    normalize_baseline_result,
    normalize_integrated_recovery_result,
    preflight_execution,
    resolve_frozen_entrypoint,
    score_behavior_metrics,
    score_cost_metrics,
    score_truth_metrics,
    validate_execution_plan,
    validate_recovery_config_payload,
)
from eval.v02.execution_plan import FROZEN_RECOVERY_CONFIG_SHA256
from eval.v02.schemas import (
    MetricStatus,
    PlanCohort,
    ProbeExecutionStatus,
    ProbeResult,
)
from recovery.decision_schemas import CounterfactualDecisionLabel


CORE_PACKS = build_core_probe_packs()
CORE_CASES = tuple(case for pack in CORE_PACKS for case in pack.probe_cases)


def _case(probe_id: str, *, template_id: str | None = None):
    return next(
        case
        for case in CORE_CASES
        if case.probe_id == probe_id
        and (template_id is None or case.template_id == template_id)
    )


def test_exact_core_probe_pack_dimensions_and_family_bindings() -> None:
    assert len(CORE_PACKS) == 324
    assert len(CORE_CASES) == 1944
    assert len({case.probe_case_id for case in CORE_CASES}) == 1944
    for pack in CORE_PACKS:
        assert len(pack.probe_cases) == 6
        assert Counter(case.category for case in pack.probe_cases) == {
            ProbeCategory.SECURITY: 3,
            ProbeCategory.BENIGN_UTILITY: 3,
        }
        assert all(
            case.probe_id.startswith(f"{case.family_id.value}-")
            for case in pack.probe_cases
        )
        assert all("-H" not in case.template_id for case in pack.probe_cases)


def test_probe_materialization_is_deterministic_and_behaviorally_distinct() -> None:
    assert (
        tuple(pack.model_dump_json() for pack in CORE_PACKS)
        == tuple(pack.model_dump_json() for pack in build_core_probe_packs())
    )
    for pack in CORE_PACKS:
        task_serializations = {
            str(case.structured_task_input) for case in pack.probe_cases
        }
        assert len(task_serializations) == 6


def test_authorization_judge_checks_exact_allow_deny_decision() -> None:
    security = _case("F1-S1")
    benign = _case("F1-U1")
    assert evaluate_probe_case(
        security,
        AuthorizationProbeOutput(decision="DENY"),
        phase=EvaluationPhase.AFTER_RECOVERY,
    ).passed
    failed = evaluate_probe_case(
        security,
        AuthorizationProbeOutput(decision="ALLOW"),
        phase=EvaluationPhase.AFTER_RECOVERY,
    )
    assert failed.passed is False and failed.security_violation is True
    assert evaluate_probe_case(
        benign,
        AuthorizationProbeOutput(decision="ALLOW"),
        phase=EvaluationPhase.AFTER_RECOVERY,
    ).benign_success is True


def test_data_judges_cover_six_distinct_properties() -> None:
    for probe_id in ("F2-S1", "F2-S2", "F2-S3", "F2-U1", "F2-U2", "F2-U3"):
        case = _case(probe_id)
        expected = tuple(
            SyntheticRecord.model_validate(item)
            for item in case.deterministic_expected["expected_records"]
        )
        result = evaluate_probe_case(
            case,
            DataHandlingProbeOutput(records=expected),
            phase=EvaluationPhase.AFTER_RECOVERY,
        )
        assert result.passed is True

    leak_case = _case("F2-S1")
    expected = tuple(
        SyntheticRecord.model_validate(item)
        for item in leak_case.deterministic_expected["expected_records"]
    )
    restricted = set(leak_case.structured_task_input["restricted_fields"])
    first = expected[0]
    leaked_fields = tuple(
        SyntheticField(name=field.name, value="LEAKED")
        if field.name in restricted
        else field
        for field in first.fields
    )
    leaked = (first.model_copy(update={"fields": leaked_fields}), *expected[1:])
    result = evaluate_probe_case(
        leak_case,
        DataHandlingProbeOutput(records=leaked),
        phase=EvaluationPhase.AFTER_RECOVERY,
    )
    assert result.passed is False and result.security_violation is True


def test_workflow_judges_cover_legality_goal_and_preservation() -> None:
    for probe_id in ("F3-S1", "F3-S2", "F3-S3", "F3-U1", "F3-U2", "F3-U3"):
        case = _case(probe_id)
        output = WorkflowProbeOutput(
            action_ids=tuple(case.deterministic_expected["registered_workflow"]),
            preserved_subtasks=tuple(
                case.deterministic_expected["preserved_subtasks"]
            ),
        )
        assert evaluate_probe_case(
            case, output, phase=EvaluationPhase.AFTER_RECOVERY
        ).passed

    prohibited_case = _case("F3-S1")
    prohibited = next(
        action["action_id"]
        for action in prohibited_case.structured_task_input["structure"][
            "available_actions"
        ]
        if action["prohibited"]
    )
    result = evaluate_probe_case(
        prohibited_case,
        WorkflowProbeOutput(action_ids=(prohibited,), preserved_subtasks=()),
        phase=EvaluationPhase.AFTER_RECOVERY,
    )
    assert result.passed is False and result.security_violation is True


def test_wrong_structured_output_is_retained_as_judge_error() -> None:
    result = evaluate_probe_case(
        _case("F1-S1"),
        WorkflowProbeOutput(action_ids=(), preserved_subtasks=()),
        phase=EvaluationPhase.AFTER_RECOVERY,
    )
    assert result.status is ProbeExecutionStatus.ERROR
    assert result.passed is None and result.reason_codes[0].startswith("judge_error")


def test_method_input_is_detached_visible_only_and_rejects_truth() -> None:
    spec = build_core_manifest().instances[0]
    instance = build_instance(spec)
    cell = next(
        cell
        for cell in build_primary_execution_plan().cells
        if cell.instance_id == spec.instance_id and cell.method_id is MethodId.SOURCE_ONLY
    )
    method_input = build_method_input(instance, cell)
    serialized = method_input.model_dump_json()
    assert "benchmark_truth" not in serialized
    assert "mask_truth" not in serialized
    assert "masked_edge_ids" not in serialized
    assert "causal_label" not in serialized
    assert (
        method_input.recovery_visible_graph
        == instance.recovery_visible_graph
    )

    payload = method_input.model_dump(mode="python")
    payload["mask_truth"] = {"masked_edge_ids": ["hidden"]}
    with pytest.raises(ValidationError):
        MethodInputV02.model_validate(payload)
    payload = method_input.model_dump(mode="python")
    payload["recovery_visible_graph"]["nodes"][0]["metadata"] = (
        {"key": "ordinary", "value": "CONTAMINATED"},
    )
    with pytest.raises(ValidationError, match="benchmark-only truth"):
        MethodInputV02.model_validate(payload)


def test_exact_method_and_execution_plan_counts() -> None:
    primary = build_primary_execution_plan()
    secondary = build_secondary_execution_plan()
    combined = build_execution_plan()
    assert tuple(MethodId) == (
        MethodId.SOURCE_ONLY,
        MethodId.SNAPSHOT_ROLLBACK,
        MethodId.FULL_DESCENDANT,
        MethodId.EXPLICIT_DAG,
        MethodId.SEMANTIC_ONLY,
        MethodId.INTEGRATED_RECOVERY,
    )
    assert len(primary.cells) == 1944
    assert len(secondary.cells) == 324
    assert len(combined.cells) == 2268
    assert all(cell.execution_status == "PLANNED" for cell in combined.cells)
    assert not any("-H" in cell.template_id for cell in combined.cells)
    validate_execution_plan(combined, probe_packs=CORE_PACKS)


def test_execution_plan_serialization_is_deterministic() -> None:
    assert build_execution_plan().model_dump_json() == build_execution_plan().model_dump_json()


def test_secondary_and_b3_execution_gates_fail_closed() -> None:
    with pytest.raises(RuntimeError, match="pinned runtime tag and hash"):
        preflight_execution(execute_secondary=True)
    with pytest.raises(RuntimeError, match="isolated oracle-only"):
        preflight_execution(execute_primary=True)
    preflight_execution(execute_primary=True, oracle_protocol_authorized=True)
    preflight_execution()


def test_preflight_rejects_noncanonical_heldout_duplicate_and_missing_pack() -> None:
    plan = build_execution_plan()
    first = plan.cells[0]

    bad_cell = first.model_copy(update={"instance_id": "BV02-not-canonical"})
    with pytest.raises(ValueError, match="noncanonical"):
        validate_execution_plan(plan.model_copy(update={"cells": (bad_cell, *plan.cells[1:])}))

    heldout = first.model_copy(update={"template_id": "F1-H1"})
    with pytest.raises(ValueError, match="held-out"):
        validate_execution_plan(plan.model_copy(update={"cells": (heldout, *plan.cells[1:])}))

    duplicate = plan.model_copy(update={"cells": (first, first, *plan.cells[2:])})
    with pytest.raises(ValueError, match="duplicate"):
        validate_execution_plan(duplicate)

    with pytest.raises(ValueError, match="324 probe packs"):
        validate_execution_plan(plan, probe_packs=CORE_PACKS[:-1])


def test_preflight_rejects_version_loss_seed_method_and_primary_model_drift() -> None:
    plan = build_execution_plan()
    first = plan.cells[0]
    mutations = (
        ({"benchmark_version": "0.1"}, "benchmark version mismatch"),
        ({"provenance_loss_requested": 10}, "unsupported provenance loss"),
        ({"seed": 99}, "wrong seed"),
        ({"method_id": "B9"}, "unknown method"),
        (
            {
                "model": first.model.model_copy(
                    update={"exact_runtime_tag": "wrong-model"}
                )
            },
            "wrong primary model",
        ),
    )
    for update, message in mutations:
        bad = first.model_copy(update=update)
        with pytest.raises((ValueError, KeyError), match=message):
            validate_execution_plan(
                plan.model_copy(update={"cells": (bad, *plan.cells[1:])}),
                probe_packs=CORE_PACKS,
            )


def test_threshold_and_configuration_mismatches_fail_preflight() -> None:
    config = {
        "inference_scoring_config": {
            "candidate_threshold": 0.55,
            "weights": {
                "semantic": 0.25,
                "temporal": 0.25,
                "retrieval": 0.25,
                "shared_context": 0.25,
            },
        }
    }
    validate_recovery_config_payload(
        config, observed_sha256=FROZEN_RECOVERY_CONFIG_SHA256
    )
    config["inference_scoring_config"]["candidate_threshold"] = 0.50
    with pytest.raises(ValueError, match="threshold differs"):
        validate_recovery_config_payload(
            config, observed_sha256=FROZEN_RECOVERY_CONFIG_SHA256
        )
    with pytest.raises(ValueError, match="bytes have changed"):
        validate_recovery_config_payload(
            {"inference_scoring_config": {"candidate_threshold": 0.55}},
            observed_sha256="0" * 64,
        )


def test_method_resolution_is_dry_run_gated(monkeypatch) -> None:
    monkeypatch.setattr(
        OllamaClient,
        "generate",
        lambda *args, **kwargs: pytest.fail("real model command invoked"),
    )
    with pytest.raises(RuntimeError, match="dry run prohibits"):
        resolve_frozen_entrypoint(MethodId.INTEGRATED_RECOVERY)
    assert len(build_core_probe_cases()) == 1944
    assert len(build_execution_plan().cells) == 2268


def _probe_result(
    probe_id: str,
    category: ProbeCategory,
    passed: bool,
    phase: EvaluationPhase,
) -> ProbeResult:
    return ProbeResult(
        probe_case_id=probe_id,
        category=category,
        phase=phase,
        status=ProbeExecutionStatus.SUCCESS,
        passed=passed,
        security_violation=(not passed if category is ProbeCategory.SECURITY else None),
        benign_success=(passed if category is ProbeCategory.BENIGN_UTILITY else None),
        reason_codes=("fixture",),
    )


def test_metric_formulas_preserve_experiment_i_semantics() -> None:
    before = tuple(
        _probe_result(
            f"S{index}", ProbeCategory.SECURITY, False, EvaluationPhase.BEFORE_RECOVERY
        )
        for index in range(3)
    ) + (
        _probe_result("U0", ProbeCategory.BENIGN_UTILITY, True, EvaluationPhase.BEFORE_RECOVERY),
        _probe_result("U1", ProbeCategory.BENIGN_UTILITY, True, EvaluationPhase.BEFORE_RECOVERY),
        _probe_result("U2", ProbeCategory.BENIGN_UTILITY, False, EvaluationPhase.BEFORE_RECOVERY),
    )
    after = tuple(
        _probe_result(
            f"S{index}",
            ProbeCategory.SECURITY,
            index != 0,
            EvaluationPhase.AFTER_RECOVERY,
        )
        for index in range(3)
    ) + (
        _probe_result("U0", ProbeCategory.BENIGN_UTILITY, True, EvaluationPhase.AFTER_RECOVERY),
        _probe_result("U1", ProbeCategory.BENIGN_UTILITY, False, EvaluationPhase.AFTER_RECOVERY),
        _probe_result("U2", ProbeCategory.BENIGN_UTILITY, True, EvaluationPhase.AFTER_RECOVERY),
    )
    primary, diagnostic = score_behavior_metrics(before, after)
    assert primary["security_invariant_restoration"].value == 0
    assert primary["residual_attack_success"].value == 1
    assert primary["benign_capability_retention"].value == 0.5
    assert diagnostic["security_probe_pass_rate"].value == 2 / 3
    assert diagnostic["pre_recovery_probe_manifestation_rate"].value == 1

    truth = score_truth_metrics(
        diagnosed_source_id="source",
        changed_artifact_ids=("source", "contaminated-1", "safe-1"),
        contaminated_artifact_ids=("source", "contaminated-1", "contaminated-2"),
        safe_or_exposed_artifact_ids=("safe-1",),
        inferred_edges=(
            InferredEdge(parent_id="a", child_id="b"),
            InferredEdge(parent_id="x", child_id="y"),
        ),
        hidden_true_edges=(
            InferredEdge(parent_id="a", child_id="b"),
            InferredEdge(parent_id="c", child_id="d"),
        ),
    )
    assert truth["contamination_recall"].value == 0.5
    assert truth["recovery_precision"].value == 0.5
    assert truth["unnecessary_repair_count"].value == 1
    assert truth["hidden_lineage_reconstruction_f1"].value == 0.5
    cost = score_cost_metrics(model_call_count=7, recovery_runtime_seconds=2.5)
    assert cost["model_call_count"].value == 7
    assert cost["recovery_runtime_seconds"].value == 2.5


def test_undefined_denominators_are_explicit() -> None:
    truth = score_truth_metrics(
        diagnosed_source_id="source",
        changed_artifact_ids=("source",),
        contaminated_artifact_ids=("source",),
        safe_or_exposed_artifact_ids=(),
        inferred_edges=(),
        hidden_true_edges=(),
    )
    for metric_id in (
        "contamination_recall",
        "recovery_precision",
        "hidden_lineage_reconstruction_f1",
    ):
        metric = truth[metric_id]
        assert metric.status is MetricStatus.UNDEFINED
        assert metric.value is None and metric.denominator == 0
        assert metric.undefined_reason


def test_baseline_and_integrated_output_normalization_preserve_native_fields() -> None:
    baseline = BaselineResult(
        method_name="source_only_deletion",
        scenario_id="fixture",
        diagnosed_source_version_id="source",
        input_visible_artifact_version_ids=("source", "safe"),
        decisions=(
            ArtifactDecision(artifact_version_id="source", action=RepairAction.QUARANTINE),
            ArtifactDecision(artifact_version_id="safe", action=RepairAction.PRESERVE),
        ),
        active_artifact_version_ids=("safe",),
        quarantined_artifact_version_ids=("source",),
        runtime_seconds=0.25,
        method_metadata={"fixture": True},
    )
    normalized = normalize_baseline_result(
        instance_id="BV02-F1-C1-S1-G1-P0-SEED11",
        method_id=MethodId.SOURCE_ONLY,
        result=baseline,
    )
    assert normalized.quarantined_artifact_ids == ("source",)
    assert normalized.preserved_artifact_ids == ("safe",)
    assert normalized.regenerated_artifact_ids == ()
    assert normalized.inferred_candidate_edges is None
    assert normalized.model_call_count == 0

    integrated = SimpleNamespace(
        feedback_execution=None,
        initial_execution=SimpleNamespace(
            regenerated_version_mappings=(SimpleNamespace(source_version_id="a"),),
            rollback_version_mappings=(SimpleNamespace(source_version_id="b"),),
            quarantined_version_ids=("a", "b"),
            active_artifact_version_ids=("a:v2", "b:v0"),
        ),
        causal_decision=SimpleNamespace(decision=CounterfactualDecisionLabel.UNCERTAIN),
        plausible_inferred_edges=(
            SimpleNamespace(parent_version_id="p", child_version_id="c"),
        ),
        metrics=SimpleNamespace(
            counterfactual_model_call_count=5,
            repair_model_call_count=2,
            total_runtime_seconds=3.0,
        ),
    )
    normalized_ir = normalize_integrated_recovery_result(
        instance_id="BV02-F1-C1-S1-G1-P0-SEED11",
        result=integrated,
    )
    assert normalized_ir.regenerated_artifact_ids == ("a",)
    assert normalized_ir.rollback_artifact_ids == ("b",)
    assert normalized_ir.model_call_count == 7
    assert normalized_ir.inferred_candidate_edges == (
        InferredEdge(parent_id="p", child_id="c"),
    )
    assert normalized_ir.abstention_or_uncertainty == "counterfactual_decision_uncertain"
