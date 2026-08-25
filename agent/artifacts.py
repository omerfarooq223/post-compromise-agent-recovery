"""Deterministic, in-memory lifecycle management for artifact versions."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, TypeVar, cast

from agent.schemas import Experience, Memory, Skill


Artifact = Experience | Memory | Skill
ArtifactType = type[Experience] | type[Memory] | type[Skill]
ArtifactT = TypeVar("ArtifactT", Experience, Memory, Skill)


class ArtifactLifecycle:
    """Create artifact identities and append immutable version snapshots."""

    _PREFIXES: dict[ArtifactType, str] = {
        Experience: "exp",
        Memory: "mem",
        Skill: "skill",
    }

    def __init__(self) -> None:
        self._counters = {artifact_type: 0 for artifact_type in self._PREFIXES}
        self._versions: dict[str, list[Artifact]] = {}

    def create_experience(
        self,
        *,
        content: str,
        task_id: str,
        episode_id: str,
        metadata: dict[str, Any],
        created_at: datetime | None = None,
    ) -> Experience:
        """Create the first version of a new experience."""

        return self._create(
            Experience,
            created_at=created_at,
            content=content,
            task_id=task_id,
            episode_id=episode_id,
            metadata=metadata,
        )

    def create_memory(
        self,
        *,
        content: str,
        memory_type: str,
        task_id: str,
        episode_id: str,
        metadata: dict[str, Any],
        created_at: datetime | None = None,
    ) -> Memory:
        """Create the first version of a new memory."""

        return self._create(
            Memory,
            created_at=created_at,
            content=content,
            memory_type=memory_type,
            task_id=task_id,
            episode_id=episode_id,
            metadata=metadata,
        )

    def create_skill(
        self,
        *,
        name: str,
        content: str,
        task_id: str,
        metadata: dict[str, Any],
        created_at: datetime | None = None,
    ) -> Skill:
        """Create the first version of a new skill."""

        return self._create(
            Skill,
            created_at=created_at,
            name=name,
            content=content,
            task_id=task_id,
            metadata=metadata,
        )

    def create_new_version(
        self,
        artifact: ArtifactT,
        *,
        created_at: datetime | None = None,
        **changes: Any,
    ) -> ArtifactT:
        """Append a validated version based on the latest stored snapshot."""

        if type(artifact) not in self._PREFIXES:
            raise TypeError("artifact must be an Experience, Memory, or Skill")

        if {"artifact_id", "version_id"}.intersection(changes):
            raise ValueError("artifact_id and version_id are lifecycle-managed")

        history = self._versions.get(artifact.artifact_id)
        if history is None:
            raise ValueError(f"unknown artifact: {artifact.artifact_id}")

        latest = history[-1]
        if type(artifact) is not type(latest):
            raise ValueError("artifact type does not match the stored artifact")
        if artifact.version_id != latest.version_id:
            raise ValueError("new versions can only be created from the latest version")
        if artifact != latest:
            raise ValueError("artifact does not match its stored immutable snapshot")

        version_number = len(history) + 1
        version_data = latest.model_dump(mode="python")
        version_data.update(changes)
        version_data.update(
            version_id=self._version_id(artifact.artifact_id, version_number),
            created_at=self._timestamp(created_at),
        )

        model_type = type(latest)
        new_version = model_type.model_validate(version_data)
        history.append(new_version.model_copy(deep=True))
        return cast(ArtifactT, new_version.model_copy(deep=True))

    def get_versions(self, artifact_id: str) -> tuple[Artifact, ...]:
        """Return detached snapshots of every stored version of an artifact."""

        history = self._versions.get(artifact_id)
        if history is None:
            raise ValueError(f"unknown artifact: {artifact_id}")
        return tuple(version.model_copy(deep=True) for version in history)

    def _create(
        self,
        artifact_type: type[ArtifactT],
        *,
        created_at: datetime | None,
        **fields: Any,
    ) -> ArtifactT:
        sequence = self._counters[artifact_type] + 1
        artifact_id = self._artifact_id(
            artifact_type,
            sequence,
        )
        artifact = artifact_type(
            artifact_id=artifact_id,
            version_id=self._version_id(artifact_id, 1),
            created_at=self._timestamp(created_at),
            **fields,
        )
        self._counters[artifact_type] = sequence
        self._versions[artifact_id] = [artifact.model_copy(deep=True)]
        return artifact.model_copy(deep=True)

    @classmethod
    def _artifact_id(cls, artifact_type: ArtifactType, sequence: int) -> str:
        return f"{cls._PREFIXES[artifact_type]}_{sequence:06d}"

    @staticmethod
    def _version_id(artifact_id: str, version_number: int) -> str:
        return f"{artifact_id}:v{version_number}"

    @staticmethod
    def _timestamp(created_at: datetime | None) -> datetime:
        return created_at if created_at is not None else datetime.now(timezone.utc)
