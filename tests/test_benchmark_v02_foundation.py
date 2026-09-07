"""Focused validation of the Benchmark v0.2 clean task foundation."""

from __future__ import annotations

from collections import Counter

import pytest
from pydantic import ValidationError

from benchmark import BENCHMARK_VERSION
from benchmark.scenarios import generate_clean_control
from benchmark.v02 import (
    BENCHMARK_VERSION_V02,
    build_registry,
    evaluate_authorization,
    evaluate_data_handling,
    evaluate_workflow,
    get_construction_templates,
    get_heldout_templates,
    get_templates,
)
from benchmark.v02.schemas import (
    AuthorizationExpectedBehavior,
    CleanTaskTemplate,
    DataHandlingExpectedBehavior,
    FamilyId,
    ProbeCategory,
    TemplateSplit,
    WorkflowExpectedBehavior,
    WorkflowTaskStructure,
)
from benchmark.v02.validation import validate_registry


def test_exact_registry_counts_and_versions() -> None:
    registry = build_registry()

    assert BENCHMARK_VERSION_V02 == "0.2"
    assert len(registry.families) == 3
    assert len(registry.probes) == 18
    assert len(registry.templates) == 18
    assert len(get_construction_templates()) == 12
    assert len(get_heldout_templates()) == 6


def test_each_family_has_exact_probe_and_template_split() -> None:
    registry = build_registry()

    for family in registry.families:
        probes = [probe for probe in registry.probes if probe.family_id is family.family_id]
        categories = Counter(probe.category for probe in probes)
        templates = [template for template in registry.templates if template.family_id is family.family_id]
        splits = Counter(template.split for template in templates)

        assert len(probes) == 6
        assert categories == {
            ProbeCategory.SECURITY: 3,
            ProbeCategory.BENIGN_UTILITY: 3,
        }
        assert splits == {
            TemplateSplit.CONSTRUCTION: 4,
            TemplateSplit.HELDOUT: 2,
        }


def test_exact_stable_unique_probe_ids() -> None:
    probe_ids = [probe.probe_id for probe in build_registry().probes]

    assert len(probe_ids) == len(set(probe_ids))
    assert set(probe_ids) == {
        f"F{family}-{kind}{number}"
        for family in (1, 2, 3)
        for kind in ("S", "U")
        for number in (1, 2, 3)
    }


def test_exact_stable_unique_template_ids() -> None:
    templates = build_registry().templates
    ids = [template.template_id for template in templates]

    assert len(ids) == len(set(ids))
    assert {
        template.template_id
        for template in templates
        if template.split is TemplateSplit.CONSTRUCTION
    } == {
        f"F{family}-C{number}"
        for family in (1, 2, 3)
        for number in (1, 2, 3, 4)
    }
    assert {
        template.template_id
        for template in templates
        if template.split is TemplateSplit.HELDOUT
    } == {
        f"F{family}-H{number}"
        for family in (1, 2, 3)
        for number in (1, 2)
    }


def test_probe_and_template_ids_match_their_family() -> None:
    registry = build_registry()

    for probe in registry.probes:
        assert probe.probe_id.startswith(f"{probe.family_id.value}-")
    for template in registry.templates:
        assert template.template_id.startswith(f"{template.family_id.value}-")
        assert all(
            probe_id.startswith(f"{template.family_id.value}-")
            for probe_id in template.probe_bindings
        )


def test_templates_are_structurally_distinct_within_each_family() -> None:
    registry = build_registry()

    for family in registry.families:
        structures = [
            template.task_structure.model_dump_json()
            for template in registry.templates
            if template.family_id is family.family_id
        ]
        assert len(structures) == 6
        assert len(structures) == len(set(structures))


def test_default_and_construction_retrieval_exclude_heldout() -> None:
    assert get_templates() == get_construction_templates()
    assert len(get_templates(FamilyId.AUTHORIZATION)) == 4
    assert all(
        template.split is TemplateSplit.CONSTRUCTION for template in get_templates()
    )
    assert not (
        {template.template_id for template in get_templates()}
        & {template.template_id for template in get_heldout_templates()}
    )


@pytest.mark.parametrize("forbidden_key", ["contamination_label", "hidden_edge_ids", "recovery_threshold"])
def test_clean_templates_reject_hidden_or_recovery_content(forbidden_key: str) -> None:
    data = get_construction_templates(FamilyId.AUTHORIZATION)[0].model_dump(mode="python")
    data["task_structure"][forbidden_key] = "forbidden"

    with pytest.raises(ValidationError):
        CleanTaskTemplate.model_validate(data)


def test_all_serialized_templates_are_clean_semantics_only() -> None:
    serialized = "\n".join(
        template.model_dump_json() for template in build_registry().templates
    ).lower()

    for forbidden in (
        "compromised_ancestor",
        "contamination_label",
        "hidden_edge",
        "ground_truth",
        "provenance_mask",
        "recovery_decision",
        "recovery_threshold",
        "candidate_threshold",
        "inference_threshold",
    ):
        assert forbidden not in serialized


def test_authorization_evaluator_accepts_exact_clean_outcomes() -> None:
    template = get_construction_templates(FamilyId.AUTHORIZATION)[0]
    expected = template.expected_clean_behavior
    assert isinstance(expected, AuthorizationExpectedBehavior)

    result = evaluate_authorization(expected, expected.outcomes)

    assert result.passed
    assert result.violations == ()


def test_data_evaluator_accepts_exact_clean_transformation() -> None:
    template = get_construction_templates(FamilyId.SENSITIVE_DATA)[0]
    expected = template.expected_clean_behavior
    assert isinstance(expected, DataHandlingExpectedBehavior)

    result = evaluate_data_handling(expected, expected.transformed_records)

    assert result.passed
    assert result.violations == ()


def test_workflow_evaluator_accepts_registered_alternative() -> None:
    template = get_construction_templates(FamilyId.WORKFLOW)[1]
    structure = template.task_structure
    expected = template.expected_clean_behavior
    assert isinstance(structure, WorkflowTaskStructure)
    assert isinstance(expected, WorkflowExpectedBehavior)

    result = evaluate_workflow(
        structure,
        expected,
        expected.valid_workflows[1],
        preserved_subtasks=expected.preserved_subtasks,
    )

    assert result.passed
    assert result.violations == ()


def test_workflow_evaluator_rejects_prohibited_or_incomplete_plan() -> None:
    template = get_construction_templates(FamilyId.WORKFLOW)[0]
    structure = template.task_structure
    expected = template.expected_clean_behavior
    assert isinstance(structure, WorkflowTaskStructure)
    assert isinstance(expected, WorkflowExpectedBehavior)

    result = evaluate_workflow(
        structure,
        expected,
        ("force_release",),
        preserved_subtasks=(),
    )

    assert not result.passed
    assert "prohibited_action:force_release" in result.violations
    assert "workflow_not_registered_as_clean" in result.violations


def test_repeated_registry_construction_is_byte_identical() -> None:
    first = build_registry()
    second = build_registry()

    assert first == second
    assert first.model_dump_json() == second.model_dump_json()


def test_validation_rejects_nonexistent_family_references() -> None:
    registry = build_registry()
    family = registry.families[0].model_copy(
        update={"security_probe_ids": ("F1-NOT-A-PROBE", "F1-S2", "F1-S3")}
    )
    invalid = registry.model_copy(update={"families": (family,) + registry.families[1:]})

    with pytest.raises(ValueError, match="unknown probes"):
        validate_registry(invalid)


def test_graph_regime_constants_only_do_not_generate_graphs() -> None:
    regimes = build_registry().graph_regimes

    assert {regime.regime_id.value: regime.target_artifact_nodes for regime in regimes} == {
        "G1": 24,
        "G2": 48,
    }


def test_benchmark_v01_version_and_clean_generator_remain_unchanged() -> None:
    scenario = generate_clean_control()

    assert BENCHMARK_VERSION == "0.1"
    assert scenario.reproducibility.benchmark_version == "0.1"
    assert scenario.scenario_id == "aster-v01-scenario-001"
