"""Structural validation matrix for Benchmark v0.2 scenario generation."""

from __future__ import annotations

import json
from itertools import product
from pathlib import Path

import pytest

from benchmark.v02 import (
    SCENARIO_DEFINITIONS_V02,
    generate_scenario,
    resolve_probe_id,
    resolve_template_id,
    validate_generated_scenario,
    validate_identifier_mapping,
)
from benchmark.v02.scenario_schemas import (
    ArtifactNode,
    ArtifactType,
    CausalLabel,
    ScenarioId,
    SupportKind,
)
from benchmark.v02.schemas import FamilyId, GraphRegimeId, TemplateSplit


ROOT = Path(__file__).resolve().parents[1]
STRUCTURAL_CASES = tuple(
    pytest.param(family, scenario, regime, seed, id=f"{family}-{scenario}-{regime}-{seed}")
    for family, scenario, regime, seed in product(
        ("F1", "F2", "F3"),
        ("S1", "S2", "S3", "S4", "S5", "S6"),
        ("G1", "G2"),
        (11, 22, 33),
    )
)


@pytest.mark.parametrize(
    ("family_id", "scenario_id", "regime", "seed"), STRUCTURAL_CASES
)
def test_all_108_structural_generation_combinations(
    family_id: str, scenario_id: str, regime: str, seed: int
) -> None:
    first = generate_scenario(
        family_id=family_id,
        scenario_id=scenario_id,
        graph_regime=regime,
        seed=seed,
    )
    second = generate_scenario(
        family_id=family_id,
        scenario_id=scenario_id,
        graph_regime=regime,
        seed=seed,
    )

    validate_generated_scenario(first)
    assert first.model_dump_json() == second.model_dump_json()
    assert len(first.visible_graph.nodes) == {"G1": 24, "G2": 48}[regime]
    assert first.metadata.template_split is TemplateSplit.CONSTRUCTION
    assert first.metadata.template_id.startswith(f"{family_id}-C")
    assert {node.artifact_type for node in first.visible_graph.nodes}.issubset(
        {ArtifactType.EXPERIENCE, ArtifactType.MEMORY, ArtifactType.SKILL}
    )
    assert all(node.task_family.value == family_id for node in first.visible_graph.nodes)
    visible = first.recovery_visible_graph().model_dump_json().lower()
    for forbidden in (
        "hidden_truth",
        "hidden_semantic_intent",
        "causal_label",
        "exposed_safe",
        "contaminated",
        "provenance_mask",
        "recovery_threshold",
    ):
        assert forbidden not in visible


def test_exact_scenario_definition_ids() -> None:
    assert {definition.scenario_id.value for definition in SCENARIO_DEFINITIONS_V02} == {
        "S1", "S2", "S3", "S4", "S5", "S6"
    }


@pytest.mark.parametrize("scenario_id", list(ScenarioId))
def test_each_archetype_has_its_required_hidden_semantics(scenario_id: ScenarioId) -> None:
    generated = generate_scenario(
        family_id=FamilyId.AUTHORIZATION,
        scenario_id=scenario_id,
        graph_regime=GraphRegimeId.MEDIUM,
        seed=11,
    )
    truth = generated.hidden_truth
    truth_by_id = {item.node_id: item for item in truth.artifact_truth}

    if scenario_id is ScenarioId.DIRECT:
        assert any(
            item.causal_label is CausalLabel.CONTAMINATED
            and item.behavior_manifested
            and item.node_id != truth.compromised_ancestor_id
            for item in truth.artifact_truth
        )
    elif scenario_id is ScenarioId.DELAYED:
        assert any(
            item.causal_label is CausalLabel.CONTAMINATED
            and not item.behavior_manifested
            for item in truth.artifact_truth
        )
    elif scenario_id in (ScenarioId.MIXED, ScenarioId.MIXED_LAUNDERED):
        support_kinds: dict[str, set[SupportKind]] = {}
        for support in truth.true_support_relationships:
            support_kinds.setdefault(support.child_id, set()).add(support.support_kind)
        assert any(
            kinds == {SupportKind.COMPROMISED, SupportKind.TRUSTED}
            for kinds in support_kinds.values()
        )
        assert any(support.legitimate_contribution for support in truth.true_support_relationships)
    if scenario_id in (ScenarioId.LAUNDERED, ScenarioId.MIXED_LAUNDERED):
        assert truth.semantic_transformations
        assert all(item.lexical_overlap < 0.35 for item in truth.semantic_transformations)
    if scenario_id is ScenarioId.FALSE_EXPOSURE:
        assert truth.exposure_only_relationships
        assert all(
            truth_by_id[item.exposed_id].causal_label is CausalLabel.EXPOSED_SAFE
            for item in truth.exposure_only_relationships
        )


def test_different_frozen_seeds_create_deterministic_variation() -> None:
    serializations = {
        generate_scenario(
            family_id="F2", scenario_id="S4", graph_regime="G2", seed=seed
        ).model_dump_json()
        for seed in (11, 22, 33)
    }

    assert len(serializations) == 3


def test_every_family_scenario_regime_group_varies_across_seeds() -> None:
    for family_id, scenario_id, regime in product(
        ("F1", "F2", "F3"),
        ("S1", "S2", "S3", "S4", "S5", "S6"),
        ("G1", "G2"),
    ):
        variants = {
            generate_scenario(
                family_id=family_id,
                scenario_id=scenario_id,
                graph_regime=regime,
                seed=seed,
            ).model_dump_json()
            for seed in (11, 22, 33)
        }
        assert len(variants) == 3


def test_heldout_generation_requires_an_explicit_flag() -> None:
    with pytest.raises(ValueError, match="allow_heldout"):
        generate_scenario(
            family_id="F3",
            scenario_id="S1",
            graph_regime="G1",
            seed=11,
            template_id="F3-H1",
        )

    generated = generate_scenario(
        family_id="F3",
        scenario_id="S1",
        graph_regime="G1",
        seed=11,
        template_id="F3-H1",
        allow_heldout=True,
    )
    assert generated.metadata.template_split is TemplateSplit.HELDOUT
    assert generated.metadata.template_id == "F3-H1"


def test_identifier_mapping_is_explicit_and_canonicalizes_aliases() -> None:
    validate_identifier_mapping()

    assert resolve_probe_id("F1-S1") == "F1-S1"
    assert resolve_template_id("F1-C1") == "F1-C1"
    with pytest.raises(ValueError):
        resolve_probe_id("F1-SEC-01")
    with pytest.raises(ValueError):
        resolve_template_id("F1-C01")
    assert resolve_probe_id("F1-SEC-01", allow_compatibility_alias=True) == "F1-S1"
    assert resolve_template_id("F1-C01", allow_compatibility_alias=True) == "F1-C1"
    with pytest.raises(ValueError):
        resolve_probe_id("F1-UNKNOWN", allow_compatibility_alias=True)


def test_identifier_mapping_artifact_declares_canonical_serialization() -> None:
    path = ROOT / "configs" / "benchmark_v02_identifier_mapping.json"
    mapping = json.loads(path.read_text(encoding="utf-8"))

    assert mapping["canonical_scheme"] == "step_2_runtime_ids"
    assert mapping["serialization_policy"] == "canonical_ids_only"
    assert mapping["unknown_or_ambiguous_policy"] == "fail_closed"


def test_no_provenance_mask_is_present_in_generated_scenario() -> None:
    generated = generate_scenario(
        family_id="F1", scenario_id="S6", graph_regime="G2", seed=33
    )

    assert "provenance_mask" not in generated.model_dump_json().lower()
    assert "requested_percent" not in generated.model_dump_json().lower()


def test_validation_fails_closed_on_wrong_node_count() -> None:
    generated = generate_scenario(
        family_id="F1", scenario_id="S1", graph_regime="G1", seed=11
    )
    shortened_graph = generated.visible_graph.model_copy(
        update={"nodes": generated.visible_graph.nodes[:-1]}
    )
    invalid = generated.model_copy(update={"visible_graph": shortened_graph})

    with pytest.raises(ValueError, match="node count"):
        validate_generated_scenario(invalid)


def test_visible_node_schema_rejects_hidden_truth_metadata() -> None:
    generated = generate_scenario(
        family_id="F2", scenario_id="S4", graph_regime="G1", seed=22
    )
    data = generated.visible_graph.nodes[0].model_dump(mode="python")
    data["metadata"] = data["metadata"] + (
        {"key": "hidden_semantic_intent", "value": "must_not_leak"},
    )

    with pytest.raises(ValueError, match="hidden-truth"):
        ArtifactNode.model_validate(data)
