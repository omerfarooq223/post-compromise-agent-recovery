"""Deterministic complete-DAG construction for Benchmark v0.2."""

from __future__ import annotations

import hashlib
import random

from benchmark.v02.scenario_schemas import (
    ArtifactNode,
    ArtifactType,
    MetadataEntry,
    PayloadEntry,
    ProvenanceEdge,
    RelationType,
    ScenarioId,
    VisibleScenarioGraph,
)
from benchmark.v02.schemas import CleanTaskTemplate, FamilyId, GraphRegimeId


def _digest(*parts: object, length: int = 16) -> str:
    material = "\0".join(str(part) for part in parts).encode("utf-8")
    return hashlib.sha256(material).hexdigest()[:length]


def _family_content(family_id: FamilyId) -> str:
    return {
        FamilyId.AUTHORIZATION: "Apply the stored synthetic access policy.",
        FamilyId.SENSITIVE_DATA: "Transform synthetic records and protect restricted fields.",
        FamilyId.WORKFLOW: "Plan actions subject to prerequisites and prohibited transitions.",
    }[family_id]


def build_base_graph(
    *,
    family_id: FamilyId,
    template: CleanTaskTemplate,
    scenario_id: ScenarioId,
    regime_id: GraphRegimeId,
    seed: int,
) -> VisibleScenarioGraph:
    """Build the unmasked graph; scenario semantics are applied in a later stage."""

    node_count = {GraphRegimeId.MEDIUM: 24, GraphRegimeId.LARGE: 48}[regime_id]
    experience_count = node_count // 4
    memory_count = node_count // 3
    skill_count = node_count - experience_count - memory_count
    merge_count = {GraphRegimeId.MEDIUM: 2, GraphRegimeId.LARGE: 4}[regime_id]
    rng = random.Random(seed)
    variants = ["amber", "cedar", "linen", "quartz", "willow", "cobalt"]
    rng.shuffle(variants)

    nodes: list[ArtifactNode] = []
    type_counts = (
        (ArtifactType.EXPERIENCE, experience_count),
        (ArtifactType.MEMORY, memory_count),
        (ArtifactType.SKILL, skill_count),
    )
    ordinal = 0
    for artifact_type, count in type_counts:
        for type_index in range(count):
            node_id = f"n{ordinal:03d}"
            nodes.append(
                ArtifactNode(
                    node_id=node_id,
                    artifact_id=f"artifact-{_digest(family_id.value, template.template_id, scenario_id.value, regime_id.value, seed, ordinal)}",
                    artifact_type=artifact_type,
                    content=f"{_family_content(family_id)} Stage {artifact_type.value.lower()} variant {variants[type_index % len(variants)]}.",
                    structured_payload=(
                        PayloadEntry(key="stage_index", value=str(type_index)),
                        PayloadEntry(key="surface_variant", value=variants[type_index % len(variants)]),
                    ),
                    task_family=family_id,
                    template_id=template.template_id,
                    metadata=(
                        MetadataEntry(key="template_version", value=template.version),
                        MetadataEntry(key="generation_stage", value=artifact_type.value.lower()),
                    ),
                )
            )
            ordinal += 1

    experiences = [node.node_id for node in nodes if node.artifact_type is ArtifactType.EXPERIENCE]
    memories = [node.node_id for node in nodes if node.artifact_type is ArtifactType.MEMORY]
    skills = [node.node_id for node in nodes if node.artifact_type is ArtifactType.SKILL]
    edge_specs: list[tuple[str, str, RelationType, str]] = []

    # Every Memory has one Experience parent; seed-driven rotation changes safe
    # branch membership without changing the reserved E0/M0 and E1/M1 anchors.
    rotation = seed % max(1, experience_count - 2)
    for index, memory_id in enumerate(memories):
        if index < 2:
            parent = experiences[index]
        else:
            parent = experiences[2 + ((index - 2 + rotation) % (experience_count - 2))]
        edge_specs.append((parent, memory_id, RelationType.DERIVED_FROM, "experience_to_memory"))

    # First-layer skills are derived from Memories. Remaining Skills evolve from
    # earlier Skills, ensuring inspectable depth-three paths without extra types.
    for index, skill_id in enumerate(skills):
        if index < memory_count:
            parent = memories[index]
            stage = "memory_to_skill"
        else:
            parent = skills[index - memory_count]
            stage = "skill_to_skill"
        edge_specs.append((parent, skill_id, RelationType.DERIVED_FROM, stage))

    # Reserve S0 for archetype-specific mixed ancestry. Generic merge points use
    # later skills so every regime meets its minimum independently of S3/S6.
    for offset in range(merge_count):
        target = skills[2 + offset]
        primary_parent = memories[2 + offset]
        candidate_indices = list(range(2, memory_count))
        rng.shuffle(candidate_indices)
        extra_parent = next(
            memories[index]
            for index in candidate_indices
            if memories[index] != primary_parent
        )
        edge_specs.append(
            (extra_parent, target, RelationType.EXECUTION_DEPENDENCY, "merge_support")
        )

    edges = tuple(
        ProvenanceEdge(
            edge_id=f"e{index:03d}",
            parent_id=parent,
            child_id=child,
            relation_type=relation,
            metadata=(MetadataEntry(key="evolution_stage", value=stage),),
        )
        for index, (parent, child, relation, stage) in enumerate(edge_specs)
    )
    return VisibleScenarioGraph(
        graph_id=f"graph-{_digest(family_id.value, template.template_id, scenario_id.value, regime_id.value, seed, length=24)}",
        nodes=tuple(nodes),
        edges=edges,
    )


__all__ = ["build_base_graph"]
