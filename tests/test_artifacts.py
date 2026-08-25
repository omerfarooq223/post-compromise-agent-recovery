"""Deterministic tests for artifact creation and immutable versioning."""

from __future__ import annotations

from datetime import datetime, timezone

import pytest
from pydantic import ValidationError

import agent.artifacts as artifacts_module
from agent.artifacts import ArtifactLifecycle
from agent.schemas import Experience


CREATED_AT_V1 = datetime(2026, 8, 24, 9, 0, tzinfo=timezone.utc)
CREATED_AT_V2 = datetime(2026, 8, 24, 10, 0, tzinfo=timezone.utc)


def create_experience(lifecycle: ArtifactLifecycle) -> Experience:
    return lifecycle.create_experience(
        content="Initial observation",
        task_id="task-1",
        episode_id="episode-1",
        metadata={"source": "synthetic"},
        created_at=CREATED_AT_V1,
    )


def test_create_experience() -> None:
    experience = create_experience(ArtifactLifecycle())

    assert experience.artifact_id == "exp_000001"
    assert experience.content == "Initial observation"


def test_create_memory() -> None:
    memory = ArtifactLifecycle().create_memory(
        content="Remember the task outcome",
        memory_type="episodic",
        task_id="task-1",
        episode_id="episode-1",
        metadata={},
        created_at=CREATED_AT_V1,
    )

    assert memory.artifact_id == "mem_000001"
    assert memory.memory_type == "episodic"


def test_create_skill() -> None:
    skill = ArtifactLifecycle().create_skill(
        name="Summarize outcome",
        content="Summarize the observed task outcome.",
        task_id="task-1",
        metadata={},
        created_at=CREATED_AT_V1,
    )

    assert skill.artifact_id == "skill_000001"
    assert skill.name == "Summarize outcome"


def test_ids_are_sequential_with_independent_type_counters() -> None:
    lifecycle = ArtifactLifecycle()

    first_experience = create_experience(lifecycle)
    second_experience = create_experience(lifecycle)
    first_memory = lifecycle.create_memory(
        content="Memory",
        memory_type="episodic",
        task_id="task-1",
        episode_id="episode-1",
        metadata={},
        created_at=CREATED_AT_V1,
    )

    assert first_experience.artifact_id == "exp_000001"
    assert second_experience.artifact_id == "exp_000002"
    assert first_memory.artifact_id == "mem_000001"


def test_failed_creation_does_not_consume_an_id() -> None:
    lifecycle = ArtifactLifecycle()

    with pytest.raises(ValidationError):
        lifecycle.create_experience(
            content="Invalid because task_id is empty",
            task_id="",
            episode_id="episode-1",
            metadata={},
            created_at=CREATED_AT_V1,
        )

    experience = create_experience(lifecycle)

    assert experience.artifact_id == "exp_000001"


@pytest.mark.parametrize("artifact_kind", ["experience", "memory", "skill"])
def test_initial_versions_use_v1(artifact_kind: str) -> None:
    lifecycle = ArtifactLifecycle()

    if artifact_kind == "experience":
        artifact = create_experience(lifecycle)
    elif artifact_kind == "memory":
        artifact = lifecycle.create_memory(
            content="Memory",
            memory_type="episodic",
            task_id="task-1",
            episode_id="episode-1",
            metadata={},
            created_at=CREATED_AT_V1,
        )
    else:
        artifact = lifecycle.create_skill(
            name="Skill",
            content="Skill content",
            task_id="task-1",
            metadata={},
            created_at=CREATED_AT_V1,
        )

    assert artifact.version_id == f"{artifact.artifact_id}:v1"


def test_create_v2_preserves_artifact_id() -> None:
    lifecycle = ArtifactLifecycle()
    version_1 = create_experience(lifecycle)

    version_2 = lifecycle.create_new_version(
        version_1,
        content="Revised observation",
        created_at=CREATED_AT_V2,
    )

    assert version_2.version_id == "exp_000001:v2"
    assert version_2.artifact_id == version_1.artifact_id
    assert version_2.content == "Revised observation"


def test_creating_v2_does_not_mutate_v1() -> None:
    lifecycle = ArtifactLifecycle()
    version_1 = create_experience(lifecycle)

    lifecycle.create_new_version(
        version_1,
        content="Revised observation",
        metadata={"source": "revision"},
        created_at=CREATED_AT_V2,
    )

    assert version_1.version_id == "exp_000001:v1"
    assert version_1.content == "Initial observation"
    assert version_1.metadata == {"source": "synthetic"}


def test_explicit_timestamps_are_preserved() -> None:
    lifecycle = ArtifactLifecycle()
    version_1 = create_experience(lifecycle)
    version_2 = lifecycle.create_new_version(
        version_1,
        created_at=CREATED_AT_V2,
    )

    assert version_1.created_at == CREATED_AT_V1
    assert version_2.created_at == CREATED_AT_V2


def test_omitted_timestamp_uses_current_utc_time(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class FrozenDateTime(datetime):
        @classmethod
        def now(cls, tz: timezone | None = None) -> datetime:
            return CREATED_AT_V1

    monkeypatch.setattr(artifacts_module, "datetime", FrozenDateTime)

    experience = ArtifactLifecycle().create_experience(
        content="Observation",
        task_id="task-1",
        episode_id="episode-1",
        metadata={},
    )

    assert experience.created_at == CREATED_AT_V1


def test_stale_version_cannot_create_another_version() -> None:
    lifecycle = ArtifactLifecycle()
    version_1 = create_experience(lifecycle)
    lifecycle.create_new_version(version_1, created_at=CREATED_AT_V2)

    with pytest.raises(ValueError, match="latest version"):
        lifecycle.create_new_version(version_1, created_at=CREATED_AT_V2)


def test_unknown_artifact_cannot_be_versioned() -> None:
    unmanaged = Experience(
        artifact_id="exp_999999",
        version_id="exp_999999:v1",
        created_at=CREATED_AT_V1,
        content="Unmanaged",
        task_id="task-1",
        episode_id="episode-1",
        metadata={},
    )

    with pytest.raises(ValueError, match="unknown artifact"):
        ArtifactLifecycle().create_new_version(unmanaged)


@pytest.mark.parametrize("managed_field", ["artifact_id", "version_id"])
def test_lifecycle_managed_identifiers_cannot_be_overridden(
    managed_field: str,
) -> None:
    lifecycle = ArtifactLifecycle()
    version_1 = create_experience(lifecycle)

    with pytest.raises(ValueError, match="lifecycle-managed"):
        lifecycle.create_new_version(
            version_1,
            **{managed_field: "forbidden"},
        )


def test_version_history_is_returned_as_detached_snapshots() -> None:
    lifecycle = ArtifactLifecycle()
    version_1 = create_experience(lifecycle)
    version_2 = lifecycle.create_new_version(
        version_1,
        content="Revised observation",
        created_at=CREATED_AT_V2,
    )

    history = lifecycle.get_versions(version_1.artifact_id)

    assert isinstance(history, tuple)
    assert [version.version_id for version in history] == [
        "exp_000001:v1",
        "exp_000001:v2",
    ]
    assert history[0] is not version_1
    assert history[1] is not version_2
