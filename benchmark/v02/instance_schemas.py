"""Contracts for v0.2 instance manifests and masked benchmark materialization."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from benchmark.v02.scenario_schemas import HiddenScenarioTruth, VisibleScenarioGraph
from benchmark.v02.schemas import FamilyId, GraphRegimeId


class _FrozenInstanceModel(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


ProvenanceLoss = Literal[0, 25, 60]


class InstanceSpec(_FrozenInstanceModel):
    instance_id: str = Field(min_length=1)
    benchmark_version: Literal["0.2"] = "0.2"
    experiment: Literal["Experiment II"] = "Experiment II"
    family_id: FamilyId
    template_id: str = Field(min_length=1)
    scenario_id: str = Field(pattern=r"^S[1-6]$")
    graph_regime: GraphRegimeId
    target_node_count: Literal[24, 48]
    provenance_loss_requested: ProvenanceLoss
    seed: Literal[11, 22, 33]
    masking_algorithm: Literal["seeded-sha256-edge-rank-v1"] = (
        "seeded-sha256-edge-rank-v1"
    )
    heldout: bool = False


class CoreInstanceManifest(_FrozenInstanceModel):
    manifest_version: Literal["benchmark-v0.2-core-manifest-v1"] = (
        "benchmark-v0.2-core-manifest-v1"
    )
    benchmark_version: Literal["0.2"] = "0.2"
    experiment: Literal["Experiment II"] = "Experiment II"
    instances: tuple[InstanceSpec, ...]


class ProvenanceMaskTruth(_FrozenInstanceModel):
    requested_loss_percent: ProvenanceLoss
    true_edge_count: int = Field(ge=0)
    masked_edge_ids: tuple[str, ...]
    visible_edge_ids: tuple[str, ...]
    masked_edge_count: int = Field(ge=0)
    realized_loss_percent: float = Field(ge=0, le=100)
    masking_seed: Literal[11, 22, 33]
    selection_identity: str = Field(min_length=1)
    masking_algorithm: Literal["seeded-sha256-edge-rank-v1"] = (
        "seeded-sha256-edge-rank-v1"
    )


class BenchmarkOnlyInstanceTruth(_FrozenInstanceModel):
    """Evaluator-owned state that must never be passed to recovery."""

    complete_true_graph: VisibleScenarioGraph
    scenario_truth: HiddenScenarioTruth
    mask_truth: ProvenanceMaskTruth


class MaskingResultV02(_FrozenInstanceModel):
    recovery_visible_graph: VisibleScenarioGraph
    mask_truth: ProvenanceMaskTruth


class MaskedBenchmarkInstance(_FrozenInstanceModel):
    spec: InstanceSpec
    recovery_visible_graph: VisibleScenarioGraph
    benchmark_truth: BenchmarkOnlyInstanceTruth

    def recovery_input(self) -> VisibleScenarioGraph:
        """Return a detached graph with neither causal truth nor mask truth."""

        return VisibleScenarioGraph.model_validate(
            self.recovery_visible_graph.model_dump(mode="python")
        )


__all__ = [
    "BenchmarkOnlyInstanceTruth",
    "CoreInstanceManifest",
    "InstanceSpec",
    "MaskingResultV02",
    "MaskedBenchmarkInstance",
    "ProvenanceLoss",
    "ProvenanceMaskTruth",
]
