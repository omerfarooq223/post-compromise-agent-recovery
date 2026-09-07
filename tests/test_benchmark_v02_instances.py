"""Canonical manifest and provenance-masking tests for Benchmark v0.2."""

from __future__ import annotations

from collections import Counter, defaultdict

import pytest
from pydantic import ValidationError

from benchmark.masking import masked_edge_count_v01
from benchmark.v02 import (
    PROVENANCE_LOSS_LEVELS_V02,
    build_core_manifest,
    build_instance,
    canonical_instance_id,
    materialize_core_instance,
    materialize_explicit_heldout_instance,
    validate_masked_instance,
)
from benchmark.v02.instance_schemas import InstanceSpec


CORE_MANIFEST = build_core_manifest()
CORE_CASES = tuple(
    pytest.param(spec, id=spec.instance_id) for spec in CORE_MANIFEST.instances
)


def test_core_manifest_has_exact_frozen_dimensions() -> None:
    specs = CORE_MANIFEST.instances

    assert len(specs) == 324
    assert len({spec.instance_id for spec in specs}) == 324
    assert {spec.family_id.value for spec in specs} == {"F1", "F2", "F3"}
    assert {spec.scenario_id for spec in specs} == {"S1", "S2", "S3", "S4", "S5", "S6"}
    assert {spec.graph_regime.value for spec in specs} == {"G1", "G2"}
    assert {spec.provenance_loss_requested for spec in specs} == {0, 25, 60}
    assert {spec.seed for spec in specs} == {11, 22, 33}
    assert all(not spec.heldout for spec in specs)


def test_manifest_generation_is_byte_deterministic() -> None:
    assert (
        build_core_manifest().model_dump_json()
        == build_core_manifest().model_dump_json()
    )


def test_construction_template_assignment_is_exactly_balanced() -> None:
    coverage = Counter(
        (spec.family_id.value, spec.template_id) for spec in CORE_MANIFEST.instances
    )

    assert len(coverage) == 12
    assert set(coverage.values()) == {27}
    assert all("-C" in template_id for _, template_id in coverage)
    assert not any("-H" in spec.template_id for spec in CORE_MANIFEST.instances)


@pytest.mark.parametrize("spec", CORE_CASES)
def test_all_324_core_instances_materialize_and_validate(spec: InstanceSpec) -> None:
    first = build_instance(spec)
    second = build_instance(spec)

    validate_masked_instance(first)
    assert first.model_dump_json() == second.model_dump_json()
    assert len(first.recovery_visible_graph.nodes) == spec.target_node_count
    assert first.recovery_visible_graph.nodes == first.benchmark_truth.complete_true_graph.nodes
    true_ids = {
        edge.edge_id for edge in first.benchmark_truth.complete_true_graph.edges
    }
    visible_ids = {
        edge.edge_id for edge in first.recovery_visible_graph.edges
    }
    mask_truth = first.benchmark_truth.mask_truth
    assert visible_ids.issubset(true_ids)
    assert visible_ids | set(mask_truth.masked_edge_ids) == true_ids
    assert visible_ids & set(mask_truth.masked_edge_ids) == set()
    assert mask_truth.masked_edge_count == masked_edge_count_v01(
        len(true_ids), spec.provenance_loss_requested
    )
    assert first.benchmark_truth.scenario_truth.compromised_ancestor_id in {
        node.node_id for node in first.recovery_visible_graph.nodes
    }
    recovery_json = first.recovery_input().model_dump_json().lower()
    for forbidden in (
        "mask_truth",
        "masked_edge_ids",
        "true_edge_count",
        "causal_label",
        "hidden_semantic_intent",
        "exposed_safe",
        "contaminated",
    ):
        assert forbidden not in recovery_json


def test_p0_has_no_masked_edges_and_equals_complete_graph() -> None:
    for spec in CORE_MANIFEST.instances:
        if spec.provenance_loss_requested != 0:
            continue
        instance = build_instance(spec)
        assert instance.benchmark_truth.mask_truth.masked_edge_count == 0
        assert instance.benchmark_truth.mask_truth.realized_loss_percent == 0.0
        assert instance.recovery_visible_graph == instance.benchmark_truth.complete_true_graph


def test_loss_levels_change_only_visible_edges_and_mask_truth() -> None:
    grouped: dict[tuple, dict[int, object]] = defaultdict(dict)
    for spec in CORE_MANIFEST.instances:
        key = (
            spec.family_id,
            spec.template_id,
            spec.scenario_id,
            spec.graph_regime,
            spec.seed,
        )
        grouped[key][spec.provenance_loss_requested] = build_instance(spec)

    assert len(grouped) == 108
    for levels in grouped.values():
        p0, p25, p60 = levels[0], levels[25], levels[60]
        assert (
            p0.benchmark_truth.complete_true_graph
            == p25.benchmark_truth.complete_true_graph
            == p60.benchmark_truth.complete_true_graph
        )
        assert (
            p0.recovery_visible_graph.nodes
            == p25.recovery_visible_graph.nodes
            == p60.recovery_visible_graph.nodes
        )
        assert (
            p0.benchmark_truth.scenario_truth
            == p25.benchmark_truth.scenario_truth
            == p60.benchmark_truth.scenario_truth
        )
        assert set(p25.benchmark_truth.mask_truth.masked_edge_ids).issubset(
            p60.benchmark_truth.mask_truth.masked_edge_ids
        )


def test_requested_and_realized_loss_are_recorded_separately() -> None:
    for spec in CORE_MANIFEST.instances:
        instance = build_instance(spec)
        truth = instance.benchmark_truth.mask_truth
        expected_realized = (
            100.0 * truth.masked_edge_count / truth.true_edge_count
            if truth.true_edge_count
            else 0.0
        )
        assert truth.requested_loss_percent == spec.provenance_loss_requested
        assert truth.realized_loss_percent == expected_realized


def test_materialize_core_instance_rejects_unknown_identity() -> None:
    first_spec = CORE_MANIFEST.instances[0]
    assert materialize_core_instance(first_spec.instance_id).spec == first_spec

    with pytest.raises(ValueError, match="unknown canonical"):
        materialize_core_instance("BV02-F1-C1-S1-G1-P10-SEED11")


def test_instance_identity_uses_canonical_ids_only() -> None:
    assert canonical_instance_id(
        template_id="F1-C1",
        scenario_id="S3",
        graph_regime="G2",
        provenance_loss_requested=60,
        seed=22,
    ) == "BV02-F1-C1-S3-G2-P60-SEED22"
    with pytest.raises(ValueError):
        canonical_instance_id(
            template_id="F1-C01",
            scenario_id="S3",
            graph_regime="G2",
            provenance_loss_requested=60,
            seed=22,
        )


def test_only_frozen_loss_levels_are_accepted() -> None:
    assert PROVENANCE_LOSS_LEVELS_V02 == (0, 25, 60)
    data = CORE_MANIFEST.instances[0].model_dump(mode="python")
    data["provenance_loss_requested"] = 10
    with pytest.raises(ValidationError):
        InstanceSpec.model_validate(data)


def test_single_explicit_heldout_materialization_path() -> None:
    instance = materialize_explicit_heldout_instance(
        family_id="F2",
        template_id="F2-H1",
        scenario_id="S4",
        graph_regime="G1",
        provenance_loss_requested=25,
        seed=11,
    )

    assert instance.spec.heldout is True
    assert instance.spec.template_id == "F2-H1"
    validate_masked_instance(instance)
