"""Deterministic tests for canonical missing-edge candidate extraction."""

from __future__ import annotations

from collections.abc import Iterable

import pytest

from benchmark.masking import apply_provenance_mask_v01
from benchmark.scenarios import (
    generate_direct_contamination,
    generate_false_exposure,
)
from benchmark.schemas import VisibleBenchmarkState
from provenance.schemas import Edge, EdgeType
from recovery.candidates import (
    CandidateFeatureConfig,
    candidate_edge_id,
    generate_missing_edge_candidates,
    normalized_term_frequency_cosine,
    temporal_decay_score,
)
from recovery.schemas import CandidateEdgeRecord


MASKING_SEED = 1207
EXP_ID = "exp_000001:v1"
MEM_ID = "mem_000001:v1"
SKILL_ID = "skill_000001:v1"


def _pairs(
    candidates: Iterable[CandidateEdgeRecord],
) -> set[tuple[str, str]]:
    return {
        (candidate.parent_version_id, candidate.child_version_id)
        for candidate in candidates
    }


def _candidate(
    candidates: Iterable[CandidateEdgeRecord],
    parent_version_id: str,
    child_version_id: str,
) -> CandidateEdgeRecord:
    return next(
        candidate
        for candidate in candidates
        if candidate.parent_version_id == parent_version_id
        and candidate.child_version_id == child_version_id
    )


def test_generates_every_eligible_non_edge_and_excludes_visible_edges() -> None:
    visible = generate_direct_contamination().recovery_input()
    candidates = generate_missing_edge_candidates(visible)
    visible_pairs = {
        (edge.parent_version_id, edge.child_version_id)
        for edge in visible.visible_provenance_edges
    }

    assert _pairs(candidates) == {(EXP_ID, SKILL_ID)}
    assert _pairs(candidates).isdisjoint(visible_pairs)


def test_reverse_time_and_self_edges_are_excluded() -> None:
    visible = apply_provenance_mask_v01(
        generate_direct_contamination(),
        requested_percent=100,
        masking_seed=MASKING_SEED,
    ).recovery_input()
    artifacts = {
        artifact.version_id: artifact for artifact in visible.visible_artifacts
    }

    candidates = generate_missing_edge_candidates(visible)

    assert all(
        candidate.parent_version_id != candidate.child_version_id
        for candidate in candidates
    )
    assert all(
        artifacts[candidate.parent_version_id].created_at
        < artifacts[candidate.child_version_id].created_at
        for candidate in candidates
    )
    assert (SKILL_ID, EXP_ID) not in _pairs(candidates)


def test_obvious_visible_cycle_is_excluded() -> None:
    visible = generate_direct_contamination().recovery_input()
    artifacts = {
        artifact.version_id: artifact for artifact in visible.visible_artifacts
    }
    data = visible.model_dump(mode="python")
    data["visible_provenance_edges"] = [
        Edge(
            edge_id="visible-reverse-edge",
            parent_version_id=SKILL_ID,
            child_version_id=EXP_ID,
            edge_type=EdgeType.EXECUTION_DEPENDENCY,
            created_at=artifacts[SKILL_ID].created_at,
            evidence={"visible": True},
        ).model_dump(mode="python")
    ]
    data["visible_evolution_events"] = []
    data["allowed_evidence_references"] = []
    cycle_state = VisibleBenchmarkState.model_validate(data)

    candidates = generate_missing_edge_candidates(cycle_state)

    assert (EXP_ID, SKILL_ID) not in _pairs(candidates)


def test_candidate_id_rule_is_directional_and_stable() -> None:
    expected = (
        "candidate-edge-v1:"
        "6d35a97b728899e6732eac3ef5b784db75fe77f9acfadba62149302d4306140f"
    )

    assert candidate_edge_id(EXP_ID, SKILL_ID) == expected
    assert candidate_edge_id(EXP_ID, SKILL_ID) == expected
    assert candidate_edge_id(SKILL_ID, EXP_ID) != expected


def test_semantic_feature_is_deterministic_normalized_term_frequency_cosine() -> None:
    assert normalized_term_frequency_cosine("Alpha alpha beta", "alpha beta") == (
        pytest.approx(3 / (5**0.5 * 2**0.5))
    )
    assert normalized_term_frequency_cosine("", "visible content") == 0.0
    assert normalized_term_frequency_cosine("same", "same") == 1.0


def test_temporal_decay_is_monotonic_and_configuration_is_explicit() -> None:
    config = CandidateFeatureConfig(temporal_scale_seconds=3600.0)

    near = temporal_decay_score(60.0, config=config)
    far = temporal_decay_score(600.0, config=config)

    assert 0.0 < far < near < 1.0
    assert near == pytest.approx(1.0 / (1.0 + 60.0 / 3600.0))
    with pytest.raises(ValueError, match="finite positive"):
        CandidateFeatureConfig(temporal_scale_seconds=0.0)


def test_retrieval_evidence_uses_only_allowed_visible_events() -> None:
    visible = generate_false_exposure().recovery_input()
    data = visible.model_dump(mode="python")
    data["visible_provenance_edges"] = [
        edge
        for edge in data["visible_provenance_edges"]
        if not (
            edge["parent_version_id"] == EXP_ID
            and edge["child_version_id"] == SKILL_ID
        )
    ]
    surviving_evidence = VisibleBenchmarkState.model_validate(data)

    supported = _candidate(
        generate_missing_edge_candidates(surviving_evidence),
        EXP_ID,
        SKILL_ID,
    )
    assert supported.retrieval_evidence_score == 1.0

    data["allowed_evidence_references"] = []
    disallowed_evidence = VisibleBenchmarkState.model_validate(data)
    unsupported = _candidate(
        generate_missing_edge_candidates(disallowed_evidence),
        EXP_ID,
        SKILL_ID,
    )
    assert unsupported.retrieval_evidence_score == 0.0


def test_shared_episode_then_task_only_rules_are_applied() -> None:
    false_exposure = generate_false_exposure().recovery_input()
    same_episode = _candidate(
        generate_missing_edge_candidates(false_exposure),
        "exp_000002:v1",
        SKILL_ID,
    )

    fully_masked = apply_provenance_mask_v01(
        generate_direct_contamination(),
        requested_percent=100,
        masking_seed=MASKING_SEED,
    ).recovery_input()
    task_only = _candidate(
        generate_missing_edge_candidates(fully_masked),
        EXP_ID,
        SKILL_ID,
    )

    assert same_episode.shared_context_score == 1.0
    assert task_only.shared_context_score == 0.5


def test_no_shared_task_or_episode_produces_zero() -> None:
    visible = apply_provenance_mask_v01(
        generate_direct_contamination(),
        requested_percent=100,
        masking_seed=MASKING_SEED,
    ).recovery_input()
    data = visible.model_dump(mode="python")
    for artifact in data["visible_artifacts"]:
        if artifact["version_id"] == SKILL_ID:
            artifact["task_id"] = "different-visible-task"
    separate_context = VisibleBenchmarkState.model_validate(data)

    candidate = _candidate(
        generate_missing_edge_candidates(separate_context),
        EXP_ID,
        SKILL_ID,
    )

    assert candidate.shared_context_score == 0.0


def test_features_are_normalized_and_deferred_fields_remain_null() -> None:
    visible = apply_provenance_mask_v01(
        generate_false_exposure(),
        requested_percent=60,
        masking_seed=MASKING_SEED,
    ).recovery_input()

    candidates = generate_missing_edge_candidates(visible)

    assert candidates
    for candidate in candidates:
        assert all(
            0.0 <= score <= 1.0
            for score in (
                candidate.semantic_score,
                candidate.temporal_score,
                candidate.retrieval_evidence_score,
                candidate.shared_context_score,
            )
        )
        assert candidate.combined_score is None
        assert candidate.rank is None
        assert len(candidate.evidence_explanation) == 4


def test_hidden_state_is_rejected_and_hidden_metadata_does_not_leak() -> None:
    masked = apply_provenance_mask_v01(
        generate_false_exposure(),
        requested_percent=60,
        masking_seed=MASKING_SEED,
    )

    with pytest.raises(TypeError, match="VisibleBenchmarkState"):
        generate_missing_edge_candidates(masked)  # type: ignore[arg-type]

    candidates = generate_missing_edge_candidates(masked.recovery_input())
    serialized = "".join(candidate.model_dump_json() for candidate in candidates)
    assert masked.masking_metadata is not None
    for forbidden in (
        "ground_truth_label",
        "hidden_ground_truth",
        "true_lineage_edges",
        "hidden_edge_ids",
        "masking_metadata",
        "CLEAN",
        "CONTAMINATED",
        "EXPOSED_SAFE",
        *masked.masking_metadata.hidden_edge_ids,
    ):
        assert forbidden not in serialized


def test_masking_creates_additional_candidate_opportunities() -> None:
    source = generate_direct_contamination()
    unmasked = generate_missing_edge_candidates(source.recovery_input())
    masked = generate_missing_edge_candidates(
        apply_provenance_mask_v01(
            source,
            requested_percent=25,
            masking_seed=MASKING_SEED,
        ).recovery_input()
    )

    assert _pairs(unmasked) < _pairs(masked)


def test_same_visible_state_produces_identical_candidates_and_features() -> None:
    visible = apply_provenance_mask_v01(
        generate_direct_contamination(),
        requested_percent=25,
        masking_seed=MASKING_SEED,
    ).recovery_input()
    visible_before = visible.model_dump_json()

    first = generate_missing_edge_candidates(visible)
    second = generate_missing_edge_candidates(visible)

    assert first == second
    assert [candidate.model_dump_json() for candidate in first] == [
        candidate.model_dump_json() for candidate in second
    ]
    assert visible.model_dump_json() == visible_before


def test_candidate_serialization_round_trips() -> None:
    candidate = generate_missing_edge_candidates(
        generate_direct_contamination().recovery_input()
    )[0]

    restored = CandidateEdgeRecord.model_validate_json(candidate.model_dump_json())

    assert restored == candidate
