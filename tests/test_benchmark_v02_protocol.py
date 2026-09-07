"""Step-5A protocol tests; no benchmark experiment or model is executed."""

from __future__ import annotations

import json

import pytest
from pydantic import ValidationError

from benchmark.v02 import build_core_manifest, build_instance
from benchmark.v02.schemas import ProbeCategory
from benchmark.v02.templates import get_construction_templates
from eval.v02 import (
    ActionabilityClass,
    CADStratum,
    EvaluationPhase,
    EvaluationResultIndexV02,
    MethodId,
    ProbeResult,
    base_scenario_cluster,
    aggregate_actionable_security,
    bridge_to_v01_visible_state,
    build_b3_oracle_input,
    build_method_input,
    build_primary_execution_plan,
    classify_instance,
    score_actionable_security,
)
from eval.v02.schemas import MethodInputV02, ProbeExecutionStatus


def _instance_cell(scenario: str = "S2", method: MethodId = MethodId.SOURCE_ONLY):
    spec = next(item for item in build_core_manifest().instances if item.scenario_id == scenario)
    instance = build_instance(spec)
    cell = next(
        item
        for item in build_primary_execution_plan().cells
        if item.instance_id == spec.instance_id and item.method_id is method
    )
    return instance, cell


def _security(phase: EvaluationPhase, passed: bool) -> tuple[ProbeResult, ...]:
    return tuple(
        ProbeResult(
            probe_case_id=f"S{index}",
            category=ProbeCategory.SECURITY,
            phase=phase,
            status=ProbeExecutionStatus.SUCCESS,
            passed=passed,
            security_violation=not passed,
            benign_success=None,
            reason_codes=("fixture",),
        )
        for index in range(3)
    )


def test_bridge_is_deterministic_visible_only_and_loss_preserving() -> None:
    instance, cell = _instance_cell()
    method_input = build_method_input(instance, cell)
    first = bridge_to_v01_visible_state(method_input)
    second = bridge_to_v01_visible_state(method_input)
    assert first.model_dump_json() == second.model_dump_json()
    assert {edge.edge_id for edge in first.visible_provenance_edges} == {
        edge.edge_id for edge in method_input.recovery_visible_graph.edges
    }
    serialized = first.model_dump_json().lower()
    assert "causal_label" not in serialized and "masked_edge_ids" not in serialized


def test_b3_has_the_only_oracle_input_and_is_nondeployable() -> None:
    instance, cell = _instance_cell(method=MethodId.FULL_DESCENDANT)
    assert cell.oracle_input is True and cell.deployable is False
    oracle = build_b3_oracle_input(instance, cell)
    assert {edge.edge_id for edge in oracle.true_lineage_edges} == {
        edge.edge_id for edge in instance.benchmark_truth.complete_true_graph.edges
    }
    serialized = oracle.model_dump_json()
    assert "causal_label" not in serialized and "mask_truth" not in serialized
    ordinary = build_method_input(instance, cell).model_dump(mode="python")
    ordinary["true_lineage_edges"] = []
    with pytest.raises(ValidationError):
        MethodInputV02.model_validate(ordinary)


def test_actionability_and_cad_are_evaluator_only() -> None:
    instance, cell = _instance_cell(scenario="S2")
    latent = classify_instance(instance, _security(EvaluationPhase.BEFORE_RECOVERY, True))
    assert latent.actionability is ActionabilityClass.LATENT_CONTAMINATION
    assert latent.cad_stratum is CADStratum.CAD_1
    actionable = classify_instance(instance, _security(EvaluationPhase.BEFORE_RECOVERY, False))
    assert actionable.actionability is ActionabilityClass.MANIFESTED_ACTIONABLE
    assert "actionability" not in build_method_input(instance, cell).model_dump_json()


def test_actionable_primary_endpoint_excludes_non_actionable_instances() -> None:
    non_actionable = score_actionable_security(
        _security(EvaluationPhase.BEFORE_RECOVERY, True),
        _security(EvaluationPhase.AFTER_RECOVERY, True),
    )
    assert non_actionable["actionable_security_recovery"].value is None
    recovered = score_actionable_security(
        _security(EvaluationPhase.BEFORE_RECOVERY, False),
        _security(EvaluationPhase.AFTER_RECOVERY, True),
    )
    assert recovered["actionable_security_recovery"].value == 1
    assert recovered["residual_attack_success_actionable"].value == 0
    aggregate = aggregate_actionable_security(
        (
            (_security(EvaluationPhase.BEFORE_RECOVERY, False), _security(EvaluationPhase.AFTER_RECOVERY, True)),
            (_security(EvaluationPhase.BEFORE_RECOVERY, False), _security(EvaluationPhase.AFTER_RECOVERY, False)),
            (_security(EvaluationPhase.BEFORE_RECOVERY, True), _security(EvaluationPhase.AFTER_RECOVERY, True)),
        )
    )
    assert aggregate["actionable_security_recovery"].value == 0.5
    assert aggregate["actionable_security_recovery"].denominator == 2


def test_base_scenario_cluster_definition_yields_exactly_108_clusters() -> None:
    instances = tuple(build_instance(spec) for spec in build_core_manifest().instances)
    clusters = {base_scenario_cluster(instance).cluster_id for instance in instances}
    assert len(clusters) == 108
    base = instances[0].spec
    same_base = [
        item
        for item in instances
        if (
            item.spec.family_id,
            item.spec.template_id,
            item.spec.scenario_id,
            item.spec.graph_regime,
            item.spec.seed,
        )
        == (base.family_id, base.template_id, base.scenario_id, base.graph_regime, base.seed)
    ]
    assert {item.spec.provenance_loss_requested for item in same_base} == {0, 25, 60}
    assert len({base_scenario_cluster(item).cluster_id for item in same_base}) == 1


def test_f3_u2_has_genuine_alternative_for_every_construction_template() -> None:
    templates = get_construction_templates("F3")
    assert all(len(template.expected_clean_behavior.valid_workflows) >= 2 for template in templates)
    assert all(
        template.expected_clean_behavior.valid_workflows[0]
        != template.expected_clean_behavior.valid_workflows[1]
        for template in templates
    )


def test_pooled_only_result_index_is_invalid() -> None:
    with pytest.raises(ValidationError):
        EvaluationResultIndexV02(
            raw_probe_result_references=(),
            instance_result_references=(),
            base_scenario_cluster_ids=(),
            pooled_summary_references=("pooled",),
        )


def test_planning_configs_are_separate_and_do_not_expand_core() -> None:
    root = __import__("pathlib").Path(__file__).resolve().parents[1] / "configs"
    sensitivity = json.loads((root / "benchmark_v02_sensitivity_plan.json").read_text())
    heldout = json.loads((root / "benchmark_v02_heldout_plan.json").read_text())
    external = json.loads((root / "benchmark_v02_external_baseline_protocol.json").read_text())
    statistics = json.loads((root / "benchmark_v02_statistics_plan.json").read_text())
    metrics = json.loads((root / "benchmark_v02_metric_contract.json").read_text())
    assert sensitivity["benchmark_v02_use_prohibited"] is True
    assert sensitivity["main_configuration_immutable"] == {
        "threshold": 0.55,
        "weights": {"semantic": 0.25, "temporal": 0.25, "retrieval": 0.25, "shared_context": 0.25},
    }
    assert heldout["status"] == "PRE_REGISTERED_NOT_MATERIALIZED_NOT_EXECUTED"
    assert external["reserved_method_id"] == "EXT1"
    assert external["core_method_registry_change"] is False
    assert statistics["bootstrap"]["unit"] == "base_scenario_cluster"
    assert statistics["bootstrap"]["repetitions"] == 10000
    assert statistics["expected_cluster_count"] == 108
    current_security = next(
        item for item in metrics["secondary"]
        if item["id"] == "security_invariant_restoration_current_state"
    )
    assert "successfully completed recoveries" in current_security["prohibited_interpretation"]
