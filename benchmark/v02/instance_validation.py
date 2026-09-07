"""Fail-closed validation for masked Benchmark-v0.2 instances."""

from __future__ import annotations

from benchmark.masking import (
    masked_edge_count_v01,
    realized_masking_percent,
    select_hidden_edge_ids_v01,
)
from benchmark.v02.instance_schemas import MaskedBenchmarkInstance
from benchmark.v02.masking import PROVENANCE_LOSS_LEVELS_V02
from benchmark.v02.scenario_schemas import (
    GeneratedScenario,
    GeneratedScenarioMetadata,
    ScenarioId,
)
from benchmark.v02.scenario_validation import validate_generated_scenario
from benchmark.v02.schemas import TemplateSplit


def validate_masked_instance(instance: MaskedBenchmarkInstance) -> None:
    """Validate exact masking semantics and the benchmark/recovery boundary."""

    spec = instance.spec
    if spec.provenance_loss_requested not in PROVENANCE_LOSS_LEVELS_V02:
        raise ValueError("masked instance uses a non-frozen provenance-loss level")
    expected_nodes = 24 if spec.graph_regime.value == "G1" else 48
    if spec.target_node_count != expected_nodes:
        raise ValueError("instance target node count disagrees with graph regime")

    true_graph = instance.benchmark_truth.complete_true_graph
    visible_graph = instance.recovery_visible_graph
    if (
        len(true_graph.nodes) != expected_nodes
        or len(visible_graph.nodes) != expected_nodes
    ):
        raise ValueError("masking must preserve the exact graph-regime node count")
    if visible_graph.nodes != true_graph.nodes:
        raise ValueError("masking changed artifact nodes, IDs, content, or metadata")
    if visible_graph.graph_id != true_graph.graph_id:
        raise ValueError("masking changed the stable base-graph identity")

    true_by_id = {edge.edge_id: edge for edge in true_graph.edges}
    visible_by_id = {edge.edge_id: edge for edge in visible_graph.edges}
    mask_truth = instance.benchmark_truth.mask_truth
    masked_ids = set(mask_truth.masked_edge_ids)
    visible_ids = set(mask_truth.visible_edge_ids)
    if set(visible_by_id) != visible_ids:
        raise ValueError("visible edge IDs disagree with benchmark-only mask truth")
    if not visible_ids.issubset(true_by_id):
        raise ValueError("masked graph fabricated a provenance edge")
    if any(visible_by_id[edge_id] != true_by_id[edge_id] for edge_id in visible_ids):
        raise ValueError("masking rewrote a surviving provenance edge")
    if masked_ids & visible_ids:
        raise ValueError("masked and visible edge IDs must be disjoint")
    if masked_ids | visible_ids != set(true_by_id):
        raise ValueError("masked plus visible edges must reconstruct true provenance")

    expected_masked = select_hidden_edge_ids_v01(
        true_graph.edges,  # type: ignore[arg-type] -- frozen selector reads edge_id.
        scenario_id=true_graph.graph_id,
        masking_seed=spec.seed,
        requested_percent=spec.provenance_loss_requested,
    )
    if mask_truth.masked_edge_ids != expected_masked:
        raise ValueError("masked IDs differ from the frozen v0.1 edge ranking")
    expected_count = masked_edge_count_v01(
        len(true_graph.edges), spec.provenance_loss_requested
    )
    if mask_truth.masked_edge_count != expected_count:
        raise ValueError("masked edge count differs from frozen round-half-up")
    if mask_truth.true_edge_count != len(true_graph.edges):
        raise ValueError("mask truth records an incorrect true-edge count")
    expected_realized = realized_masking_percent(len(true_graph.edges), expected_count)
    if abs(mask_truth.realized_loss_percent - expected_realized) > 1e-12:
        raise ValueError("mask truth records an incorrect realized loss")
    if mask_truth.selection_identity != true_graph.graph_id:
        raise ValueError("mask selection identity must be the loss-independent graph ID")
    if mask_truth.masking_seed != spec.seed:
        raise ValueError("mask seed must equal the frozen instance seed")
    if spec.provenance_loss_requested == 0:
        if mask_truth.masked_edge_count != 0 or visible_graph != true_graph:
            raise ValueError("P0 must preserve the complete true graph")

    source_id = instance.benchmark_truth.scenario_truth.compromised_ancestor_id
    if source_id not in {node.node_id for node in visible_graph.nodes}:
        raise ValueError("diagnosed compromised ancestor must remain visible")
    recovery_json = instance.recovery_input().model_dump_json().lower()
    for forbidden in (
        "mask_truth",
        "masked_edge_ids",
        "masked_edge_count",
        "true_edge_count",
        "realized_loss",
        "causal_label",
        "hidden_semantic_intent",
        "exposed_safe",
        "contaminated",
    ):
        if forbidden in recovery_json:
            raise ValueError("benchmark-only truth leaked into recovery-visible data")
    # Exact edge membership is checked structurally above. Substring searching is
    # invalid for compact IDs such as e001, which can be a prefix of e0010.

    # Reconstruct the Step-3 pair from benchmark-owned complete state so masking
    # validation cannot weaken any archetype invariant.
    complete_scenario = GeneratedScenario(
        metadata=GeneratedScenarioMetadata(
            scenario_id=ScenarioId(spec.scenario_id),
            task_family=spec.family_id,
            template_id=spec.template_id,
            template_split=(
                TemplateSplit.HELDOUT
                if spec.heldout
                else TemplateSplit.CONSTRUCTION
            ),
            seed=spec.seed,
            graph_regime=spec.graph_regime,
        ),
        visible_graph=true_graph,
        hidden_truth=instance.benchmark_truth.scenario_truth,
    )
    validate_generated_scenario(complete_scenario)

    from benchmark.v02.instances import (
        assign_construction_template,
        canonical_instance_id,
    )

    expected_id = canonical_instance_id(
        template_id=spec.template_id,
        scenario_id=spec.scenario_id,
        graph_regime=spec.graph_regime,
        provenance_loss_requested=spec.provenance_loss_requested,
        seed=spec.seed,
    )
    if spec.instance_id != expected_id:
        raise ValueError("instance ID is not canonical")
    if not spec.heldout:
        assigned = assign_construction_template(
            spec.family_id, spec.scenario_id, spec.graph_regime, spec.seed
        )
        if spec.template_id != assigned:
            raise ValueError("core instance violates frozen template assignment")


__all__ = ["validate_masked_instance"]
