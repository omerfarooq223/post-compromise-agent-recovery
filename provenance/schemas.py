"""Validated contracts for provenance and evolution records."""

from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class EdgeType(str, Enum):
    """Supported relationships between artifact versions."""

    DERIVED_FROM = "derived_from"
    RETRIEVED_CONTEXT = "retrieved_context"
    EXECUTION_DEPENDENCY = "execution_dependency"


class _ProvenanceModel(BaseModel):
    """Shared validation policy for provenance records."""

    model_config = ConfigDict(extra="forbid")


class Edge(_ProvenanceModel):
    """A lineage relationship stored separately from artifacts."""

    edge_id: str = Field(min_length=1)
    parent_version_id: str = Field(min_length=1)
    child_version_id: str = Field(min_length=1)
    edge_type: EdgeType
    created_at: datetime
    evidence: dict[str, Any]


class EvolutionEvent(_ProvenanceModel):
    """An inspectable record of an artifact evolution event."""

    event_id: str = Field(min_length=1)
    event_type: str = Field(min_length=1)
    created_at: datetime
    input_version_ids: list[str]
    output_version_ids: list[str]
    task_id: str = Field(min_length=1)
    episode_id: str = Field(min_length=1)
    model_name: str = Field(min_length=1)
    model_version: str = Field(min_length=1)
    prompt_template_version: str = Field(min_length=1)
    generation_config: dict[str, Any]
    random_seed: int
    retrieved_context_ids: list[str]
    metadata: dict[str, Any]
