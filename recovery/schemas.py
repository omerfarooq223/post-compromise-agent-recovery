"""Recovery-facing contracts for missing-lineage evidence hypotheses."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


INFERENCE_CONTRACT_VERSION = "week4-step1-missing-lineage-v1"


class CandidateEdgeRecord(BaseModel):
    """Directional candidate edge with transparent visible-evidence features."""

    model_config = ConfigDict(
        extra="forbid",
        frozen=True,
        allow_inf_nan=False,
    )

    contract_version: Literal["week4-step1-missing-lineage-v1"] = (
        INFERENCE_CONTRACT_VERSION
    )
    candidate_edge_id: str = Field(min_length=1)
    parent_version_id: str = Field(min_length=1)
    child_version_id: str = Field(min_length=1)
    semantic_score: float = Field(strict=True, ge=0.0, le=1.0)
    temporal_score: float = Field(strict=True, ge=0.0, le=1.0)
    retrieval_evidence_score: float = Field(strict=True, ge=0.0, le=1.0)
    shared_context_score: float = Field(strict=True, ge=0.0, le=1.0)
    evidence_explanation: tuple[str, ...] = Field(min_length=1)
    combined_score: float | None = Field(
        default=None,
        strict=True,
        ge=0.0,
        le=1.0,
    )
    rank: int | None = Field(default=None, strict=True, ge=1)

    @model_validator(mode="after")
    def reject_self_edge(self) -> CandidateEdgeRecord:
        if self.parent_version_id == self.child_version_id:
            raise ValueError("candidate parent and child must be different versions")
        if any(not explanation.strip() for explanation in self.evidence_explanation):
            raise ValueError("evidence explanations must be non-empty")
        if (self.combined_score is None) != (self.rank is None):
            raise ValueError("combined score and rank must be populated together")
        return self
