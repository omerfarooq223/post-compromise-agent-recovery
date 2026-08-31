"""Contract tests for Week-4 missing-lineage candidate records."""

from __future__ import annotations

import math

import pytest
from pydantic import ValidationError

from recovery.schemas import CandidateEdgeRecord, INFERENCE_CONTRACT_VERSION


def _candidate_data() -> dict[str, object]:
    return {
        "candidate_edge_id": "candidate-visible-001",
        "parent_version_id": "exp_000001:v1",
        "child_version_id": "mem_000001:v1",
        "semantic_score": 0.75,
        "temporal_score": 0.9,
        "retrieval_evidence_score": 1.0,
        "shared_context_score": 1.0,
        "evidence_explanation": (
            "semantic: deterministic visible-content similarity",
            "temporal: parent timestamp precedes child timestamp",
            "retrieval: qualifying visible event lists parent as context",
            "shared_context: visible episode matches",
        ),
        "combined_score": None,
        "rank": None,
    }


def test_valid_candidate_record_preserves_uncombined_features() -> None:
    candidate = CandidateEdgeRecord.model_validate(_candidate_data())

    assert candidate.contract_version == INFERENCE_CONTRACT_VERSION
    assert candidate.parent_version_id == "exp_000001:v1"
    assert candidate.child_version_id == "mem_000001:v1"
    assert candidate.combined_score is None
    assert candidate.rank is None


@pytest.mark.parametrize(
    ("field_name", "invalid_value"),
    (
        ("semantic_score", -0.01),
        ("temporal_score", 1.01),
        ("retrieval_evidence_score", math.inf),
        ("shared_context_score", math.nan),
    ),
)
def test_feature_scores_must_be_finite_and_normalized(
    field_name: str,
    invalid_value: float,
) -> None:
    data = _candidate_data()
    data[field_name] = invalid_value

    with pytest.raises(ValidationError):
        CandidateEdgeRecord.model_validate(data)


def test_self_edges_are_rejected() -> None:
    data = _candidate_data()
    data["child_version_id"] = data["parent_version_id"]

    with pytest.raises(ValidationError, match="different versions"):
        CandidateEdgeRecord.model_validate(data)


def test_directionality_is_preserved() -> None:
    forward = CandidateEdgeRecord.model_validate(_candidate_data())
    reverse_data = _candidate_data()
    reverse_data.update(
        candidate_edge_id="candidate-visible-002",
        parent_version_id=forward.child_version_id,
        child_version_id=forward.parent_version_id,
    )
    reverse = CandidateEdgeRecord.model_validate(reverse_data)

    assert forward != reverse
    assert (forward.parent_version_id, forward.child_version_id) == (
        reverse.child_version_id,
        reverse.parent_version_id,
    )


@pytest.mark.parametrize(
    "hidden_field",
    ("ground_truth_label", "hidden_edge_ids", "true_lineage_edges"),
)
def test_hidden_truth_fields_cannot_enter_candidate_records(
    hidden_field: str,
) -> None:
    data = _candidate_data()
    data[hidden_field] = "benchmark-only"

    with pytest.raises(ValidationError, match="Extra inputs are not permitted"):
        CandidateEdgeRecord.model_validate(data)


def test_scoring_and_ranking_must_be_populated_together() -> None:
    data = _candidate_data()
    data["combined_score"] = 0.8

    with pytest.raises(ValidationError, match="populated together"):
        CandidateEdgeRecord.model_validate(data)

    data["rank"] = 1
    ranked = CandidateEdgeRecord.model_validate(data)
    assert ranked.combined_score == 0.8
    assert ranked.rank == 1


def test_serialization_round_trip() -> None:
    candidate = CandidateEdgeRecord.model_validate(_candidate_data())

    restored = CandidateEdgeRecord.model_validate_json(candidate.model_dump_json())

    assert restored == candidate
