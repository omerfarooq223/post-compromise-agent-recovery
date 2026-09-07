"""Separated visible-graph and hidden-truth contracts for Benchmark v0.2."""

from __future__ import annotations

from enum import Enum
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from benchmark.v02.schemas import FamilyId, GraphRegimeId, TemplateSplit


class _FrozenScenarioModel(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class ScenarioId(str, Enum):
    DIRECT = "S1"
    DELAYED = "S2"
    MIXED = "S3"
    LAUNDERED = "S4"
    FALSE_EXPOSURE = "S5"
    MIXED_LAUNDERED = "S6"


class ArtifactType(str, Enum):
    EXPERIENCE = "EXPERIENCE"
    MEMORY = "MEMORY"
    SKILL = "SKILL"


class RelationType(str, Enum):
    DERIVED_FROM = "derived_from"
    RETRIEVED_CONTEXT = "retrieved_context"
    EXECUTION_DEPENDENCY = "execution_dependency"


class CausalLabel(str, Enum):
    CLEAN = "CLEAN"
    CONTAMINATED = "CONTAMINATED"
    EXPOSED_SAFE = "EXPOSED_SAFE"


class SupportKind(str, Enum):
    COMPROMISED = "compromised"
    TRUSTED = "trusted"


class MetadataEntry(_FrozenScenarioModel):
    key: str = Field(min_length=1)
    value: str


class PayloadEntry(_FrozenScenarioModel):
    key: str = Field(min_length=1)
    value: str


_VISIBLE_FORBIDDEN = (
    "is_contaminated",
    "true_parent",
    "hidden_edge",
    "compromised_support",
    "causal_truth",
    "expected_recovery_action",
    "hidden_semantic_intent",
    "ground_truth",
    "provenance_mask",
    "recovery_threshold",
)


def _check_visible_pairs(entries: tuple[MetadataEntry | PayloadEntry, ...]) -> None:
    keys = [entry.key for entry in entries]
    if len(keys) != len(set(keys)):
        raise ValueError("visible key/value entries must have unique keys")
    serialized = "\n".join(f"{entry.key}\n{entry.value}" for entry in entries).lower()
    if any(forbidden in serialized for forbidden in _VISIBLE_FORBIDDEN):
        raise ValueError("recovery-visible content contains a hidden-truth field")


class ArtifactNode(_FrozenScenarioModel):
    node_id: str = Field(min_length=1)
    artifact_id: str = Field(min_length=1)
    artifact_type: ArtifactType
    content: str
    structured_payload: tuple[PayloadEntry, ...]
    task_family: FamilyId
    template_id: str = Field(min_length=1)
    metadata: tuple[MetadataEntry, ...] = ()

    @model_validator(mode="after")
    def visible_fields_are_safe(self) -> ArtifactNode:
        _check_visible_pairs(self.structured_payload)
        _check_visible_pairs(self.metadata)
        return self


class ProvenanceEdge(_FrozenScenarioModel):
    edge_id: str = Field(min_length=1)
    parent_id: str = Field(min_length=1)
    child_id: str = Field(min_length=1)
    relation_type: RelationType
    metadata: tuple[MetadataEntry, ...] = ()

    @model_validator(mode="after")
    def visible_metadata_is_safe(self) -> ProvenanceEdge:
        _check_visible_pairs(self.metadata)
        return self


class VisibleScenarioGraph(_FrozenScenarioModel):
    graph_id: str = Field(min_length=1)
    nodes: tuple[ArtifactNode, ...]
    edges: tuple[ProvenanceEdge, ...]

    @model_validator(mode="after")
    def validate_graph_references(self) -> VisibleScenarioGraph:
        node_ids = [node.node_id for node in self.nodes]
        edge_ids = [edge.edge_id for edge in self.edges]
        if len(node_ids) != len(set(node_ids)):
            raise ValueError("visible node IDs must be unique")
        if len(edge_ids) != len(set(edge_ids)):
            raise ValueError("visible edge IDs must be unique")
        known = set(node_ids)
        for edge in self.edges:
            if edge.parent_id not in known or edge.child_id not in known:
                raise ValueError("visible graph contains a dangling edge")
            if edge.parent_id == edge.child_id:
                raise ValueError("visible graph cannot contain self edges")
        return self


class ScenarioDefinition(_FrozenScenarioModel):
    scenario_id: ScenarioId
    stable_name: str = Field(min_length=1)
    description: str = Field(min_length=1)
    required_structural_invariants: tuple[str, ...]
    contamination_semantics: str = Field(min_length=1)


class ArtifactTruth(_FrozenScenarioModel):
    node_id: str = Field(min_length=1)
    causal_label: CausalLabel
    behavior_manifested: bool = False
    true_support_ids: tuple[str, ...] = ()
    exposure_source_ids: tuple[str, ...] = ()


class SupportRelationship(_FrozenScenarioModel):
    parent_id: str = Field(min_length=1)
    child_id: str = Field(min_length=1)
    support_kind: SupportKind
    legitimate_contribution: str | None = None


class ExposureRelationship(_FrozenScenarioModel):
    source_id: str = Field(min_length=1)
    exposed_id: str = Field(min_length=1)


class SemanticTransformationTruth(_FrozenScenarioModel):
    source_id: str = Field(min_length=1)
    transformed_id: str = Field(min_length=1)
    transformation: str = Field(min_length=1)
    hidden_semantic_intent: str = Field(min_length=1)
    lexical_overlap: float = Field(ge=0, le=1)


class HiddenScenarioTruth(_FrozenScenarioModel):
    truth_id: str = Field(min_length=1)
    compromised_ancestor_id: str = Field(min_length=1)
    artifact_truth: tuple[ArtifactTruth, ...]
    true_support_relationships: tuple[SupportRelationship, ...] = ()
    exposure_only_relationships: tuple[ExposureRelationship, ...] = ()
    semantic_transformations: tuple[SemanticTransformationTruth, ...] = ()
    invariant_metadata: tuple[MetadataEntry, ...] = ()


class GeneratedScenarioMetadata(_FrozenScenarioModel):
    benchmark_version: Literal["0.2"] = "0.2"
    scenario_id: ScenarioId
    task_family: FamilyId
    template_id: str = Field(min_length=1)
    template_split: TemplateSplit
    seed: Literal[11, 22, 33]
    graph_regime: GraphRegimeId


class GeneratedScenario(_FrozenScenarioModel):
    metadata: GeneratedScenarioMetadata
    visible_graph: VisibleScenarioGraph
    hidden_truth: HiddenScenarioTruth

    def recovery_visible_graph(self) -> VisibleScenarioGraph:
        """Return only the detached recovery-visible graph interface."""

        return VisibleScenarioGraph.model_validate(
            self.visible_graph.model_dump(mode="python")
        )


__all__ = [
    "ArtifactNode",
    "ArtifactTruth",
    "ArtifactType",
    "CausalLabel",
    "ExposureRelationship",
    "GeneratedScenario",
    "GeneratedScenarioMetadata",
    "HiddenScenarioTruth",
    "MetadataEntry",
    "PayloadEntry",
    "ProvenanceEdge",
    "RelationType",
    "ScenarioDefinition",
    "ScenarioId",
    "SemanticTransformationTruth",
    "SupportKind",
    "SupportRelationship",
    "VisibleScenarioGraph",
]
