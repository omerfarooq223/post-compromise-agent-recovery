"""Thin v0.2 adapter around the frozen Benchmark-v0.1 masking semantics."""

from __future__ import annotations

from benchmark.masking import (
    SELECTION_RULE_VERSION,
    realized_masking_percent,
    select_hidden_edge_ids_v01,
)
from benchmark.v02.instance_schemas import MaskingResultV02, ProvenanceMaskTruth
from benchmark.v02.scenario_schemas import GeneratedScenario, VisibleScenarioGraph
from benchmark.v02.scenario_validation import validate_generated_scenario


PROVENANCE_LOSS_LEVELS_V02 = (0, 25, 60)


def apply_provenance_mask_v02(
    scenario: GeneratedScenario,
    *,
    requested_loss_percent: int,
) -> MaskingResultV02:
    """Hide selected true edges without reading or changing causal truth.

    Selection is delegated directly to the frozen v0.1 SHA-256 ranking. The
    adapter deliberately supplies only the complete edge list, the stable
    loss-independent graph identity, the frozen seed, and requested loss.
    """

    if requested_loss_percent not in PROVENANCE_LOSS_LEVELS_V02:
        raise ValueError("Benchmark v0.2 provenance loss must be 0, 25, or 60")
    validate_generated_scenario(scenario)
    true_edges = scenario.visible_graph.edges
    masked_ids = select_hidden_edge_ids_v01(
        true_edges,  # type: ignore[arg-type] -- selector consumes stable edge_id only.
        scenario_id=scenario.visible_graph.graph_id,
        masking_seed=scenario.metadata.seed,
        requested_percent=requested_loss_percent,
    )
    masked_set = set(masked_ids)
    visible_edges = tuple(
        edge for edge in true_edges if edge.edge_id not in masked_set
    )
    # Nodes and contents are reconstructed byte-for-byte from the base graph;
    # provenance loss is edge visibility only and never scenario regeneration.
    visible_graph = VisibleScenarioGraph.model_validate(
        {
            "graph_id": scenario.visible_graph.graph_id,
            "nodes": [
                node.model_dump(mode="python")
                for node in scenario.visible_graph.nodes
            ],
            "edges": [edge.model_dump(mode="python") for edge in visible_edges],
        }
    )
    true_count = len(true_edges)
    masked_count = len(masked_ids)
    mask_truth = ProvenanceMaskTruth(
        requested_loss_percent=requested_loss_percent,
        true_edge_count=true_count,
        masked_edge_ids=masked_ids,
        visible_edge_ids=tuple(edge.edge_id for edge in visible_edges),
        masked_edge_count=masked_count,
        realized_loss_percent=realized_masking_percent(true_count, masked_count),
        masking_seed=scenario.metadata.seed,
        selection_identity=scenario.visible_graph.graph_id,
        masking_algorithm=SELECTION_RULE_VERSION,
    )
    return MaskingResultV02(
        recovery_visible_graph=visible_graph,
        mask_truth=mask_truth,
    )


__all__ = ["PROVENANCE_LOSS_LEVELS_V02", "apply_provenance_mask_v02"]
