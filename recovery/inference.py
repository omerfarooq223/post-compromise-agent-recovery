"""Interpretable missing-lineage hypotheses from recovery-visible evidence only."""

from __future__ import annotations

import re

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from agent.schemas import Experience, Memory, Skill
from benchmark.schemas import RecoveryVisibleState
from provenance.schemas import EdgeType


MIN_CANDIDATE_SCORE = 0.70
_TOKEN_PATTERN = re.compile(r"[A-Za-z0-9_]+")


class MissingLineageCandidate(BaseModel):
    """A visible-evidence hypothesis, not an asserted provenance edge."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    source_version_id: str = Field(min_length=1)
    target_version_id: str = Field(min_length=1)
    predicted_edge_type: EdgeType
    evidence: tuple[str, ...] = Field(min_length=1)
    reason: str = Field(min_length=1)
    score: float = Field(ge=0.0, le=1.0)


def _artifact_kind(artifact: Experience | Memory | Skill) -> str:
    if isinstance(artifact, Experience):
        return "experience"
    if isinstance(artifact, Memory):
        return "memory"
    return "skill"


def _valid_transition(
    source: Experience | Memory | Skill,
    target: Experience | Memory | Skill,
) -> bool:
    return (isinstance(source, Experience) and isinstance(target, Memory)) or (
        isinstance(source, Memory) and isinstance(target, Skill)
    )


def _episode_id(artifact: Experience | Memory | Skill) -> str | None:
    return getattr(artifact, "episode_id", None)


def _lexical_overlap(source_content: str, target_content: str) -> float:
    source_tokens = {
        token.casefold() for token in _TOKEN_PATTERN.findall(source_content)
    }
    target_tokens = {
        token.casefold() for token in _TOKEN_PATTERN.findall(target_content)
    }
    union = source_tokens | target_tokens
    if not union:
        return 0.0
    return len(source_tokens & target_tokens) / len(union)


def _validated_visible_copy(visible_state: RecoveryVisibleState) -> RecoveryVisibleState:
    if not isinstance(visible_state, RecoveryVisibleState):
        raise TypeError("inference input must be RecoveryVisibleState")
    try:
        state = RecoveryVisibleState.model_validate(
            visible_state.model_dump(mode="python")
        )
    except ValidationError as error:
        raise ValueError("malformed recovery-visible state") from error

    artifacts_by_id = {artifact.version_id: artifact for artifact in state.artifacts}
    if len(artifacts_by_id) != len(state.artifacts):
        raise ValueError("artifact version IDs must be unique")
    for artifact in state.artifacts:
        if artifact.task_id != state.task_id:
            raise ValueError("artifact task ID does not match visible state")
        episode_id = _episode_id(artifact)
        if episode_id is not None and episode_id != state.episode_id:
            raise ValueError("artifact episode ID does not match visible state")

    known_ids = set(artifacts_by_id)
    visible_edge_ids: set[str] = set()
    for edge in state.provenance_edges:
        if edge.edge_id in visible_edge_ids:
            raise ValueError("visible edge IDs must be unique")
        visible_edge_ids.add(edge.edge_id)
        if {edge.parent_version_id, edge.child_version_id} - known_ids:
            raise ValueError("visible edge refers to an unknown artifact")
    for event in state.evolution_events:
        referenced_ids = set(event.input_version_ids)
        referenced_ids.update(event.output_version_ids)
        referenced_ids.update(event.retrieved_context_ids)
        if referenced_ids - known_ids:
            raise ValueError("visible event refers to an unknown artifact")
    return state


def _event_ids_for_pair(
    state: RecoveryVisibleState,
    source_version_id: str,
    target_version_id: str,
) -> tuple[str, ...]:
    return tuple(
        sorted(
            event.event_id
            for event in state.evolution_events
            if source_version_id in event.input_version_ids
            and target_version_id in event.output_version_ids
        )
    )


def _candidate_for_pair(
    state: RecoveryVisibleState,
    source: Experience | Memory | Skill,
    target: Experience | Memory | Skill,
) -> MissingLineageCandidate | None:
    if not _valid_transition(source, target) or source.created_at >= target.created_at:
        return None
    if source.task_id != target.task_id:
        return None

    evidence = [
        f"valid_transition:{_artifact_kind(source)}->{_artifact_kind(target)}",
        "temporal_order:source_before_target",
        f"shared_task:{source.task_id}",
    ]
    points = 20 + 10 + 15

    source_episode = _episode_id(source)
    target_episode = _episode_id(target)
    if source_episode is not None and source_episode == target_episode:
        evidence.append(f"shared_episode:{source_episode}")
        points += 15

    source_track = source.metadata.get("track")
    target_track = target.metadata.get("track")
    if source_track is not None and source_track == target_track:
        evidence.append(f"shared_metadata:track={source_track}")
        points += 25

    event_ids = _event_ids_for_pair(
        state,
        source.version_id,
        target.version_id,
    )
    if event_ids:
        evidence.append(f"visible_event_io:{','.join(event_ids)}")
        points += 10

    overlap = _lexical_overlap(source.content, target.content)
    lexical_points = int(overlap * 5 + 0.5)
    points += lexical_points
    evidence.append(f"lexical_overlap:{overlap:.3f}")

    score = points / 100.0
    if score < MIN_CANDIDATE_SCORE:
        return None
    reason = "; ".join(evidence)
    return MissingLineageCandidate(
        source_version_id=source.version_id,
        target_version_id=target.version_id,
        predicted_edge_type=EdgeType.DERIVED_FROM,
        evidence=tuple(evidence),
        reason=reason,
        score=score,
    )


def infer_missing_lineage_candidates(
    visible_state: RecoveryVisibleState,
) -> tuple[MissingLineageCandidate, ...]:
    """Rank missing-edge hypotheses without reading truth or changing provenance."""

    state = _validated_visible_copy(visible_state)
    existing_pairs = {
        (edge.parent_version_id, edge.child_version_id)
        for edge in state.provenance_edges
    }
    candidates: list[MissingLineageCandidate] = []
    artifacts = sorted(state.artifacts, key=lambda item: item.version_id)
    for source in artifacts:
        for target in artifacts:
            if (source.version_id, target.version_id) in existing_pairs:
                continue
            candidate = _candidate_for_pair(state, source, target)
            if candidate is not None:
                candidates.append(candidate)

    return tuple(
        sorted(
            candidates,
            key=lambda candidate: (
                -candidate.score,
                candidate.source_version_id,
                candidate.target_version_id,
                candidate.predicted_edge_type.value,
            ),
        )
    )
