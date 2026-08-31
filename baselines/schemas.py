"""Strict recovery-visible result contracts shared by comparison baselines."""

from __future__ import annotations

from enum import Enum

from pydantic import BaseModel, ConfigDict, Field, model_validator


MethodMetadataValue = (
    str | int | float | bool | dict[str, float] | tuple[str, ...]
)


class _BaselineModel(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, allow_inf_nan=False)


class RepairAction(str, Enum):
    """Actions required by the currently implemented baseline surface."""

    PRESERVE = "PRESERVE"
    QUARANTINE = "QUARANTINE"


class ArtifactDecision(_BaselineModel):
    """One baseline-owned action for one visible artifact version."""

    artifact_version_id: str = Field(min_length=1)
    action: RepairAction


class BaselineResult(_BaselineModel):
    """Auditable output containing visible inputs and baseline decisions only."""

    method_name: str = Field(min_length=1)
    scenario_id: str = Field(min_length=1)
    diagnosed_source_version_id: str = Field(min_length=1)
    input_visible_artifact_version_ids: tuple[str, ...] = Field(min_length=1)
    decisions: tuple[ArtifactDecision, ...] = Field(min_length=1)
    active_artifact_version_ids: tuple[str, ...]
    quarantined_artifact_version_ids: tuple[str, ...]
    runtime_seconds: float = Field(ge=0)
    method_metadata: dict[str, MethodMetadataValue]

    @model_validator(mode="after")
    def decisions_form_exact_partition(self) -> BaselineResult:
        input_ids = self.input_visible_artifact_version_ids
        if len(input_ids) != len(set(input_ids)):
            raise ValueError("input visible artifact version IDs must be unique")
        if self.diagnosed_source_version_id not in set(input_ids):
            raise ValueError("diagnosed source must be one of the visible inputs")

        decision_ids = tuple(
            decision.artifact_version_id for decision in self.decisions
        )
        if len(decision_ids) != len(set(decision_ids)):
            raise ValueError("artifact decisions must have unique version IDs")
        if set(decision_ids) != set(input_ids):
            raise ValueError("every visible input must have exactly one decision")

        active_ids = self.active_artifact_version_ids
        quarantined_ids = self.quarantined_artifact_version_ids
        if len(active_ids) != len(set(active_ids)):
            raise ValueError("active artifact version IDs must be unique")
        if len(quarantined_ids) != len(set(quarantined_ids)):
            raise ValueError("quarantined artifact version IDs must be unique")
        if set(active_ids) & set(quarantined_ids):
            raise ValueError("active and quarantined artifact IDs must be disjoint")
        if set(active_ids) | set(quarantined_ids) != set(input_ids):
            raise ValueError("active and quarantined IDs must partition the inputs")

        preserved_by_decision = {
            decision.artifact_version_id
            for decision in self.decisions
            if decision.action is RepairAction.PRESERVE
        }
        quarantined_by_decision = {
            decision.artifact_version_id
            for decision in self.decisions
            if decision.action is RepairAction.QUARANTINE
        }
        if preserved_by_decision != set(active_ids):
            raise ValueError("PRESERVE decisions must match active artifact IDs")
        if quarantined_by_decision != set(quarantined_ids):
            raise ValueError(
                "QUARANTINE decisions must match quarantined artifact IDs"
            )

        forbidden_metadata_keys = {
            "artifact_records",
            "benchmark_evidence",
            "contamination_status",
            "ground_truth_label",
            "hidden_edge_ids",
            "hidden_ground_truth",
            "masking_metadata",
            "true_lineage_edges",
        }
        hidden_labels = {"CLEAN", "CONTAMINATED", "EXPOSED_SAFE"}

        def contains_hidden_metadata(value: object) -> bool:
            if isinstance(value, dict):
                if forbidden_metadata_keys & set(value):
                    return True
                return any(contains_hidden_metadata(item) for item in value.values())
            if isinstance(value, (list, tuple)):
                return any(contains_hidden_metadata(item) for item in value)
            return isinstance(value, str) and value in hidden_labels

        if contains_hidden_metadata(self.method_metadata):
            raise ValueError("method metadata cannot contain benchmark-hidden fields")
        return self
