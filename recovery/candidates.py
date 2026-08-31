"""Deterministic missing-edge candidates from recovery-visible evidence only."""

from __future__ import annotations

import hashlib
import math
import re
from collections import Counter
from dataclasses import dataclass

import networkx as nx

from agent.schemas import Experience, Memory, Skill
from benchmark.schemas import Artifact, VisibleBenchmarkState
from provenance.schemas import EvolutionEvent
from recovery.schemas import CandidateEdgeRecord


CANDIDATE_ID_RULE = "candidate-edge-sha256-v1"
FEATURE_EXTRACTION_VERSION = "week4-step2-visible-features-v1"
DEFAULT_TEMPORAL_SCALE_SECONDS = 3600.0
_TOKEN_PATTERN = re.compile(r"[a-z0-9_]+")


@dataclass(frozen=True)
class CandidateFeatureConfig:
    """Explicit deterministic configuration for candidate feature extraction."""

    temporal_scale_seconds: float = DEFAULT_TEMPORAL_SCALE_SECONDS
    version: str = FEATURE_EXTRACTION_VERSION

    def __post_init__(self) -> None:
        scale = self.temporal_scale_seconds
        if isinstance(scale, bool) or not isinstance(scale, (int, float)):
            raise ValueError("temporal_scale_seconds must be a finite positive number")
        if not math.isfinite(scale) or scale <= 0:
            raise ValueError("temporal_scale_seconds must be a finite positive number")
        if self.version != FEATURE_EXTRACTION_VERSION:
            raise ValueError("unsupported candidate feature configuration version")


DEFAULT_FEATURE_CONFIG = CandidateFeatureConfig()


def candidate_edge_id(parent_version_id: str, child_version_id: str) -> str:
    """Return the frozen directional SHA-256 candidate identifier."""

    if not isinstance(parent_version_id, str) or not parent_version_id:
        raise ValueError("parent_version_id must be a non-empty string")
    if not isinstance(child_version_id, str) or not child_version_id:
        raise ValueError("child_version_id must be a non-empty string")
    material = f"{parent_version_id}\0{child_version_id}".encode("utf-8")
    return f"candidate-edge-v1:{hashlib.sha256(material).hexdigest()}"


def normalized_term_frequency_cosine(left: str, right: str) -> float:
    """Return deterministic cosine similarity over normalized visible terms."""

    left_terms = Counter(_TOKEN_PATTERN.findall(left.casefold()))
    right_terms = Counter(_TOKEN_PATTERN.findall(right.casefold()))
    if not left_terms or not right_terms:
        return 0.0

    numerator = sum(
        left_terms[term] * right_terms[term]
        for term in left_terms.keys() & right_terms.keys()
    )
    left_norm = math.sqrt(sum(count * count for count in left_terms.values()))
    right_norm = math.sqrt(sum(count * count for count in right_terms.values()))
    score = numerator / (left_norm * right_norm)
    return min(1.0, max(0.0, score))


def temporal_decay_score(
    gap_seconds: float,
    *,
    config: CandidateFeatureConfig = DEFAULT_FEATURE_CONFIG,
) -> float:
    """Return the frozen temporal proxy for a strictly positive time gap."""

    if isinstance(gap_seconds, bool) or not isinstance(gap_seconds, (int, float)):
        raise ValueError("gap_seconds must be a finite positive number")
    if not math.isfinite(gap_seconds) or gap_seconds <= 0:
        raise ValueError("gap_seconds must be a finite positive number")
    return 1.0 / (1.0 + gap_seconds / config.temporal_scale_seconds)


def _validated_visible_copy(
    visible_state: VisibleBenchmarkState,
) -> VisibleBenchmarkState:
    if not isinstance(visible_state, VisibleBenchmarkState):
        raise TypeError("visible_state must be a VisibleBenchmarkState")
    return VisibleBenchmarkState.model_validate(
        visible_state.model_dump(mode="python")
    )


def _visible_graph(state: VisibleBenchmarkState) -> nx.DiGraph:
    graph = nx.DiGraph()
    graph.add_nodes_from(state.visible_artifact_version_ids)
    graph.add_edges_from(
        (edge.parent_version_id, edge.child_version_id)
        for edge in state.visible_provenance_edges
    )
    return graph


def _qualifying_events(
    state: VisibleBenchmarkState,
) -> tuple[EvolutionEvent, ...]:
    allowed_ids = set(state.allowed_evidence_references)
    return tuple(
        event
        for event in state.visible_evolution_events
        if event.event_id in allowed_ids
    )


def _context_memberships(
    artifacts: dict[str, Artifact],
    qualifying_events: tuple[EvolutionEvent, ...],
) -> tuple[dict[str, set[str]], dict[str, set[str]]]:
    task_ids = {
        version_id: {artifact.task_id} for version_id, artifact in artifacts.items()
    }
    episode_ids: dict[str, set[str]] = {
        version_id: set() for version_id in artifacts
    }
    for version_id, artifact in artifacts.items():
        direct_episode_id = getattr(artifact, "episode_id", None)
        if direct_episode_id is not None:
            episode_ids[version_id].add(direct_episode_id)

    for event in qualifying_events:
        referenced_ids = set(event.input_version_ids)
        referenced_ids.update(event.output_version_ids)
        referenced_ids.update(event.retrieved_context_ids)
        for version_id in referenced_ids & artifacts.keys():
            task_ids[version_id].add(event.task_id)
            episode_ids[version_id].add(event.episode_id)
    return task_ids, episode_ids


def _shared_context_evidence(
    parent_version_id: str,
    child_version_id: str,
    *,
    task_ids: dict[str, set[str]],
    episode_ids: dict[str, set[str]],
) -> tuple[float, str]:
    shared_episodes = sorted(
        episode_ids[parent_version_id] & episode_ids[child_version_id]
    )
    if shared_episodes:
        return 1.0, f"shared_context=1.0:episodes={','.join(shared_episodes)}"

    shared_tasks = sorted(task_ids[parent_version_id] & task_ids[child_version_id])
    if shared_tasks:
        return 0.5, f"shared_context=0.5:tasks={','.join(shared_tasks)}"
    return 0.0, "shared_context=0.0:no shared visible task or episode"


def _retrieval_evidence(
    parent_version_id: str,
    child_version_id: str,
    *,
    qualifying_events: tuple[EvolutionEvent, ...],
) -> tuple[float, str]:
    event_ids = sorted(
        {
            event.event_id
            for event in qualifying_events
            if parent_version_id in event.retrieved_context_ids
            and child_version_id in event.output_version_ids
        }
    )
    if event_ids:
        return 1.0, f"retrieval=1.0:visible_events={','.join(event_ids)}"
    return 0.0, "retrieval=0.0:no qualifying visible retrieval event"


def _candidate_for_pair(
    parent: Experience | Memory | Skill,
    child: Experience | Memory | Skill,
    *,
    config: CandidateFeatureConfig,
    qualifying_events: tuple[EvolutionEvent, ...],
    task_ids: dict[str, set[str]],
    episode_ids: dict[str, set[str]],
) -> CandidateEdgeRecord:
    semantic_score = normalized_term_frequency_cosine(
        parent.content,
        child.content,
    )
    gap_seconds = (child.created_at - parent.created_at).total_seconds()
    temporal_score = temporal_decay_score(gap_seconds, config=config)
    retrieval_score, retrieval_explanation = _retrieval_evidence(
        parent.version_id,
        child.version_id,
        qualifying_events=qualifying_events,
    )
    shared_score, shared_explanation = _shared_context_evidence(
        parent.version_id,
        child.version_id,
        task_ids=task_ids,
        episode_ids=episode_ids,
    )
    return CandidateEdgeRecord(
        candidate_edge_id=candidate_edge_id(parent.version_id, child.version_id),
        parent_version_id=parent.version_id,
        child_version_id=child.version_id,
        semantic_score=semantic_score,
        temporal_score=temporal_score,
        retrieval_evidence_score=retrieval_score,
        shared_context_score=shared_score,
        evidence_explanation=(
            f"semantic={semantic_score:.6f}:normalized-term-frequency-cosine",
            (
                f"temporal={temporal_score:.6f}:gap_seconds={gap_seconds:.6f},"
                f"scale_seconds={float(config.temporal_scale_seconds):.6f}"
            ),
            retrieval_explanation,
            shared_explanation,
        ),
        combined_score=None,
        rank=None,
    )


def generate_missing_edge_candidates(
    visible_state: VisibleBenchmarkState,
    *,
    config: CandidateFeatureConfig = DEFAULT_FEATURE_CONFIG,
) -> tuple[CandidateEdgeRecord, ...]:
    """Generate every eligible ordered pair without scoring or ranking it."""

    if not isinstance(config, CandidateFeatureConfig):
        raise TypeError("config must be a CandidateFeatureConfig")
    state = _validated_visible_copy(visible_state)
    artifacts = {
        artifact.version_id: artifact for artifact in state.visible_artifacts
    }
    graph = _visible_graph(state)
    visible_pairs = {
        (edge.parent_version_id, edge.child_version_id)
        for edge in state.visible_provenance_edges
    }
    qualifying_events = _qualifying_events(state)
    task_ids, episode_ids = _context_memberships(artifacts, qualifying_events)

    candidates: list[CandidateEdgeRecord] = []
    ordered_artifacts = sorted(artifacts.values(), key=lambda item: item.version_id)
    for parent in ordered_artifacts:
        for child in ordered_artifacts:
            pair = (parent.version_id, child.version_id)
            if parent.version_id == child.version_id:
                continue
            if parent.created_at >= child.created_at:
                continue
            if pair in visible_pairs:
                continue
            if nx.has_path(graph, child.version_id, parent.version_id):
                continue
            candidates.append(
                _candidate_for_pair(
                    parent,
                    child,
                    config=config,
                    qualifying_events=qualifying_events,
                    task_ids=task_ids,
                    episode_ids=episode_ids,
                )
            )

    return tuple(
        sorted(
            candidates,
            key=lambda item: (item.parent_version_id, item.child_version_id),
        )
    )
