"""Evaluation-layer row contract for proposed recovery and its ablations."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, StrictFloat, StrictInt, model_validator

from eval.final_baseline_metrics import RateCounts


class FinalRecoveryRow(BaseModel):
    """One terminal proposed-method cell, including research boundaries."""

    model_config = ConfigDict(extra="forbid", frozen=True, allow_inf_nan=False)

    cell_id: str
    evaluation_version: str
    benchmark_version: str
    collector_version: str
    cad_extension_version: str
    method: str
    scenario_id: str
    scenario_family: str
    cad: int | None = Field(ge=0)
    requested_masking: int = Field(ge=0, le=100)
    realized_masking: float | None = Field(ge=0, le=100)
    masking_seed: int
    oracle: bool = False
    deployable: bool = True
    config_sha256: str
    visible_input_sha256: str | None
    frozen_output_sha256: str | None
    status: Literal[
        "SUCCESS", "METHOD_BOUNDARY", "EXECUTION_FAILURE", "EVALUATION_FAILURE"
    ]
    outcome: Literal[
        "RECOVERY_ACCEPTED",
        "RECOVERY_REJECTED",
        "METHOD_INABILITY",
        "EXECUTION_FAILURE",
    ]
    method_boundary_reason: str | None = None
    execution_failure_reason: str | None = None
    metrics: dict[str, StrictFloat | StrictInt | None]
    rate_counts: dict[str, RateCounts]
    null_reasons: dict[str, str]
    changed_identity_ids: tuple[str, ...] = ()
    changed_version_ids: tuple[str, ...] = ()
    quarantined_count: int | None = Field(default=None, ge=0)
    regenerated_count: int | None = Field(default=None, ge=0)
    rollback_count: int | None = Field(default=None, ge=0)
    runtime_seconds: float = Field(ge=0)
    evaluation_runtime_seconds: float = Field(ge=0)
    cell_runtime_seconds: float = Field(ge=0)
    baseline_metadata: dict = Field(default_factory=dict)
    diagnostics: dict = Field(default_factory=dict)

    @model_validator(mode="after")
    def consistent(self):
        if self.oracle or not self.deployable:
            raise ValueError("proposed recovery rows must be deployable and non-oracle")
        if self.status == "SUCCESS":
            if self.method_boundary_reason or self.execution_failure_reason:
                raise ValueError("successful rows cannot carry failure reasons")
            if self.outcome not in ("RECOVERY_ACCEPTED", "RECOVERY_REJECTED"):
                raise ValueError("completed recovery requires a verification outcome")
        elif self.status == "METHOD_BOUNDARY":
            if not self.method_boundary_reason or self.execution_failure_reason:
                raise ValueError("method boundaries require only a boundary reason")
            if self.outcome != "METHOD_INABILITY":
                raise ValueError("method boundary must remain method inability")
        else:
            if not self.execution_failure_reason or self.method_boundary_reason:
                raise ValueError("execution/evaluation failures require only failure reason")
            if self.outcome != "EXECUTION_FAILURE":
                raise ValueError("failed execution cannot claim a recovery outcome")
        if self.status in ("SUCCESS", "METHOD_BOUNDARY") and not self.frozen_output_sha256:
            raise ValueError("terminal method output must be frozen before evaluation")
        for key, value in self.metrics.items():
            if value is None and not self.null_reasons.get(key):
                raise ValueError(f"null metric needs a reason: {key}")
            if value is not None and value < 0:
                raise ValueError("metrics cannot be negative")
        for key, counts in self.rate_counts.items():
            expected = counts.numerator / counts.denominator if counts.denominator else None
            if self.metrics.get(key) != expected:
                raise ValueError(f"rate/count mismatch: {key}")
        if self.metrics.get("changed_artifact_identities") not in (
            None,
            len(self.changed_identity_ids),
        ):
            raise ValueError("changed identity count mismatch")
        return self
