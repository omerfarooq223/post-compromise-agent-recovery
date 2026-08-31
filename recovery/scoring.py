"""Interpretable scoring and ranking for visible-evidence candidates."""

from __future__ import annotations

import math
from collections.abc import Sequence
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from recovery.schemas import CandidateEdgeRecord


SCORING_VERSION = "week4-step3-linear-scoring-v1"
DEFAULT_CANDIDATE_THRESHOLD = 0.55
WEIGHT_SUM_TOLERANCE = 1e-9


class _ScoringModel(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, allow_inf_nan=False)


class CandidateScoreWeights(_ScoringModel):
    """Non-negative normalized weights for the four visible features."""

    semantic: float = Field(default=0.25, strict=True, ge=0.0)
    temporal: float = Field(default=0.25, strict=True, ge=0.0)
    retrieval: float = Field(default=0.25, strict=True, ge=0.0)
    shared_context: float = Field(default=0.25, strict=True, ge=0.0)

    @model_validator(mode="after")
    def sum_to_one(self) -> CandidateScoreWeights:
        total = math.fsum(
            (self.semantic, self.temporal, self.retrieval, self.shared_context)
        )
        if not math.isclose(
            total,
            1.0,
            rel_tol=0.0,
            abs_tol=WEIGHT_SUM_TOLERANCE,
        ):
            raise ValueError("candidate score weights must sum to 1.0")
        return self


class CandidateScoringConfig(_ScoringModel):
    """Versioned weights and an explicitly provisional prediction threshold."""

    scoring_version: Literal["week4-step3-linear-scoring-v1"] = SCORING_VERSION
    weights: CandidateScoreWeights = Field(default_factory=CandidateScoreWeights)
    candidate_threshold: float = Field(
        default=DEFAULT_CANDIDATE_THRESHOLD,
        strict=True,
        ge=0.0,
        le=1.0,
    )
    threshold_policy: Literal[
        "development-calibrated-v1",
        "development-sweep",
        "explicit-override",
    ] = "development-calibrated-v1"

    @model_validator(mode="after")
    def calibrated_policy_matches_threshold(self) -> CandidateScoringConfig:
        if (
            self.threshold_policy == "development-calibrated-v1"
            and self.candidate_threshold != DEFAULT_CANDIDATE_THRESHOLD
        ):
            raise ValueError(
                "development-calibrated policy requires the calibrated threshold"
            )
        return self


class CandidateScoringResult(_ScoringModel):
    """Complete deterministic ranking with its reproducible configuration."""

    config: CandidateScoringConfig
    ranked_candidates: tuple[CandidateEdgeRecord, ...]

    @model_validator(mode="after")
    def validate_complete_ranking(self) -> CandidateScoringResult:
        candidates = self.ranked_candidates
        candidate_ids = [candidate.candidate_edge_id for candidate in candidates]
        pairs = [
            (candidate.parent_version_id, candidate.child_version_id)
            for candidate in candidates
        ]
        if len(candidate_ids) != len(set(candidate_ids)):
            raise ValueError("ranked candidate IDs must be unique")
        if len(pairs) != len(set(pairs)):
            raise ValueError("ranked directional candidate pairs must be unique")
        if any(
            candidate.combined_score is None or candidate.rank is None
            for candidate in candidates
        ):
            raise ValueError("every ranked candidate must have a score and rank")
        if tuple(candidate.rank for candidate in candidates) != tuple(
            range(1, len(candidates) + 1)
        ):
            raise ValueError("candidate ranks must be consecutive from 1")
        expected_order = tuple(
            sorted(
                candidates,
                key=lambda candidate: (
                    -float(candidate.combined_score),
                    candidate.candidate_edge_id,
                ),
            )
        )
        if candidates != expected_order:
            raise ValueError("candidates must use score-descending ID tie-breaking")
        return self


DEFAULT_SCORING_CONFIG = CandidateScoringConfig()


def _validated_unscored_candidates(
    candidates: Sequence[CandidateEdgeRecord],
) -> tuple[CandidateEdgeRecord, ...]:
    if not isinstance(candidates, Sequence) or isinstance(candidates, (str, bytes)):
        raise TypeError("candidates must be a sequence of CandidateEdgeRecord")
    validated: list[CandidateEdgeRecord] = []
    for candidate in candidates:
        if not isinstance(candidate, CandidateEdgeRecord):
            raise TypeError("candidates must contain only CandidateEdgeRecord")
        copied = CandidateEdgeRecord.model_validate(
            candidate.model_dump(mode="python")
        )
        if copied.combined_score is not None or copied.rank is not None:
            raise ValueError("scoring requires unscored candidate records")
        validated.append(copied)

    candidate_ids = [candidate.candidate_edge_id for candidate in validated]
    pairs = [
        (candidate.parent_version_id, candidate.child_version_id)
        for candidate in validated
    ]
    if len(candidate_ids) != len(set(candidate_ids)):
        raise ValueError("candidate IDs must be unique")
    if len(pairs) != len(set(pairs)):
        raise ValueError("directional candidate pairs must be unique")
    return tuple(validated)


def _combined_score(
    candidate: CandidateEdgeRecord,
    weights: CandidateScoreWeights,
) -> float:
    score = math.fsum(
        (
            weights.semantic * candidate.semantic_score,
            weights.temporal * candidate.temporal_score,
            weights.retrieval * candidate.retrieval_evidence_score,
            weights.shared_context * candidate.shared_context_score,
        )
    )
    return min(1.0, max(0.0, score))


def score_and_rank_candidates(
    candidates: Sequence[CandidateEdgeRecord],
    *,
    config: CandidateScoringConfig = DEFAULT_SCORING_CONFIG,
) -> CandidateScoringResult:
    """Score and rank visible-evidence candidates without hidden truth access."""

    if not isinstance(config, CandidateScoringConfig):
        raise TypeError("config must be a CandidateScoringConfig")
    unscored = _validated_unscored_candidates(candidates)
    scored = [
        (
            _combined_score(candidate, config.weights),
            candidate,
        )
        for candidate in unscored
    ]
    scored.sort(key=lambda item: (-item[0], item[1].candidate_edge_id))

    ranked = tuple(
        CandidateEdgeRecord.model_validate(
            {
                **candidate.model_dump(mode="python"),
                "combined_score": score,
                "rank": rank,
            }
        )
        for rank, (score, candidate) in enumerate(scored, start=1)
    )
    return CandidateScoringResult(config=config, ranked_candidates=ranked)


def plausible_missing_edges(
    scoring_result: CandidateScoringResult,
) -> tuple[CandidateEdgeRecord, ...]:
    """Return thresholded predictions without changing the complete ranking."""

    if not isinstance(scoring_result, CandidateScoringResult):
        raise TypeError("scoring_result must be a CandidateScoringResult")
    threshold = scoring_result.config.candidate_threshold
    return tuple(
        candidate
        for candidate in scoring_result.ranked_candidates
        if candidate.combined_score is not None
        and candidate.combined_score >= threshold
    )
