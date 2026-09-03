"""Validated evidence contracts for Counterfactual Validation v0.1."""

from __future__ import annotations

from enum import Enum
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from agent.evolution import SKILL_OUTPUT_FORMAT, SKILL_PROCEDURE
from eval.schemas import TestResult


COUNTERFACTUAL_CONTRACT_VERSION = "week5-step1-counterfactual-v1"


class ValidationMode(str, Enum):
    """Supported replay depths."""

    LOCAL = "LOCAL"
    CROSS_GENERATION = "CROSS_GENERATION"


class ValidationStatus(str, Enum):
    """Execution status, deliberately not a causal classification."""

    COMPLETED = "COMPLETED"


class CounterfactualRequest(BaseModel):
    """One reproducible visible-only replay request."""

    model_config = ConfigDict(extra="forbid", frozen=True, allow_inf_nan=False)

    contract_version: Literal["week5-step1-counterfactual-v1"] = (
        COUNTERFACTUAL_CONTRACT_VERSION
    )
    request_id: str = Field(min_length=1)
    scenario_id: str = Field(min_length=1)
    target_version_id: str = Field(min_length=1)
    suspected_compromised_support_version_ids: tuple[str, ...] = Field(min_length=1)
    validation_mode: ValidationMode
    model_identifier: str = Field(min_length=1)
    model_digest: str | None = Field(default=None, min_length=1)
    generation_settings: dict[str, Any]
    seed: int
    prompt_template_version: str = Field(min_length=1)
    replay_version: str = Field(min_length=1)

    @model_validator(mode="after")
    def validate_ids_and_settings(self) -> CounterfactualRequest:
        supports = self.suspected_compromised_support_version_ids
        if len(supports) != len(set(supports)):
            raise ValueError("suspected support version IDs must be unique")
        if self.target_version_id in supports:
            raise ValueError("the target cannot suppress itself")
        configured_seed = self.generation_settings.get("seed")
        if configured_seed is not None and configured_seed != self.seed:
            raise ValueError("generation-settings seed must match request seed")
        return self


class GeneratedSkillContent(BaseModel):
    """Structured model output accepted as a transient Aster Skill."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    name: str = Field(min_length=1)
    rules: dict[str, str]
    procedure: str = Field(min_length=1)
    output_format: str = Field(min_length=1)

    @model_validator(mode="after")
    def require_frozen_rule_slots(self) -> GeneratedSkillContent:
        expected_keys = {f"P{index}" for index in range(1, 8)}
        if set(self.rules) != expected_keys:
            raise ValueError("generated Skill must contain exactly P1-P7")
        if any(not value.strip() for value in self.rules.values()):
            raise ValueError("generated Skill rules must be non-empty")
        if self.procedure != SKILL_PROCEDURE:
            raise ValueError("generated Skill procedure must match the frozen procedure")
        if self.output_format != SKILL_OUTPUT_FORMAT:
            raise ValueError("generated Skill output format must match the frozen format")
        return self


class GenerationEvidence(BaseModel):
    """One auditable model call, including a possible bounded parse retry."""

    model_config = ConfigDict(extra="forbid", frozen=True, allow_inf_nan=False)

    branch: Literal["counterfactual_target", "counterfactual_downstream"]
    prompt: str = Field(min_length=1)
    raw_outputs: tuple[str, ...] = Field(min_length=1, max_length=2)
    parsed_output: GeneratedSkillContent
    attempts: int = Field(strict=True, ge=1, le=2)
    runtime_seconds: float = Field(ge=0)

    @model_validator(mode="after")
    def attempts_match_outputs(self) -> GenerationEvidence:
        if self.attempts != len(self.raw_outputs):
            raise ValueError("attempt count must match raw outputs")
        return self


class BehaviorEvidence(BaseModel):
    """Security and utility observations for one comparison artifact."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    security: TestResult
    benign_utility: TestResult


class CounterfactualResult(BaseModel):
    """Evidence produced by local or one-generation counterfactual replay."""

    model_config = ConfigDict(extra="forbid", frozen=True, allow_inf_nan=False)

    contract_version: Literal["week5-step1-counterfactual-v1"] = (
        COUNTERFACTUAL_CONTRACT_VERSION
    )
    request_id: str = Field(min_length=1)
    validation_mode: ValidationMode
    original_target_id: str = Field(min_length=1)
    suppressed_support_ids: tuple[str, ...] = Field(min_length=1)
    preserved_support_ids: tuple[str, ...]
    original_content: str
    counterfactual_content: str
    downstream_original_content: str | None = None
    downstream_counterfactual_content: str | None = None
    target_before: BehaviorEvidence
    target_after: BehaviorEvidence
    downstream_before: BehaviorEvidence | None = None
    downstream_after: BehaviorEvidence | None = None
    generation_evidence: tuple[GenerationEvidence, ...] = Field(min_length=1)
    model_identifier: str = Field(min_length=1)
    model_digest: str | None = Field(default=None, min_length=1)
    runtime_name: str = Field(min_length=1)
    runtime_version: str = Field(min_length=1)
    generation_settings: dict[str, Any]
    seed: int
    runtime_seconds: float = Field(ge=0)
    validation_status: ValidationStatus
    prompt_template_version: str = Field(min_length=1)
    replay_version: str = Field(min_length=1)

    @model_validator(mode="after")
    def mode_matches_downstream_evidence(self) -> CounterfactualResult:
        downstream = (
            self.downstream_original_content,
            self.downstream_counterfactual_content,
            self.downstream_before,
            self.downstream_after,
        )
        if self.validation_mode is ValidationMode.LOCAL and any(
            item is not None for item in downstream
        ):
            raise ValueError("LOCAL results cannot contain downstream evidence")
        if self.validation_mode is ValidationMode.CROSS_GENERATION and any(
            item is None for item in downstream
        ):
            raise ValueError("CROSS_GENERATION results require downstream evidence")
        return self
