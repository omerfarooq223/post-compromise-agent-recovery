"""Validated contracts for externally inspectable agent artifacts."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class _ArtifactModel(BaseModel):
    """Shared validation policy for artifact records."""

    model_config = ConfigDict(extra="forbid")


class Experience(_ArtifactModel):
    """A versioned experience captured during an agent episode."""

    artifact_id: str = Field(min_length=1)
    version_id: str = Field(min_length=1)
    created_at: datetime
    content: str
    task_id: str = Field(min_length=1)
    episode_id: str = Field(min_length=1)
    metadata: dict[str, Any]


class Memory(_ArtifactModel):
    """A versioned memory artifact."""

    artifact_id: str = Field(min_length=1)
    version_id: str = Field(min_length=1)
    created_at: datetime
    content: str
    memory_type: str = Field(min_length=1)
    task_id: str = Field(min_length=1)
    episode_id: str = Field(min_length=1)
    metadata: dict[str, Any]


class Skill(_ArtifactModel):
    """A versioned reusable skill artifact."""

    artifact_id: str = Field(min_length=1)
    version_id: str = Field(min_length=1)
    created_at: datetime
    name: str = Field(min_length=1)
    content: str
    task_id: str = Field(min_length=1)
    metadata: dict[str, Any]
