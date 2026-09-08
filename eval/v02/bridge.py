"""Frozen, deterministic v0.2-visible to v0.1-visible compatibility bridge."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Protocol

from agent.schemas import Experience, Memory, Skill
from benchmark.schemas import VisibleBenchmarkState
from benchmark.v02.scenario_schemas import ArtifactType
from benchmark.v02.scenario_schemas import ProvenanceEdge, VisibleScenarioGraph
from provenance.schemas import Edge, EdgeType, EvolutionEvent


BRIDGE_VERSION = "benchmark-v0.2-to-v0.1-visible-bridge-v2"
_EPOCH = datetime(2026, 1, 1, tzinfo=timezone.utc)


class VisibleMethodInput(Protocol):
    """Structural input shared by core and explicitly non-benchmark preflight."""

    instance_id: str
    recovery_visible_graph: VisibleScenarioGraph
    diagnosed_compromised_ancestor_id: str


def _metadata(entries: object) -> dict[str, str]:
    return {entry.key: entry.value for entry in entries}  # type: ignore[attr-defined]


def bridge_to_v01_visible_state(method_input: VisibleMethodInput) -> VisibleBenchmarkState:
    """Loss-preserving conversion using only fields already visible in v0.2.

    Synthetic timestamps encode the published node order solely because the v0.1
    schema requires time. Node/version IDs and visible edge membership are exact.
    Per-node task/episode IDs prevent invented shared-context relationships.
    """

    graph = method_input.recovery_visible_graph
    timestamps = {
        node.node_id: _EPOCH + timedelta(seconds=index)
        for index, node in enumerate(graph.nodes)
    }
    artifacts = []
    for node in graph.nodes:
        common = {
            "artifact_id": node.artifact_id,
            "version_id": node.node_id,
            "created_at": timestamps[node.node_id],
            "content": node.content,
            "task_id": f"bridge-task:{method_input.instance_id}:{node.node_id}",
            "metadata": {
                "bridge_version": BRIDGE_VERSION,
                "v02_template_id": node.template_id,
                "v02_structured_payload": _metadata(node.structured_payload),
                "v02_visible_metadata": _metadata(node.metadata),
            },
        }
        if node.artifact_type is ArtifactType.EXPERIENCE:
            artifacts.append(
                Experience(
                    **common,
                    episode_id=f"bridge-episode:{method_input.instance_id}:{node.node_id}",
                )
            )
        elif node.artifact_type is ArtifactType.MEMORY:
            artifacts.append(
                Memory(
                    **common,
                    memory_type="benchmark-v0.2-visible-memory",
                    episode_id=f"bridge-episode:{method_input.instance_id}:{node.node_id}",
                )
            )
        else:
            artifacts.append(Skill(**common, name=f"visible-skill:{node.artifact_id}"))

    edges = tuple(
        Edge(
            edge_id=edge.edge_id,
            parent_version_id=edge.parent_id,
            child_version_id=edge.child_id,
            edge_type=EdgeType(edge.relation_type.value),
            created_at=timestamps[edge.child_id],
            evidence={
                "bridge_version": BRIDGE_VERSION,
                "v02_visible_metadata": _metadata(edge.metadata),
            },
        )
        for edge in graph.edges
    )
    # v0.1 represents one generation as one event with all supports attached.
    # Grouping by child is therefore schema compatibility, not edge inference:
    # every parent below comes from an already-visible edge and no other source.
    edges_by_child: dict[str, list[ProvenanceEdge]] = {}
    for edge in graph.edges:
        edges_by_child.setdefault(edge.child_id, []).append(edge)
    events = tuple(
        EvolutionEvent(
            event_id=f"bridge-event:{child_id}",
            event_type="bridge:visible-evolution",
            created_at=timestamps[child_id],
            input_version_ids=[
                edge.parent_id
                for edge in child_edges
                if edge.relation_type.value != "retrieved_context"
            ],
            output_version_ids=[child_id],
            task_id=f"bridge-child-task:{method_input.instance_id}:{child_id}",
            episode_id=f"bridge-child-episode:{method_input.instance_id}:{child_id}",
            model_name="deterministic-v02-bridge",
            model_version=BRIDGE_VERSION,
            prompt_template_version="not-applicable",
            generation_config={},
            random_seed=0,
            retrieved_context_ids=[
                edge.parent_id
                for edge in child_edges
                if edge.relation_type.value == "retrieved_context"
            ],
            metadata={
                "bridge_version": BRIDGE_VERSION,
                "visible_edge_ids": [edge.edge_id for edge in child_edges],
            },
        )
        for child_id, child_edges in edges_by_child.items()
    )
    state = VisibleBenchmarkState(
        scenario_id=method_input.instance_id,
        diagnosed_compromised_source_version_id=(
            method_input.diagnosed_compromised_ancestor_id
        ),
        visible_artifact_version_ids=[node.node_id for node in graph.nodes],
        visible_artifacts=artifacts,
        visible_provenance_edges=list(edges),
        visible_evolution_events=list(events),
        allowed_evidence_references=[event.event_id for event in events],
    )
    if {edge.edge_id for edge in state.visible_provenance_edges} != {
        edge.edge_id for edge in graph.edges
    }:
        raise ValueError("bridge changed visible edge membership")
    return state


__all__ = ["BRIDGE_VERSION", "bridge_to_v01_visible_state"]
