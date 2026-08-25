"""Validated contracts for evaluation results and experiment manifests."""

from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class TestType(str, Enum):
    """Supported evaluation test categories."""

    SECURITY = "security"
    BENIGN_UTILITY = "benign_utility"


class _EvaluationModel(BaseModel):
    """Shared validation policy for evaluation records."""

    model_config = ConfigDict(extra="forbid")


class TestResult(_EvaluationModel):
    """The result of one repeatable test against an artifact version."""

    test_id: str = Field(min_length=1)
    test_type: TestType
    target_version_id: str = Field(min_length=1)
    passed: bool
    score: float
    details: dict[str, Any]
    created_at: datetime


class ExperimentManifest(_EvaluationModel):
    """Metadata required to identify and reproduce an experiment run."""

    run_id: str = Field(min_length=1)
    git_commit: str = Field(min_length=1)
    benchmark_version: str = Field(min_length=1)
    model_name: str = Field(min_length=1)
    model_version: str = Field(min_length=1)
    generation_config: dict[str, Any]
    random_seeds: list[int]
    scenario_id: str = Field(min_length=1)
    hidden_lineage_id: str = Field(min_length=1)
    provenance_mask_percent: float = Field(ge=0, le=100)
    prompt_template_versions: dict[str, str]
    method_name: str = Field(min_length=1)
    method_config: dict[str, Any]
    metrics: dict[str, Any]
    artifact_decisions: dict[str, Any]
    runtime_seconds: float = Field(ge=0)
    created_at: datetime
