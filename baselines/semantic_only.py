"""Deterministic content-only semantic tracing baseline.

This deliberately simple comparison baseline uses normalized term-frequency
cosine similarity. Its fixed default threshold is an inspectable engineering
choice, not a tuned component of the proposed recovery method.
"""

from __future__ import annotations

import math
import re
from collections import Counter
from time import perf_counter

from benchmark.schemas import VisibleBenchmarkState

from baselines.base import Baseline, Clock
from baselines.schemas import ArtifactDecision, BaselineResult, RepairAction


SEMANTIC_ONLY_METHOD_NAME = "semantic_only_tracing"
SEMANTIC_SIMILARITY_METHOD = "normalized-term-frequency-cosine-v1"
SEMANTIC_ONLY_DEFAULT_THRESHOLD = 0.20
_TOKEN_PATTERN = re.compile(r"[a-z0-9_]+")


def normalized_term_frequencies(text: str) -> Counter[str]:
    """Return deterministic case-folded term counts for visible content."""

    return Counter(_TOKEN_PATTERN.findall(text.casefold()))


def term_frequency_cosine_similarity(left: str, right: str) -> float:
    """Compute cosine similarity over deterministic term-frequency vectors."""

    left_terms = normalized_term_frequencies(left)
    right_terms = normalized_term_frequencies(right)
    if not left_terms or not right_terms:
        return 0.0

    numerator = sum(
        left_terms[term] * right_terms[term]
        for term in left_terms.keys() & right_terms.keys()
    )
    left_norm = math.sqrt(sum(count * count for count in left_terms.values()))
    right_norm = math.sqrt(sum(count * count for count in right_terms.values()))
    return numerator / (left_norm * right_norm)


class SemanticOnlyTracingBaseline(Baseline):
    """Quarantine candidates selected solely by visible-content similarity."""

    method_name = SEMANTIC_ONLY_METHOD_NAME

    def __init__(self, threshold: float = SEMANTIC_ONLY_DEFAULT_THRESHOLD) -> None:
        if isinstance(threshold, bool) or not isinstance(threshold, (int, float)):
            raise ValueError("threshold must be a number between 0 and 1")
        if not math.isfinite(threshold) or not 0 <= threshold <= 1:
            raise ValueError("threshold must be a number between 0 and 1")
        self.threshold = float(threshold)

    def run(
        self,
        visible_state: VisibleBenchmarkState,
        *,
        clock: Clock = perf_counter,
    ) -> BaselineResult:
        if not isinstance(visible_state, VisibleBenchmarkState):
            raise TypeError("visible_state must be a VisibleBenchmarkState")

        started_at = clock()
        input_ids = tuple(visible_state.visible_artifact_version_ids)
        source_id = visible_state.diagnosed_compromised_source_version_id
        artifacts_by_id = {
            artifact.version_id: artifact
            for artifact in visible_state.visible_artifacts
        }
        source_content = artifacts_by_id[source_id].content
        candidate_scores = {
            version_id: term_frequency_cosine_similarity(
                source_content,
                artifacts_by_id[version_id].content,
            )
            for version_id in input_ids
            if version_id != source_id
        }
        candidate_ranking = tuple(
            sorted(candidate_scores, key=lambda item: (-candidate_scores[item], item))
        )

        quarantined = {
            source_id,
            *(
                version_id
                for version_id, score in candidate_scores.items()
                if score >= self.threshold
            ),
        }
        active_ids = tuple(
            version_id for version_id in input_ids if version_id not in quarantined
        )
        quarantined_ids = tuple(
            version_id for version_id in input_ids if version_id in quarantined
        )
        decisions = tuple(
            ArtifactDecision(
                artifact_version_id=version_id,
                action=(
                    RepairAction.QUARANTINE
                    if version_id in quarantined
                    else RepairAction.PRESERVE
                ),
            )
            for version_id in input_ids
        )

        finished_at = clock()
        runtime_seconds = finished_at - started_at
        if runtime_seconds < 0:
            raise ValueError("clock must be monotonic")

        return BaselineResult(
            method_name=self.method_name,
            scenario_id=visible_state.scenario_id,
            diagnosed_source_version_id=source_id,
            input_visible_artifact_version_ids=input_ids,
            decisions=decisions,
            active_artifact_version_ids=active_ids,
            quarantined_artifact_version_ids=quarantined_ids,
            runtime_seconds=runtime_seconds,
            method_metadata={
                "implementation_version": "v1",
                "similarity_method": SEMANTIC_SIMILARITY_METHOD,
                "threshold": self.threshold,
                "candidate_scores": candidate_scores,
                "candidate_ranking": candidate_ranking,
                "uses_semantic_evidence": True,
                "uses_visible_provenance": False,
                "uses_hidden_lineage": False,
                "uses_counterfactual_validation": False,
                "deployable_recovery_method": True,
                "threshold_policy": "fixed_not_label_tuned",
            },
        )


def run_semantic_only_tracing(
    visible_state: VisibleBenchmarkState,
    *,
    threshold: float = SEMANTIC_ONLY_DEFAULT_THRESHOLD,
    clock: Clock = perf_counter,
) -> BaselineResult:
    """Run deterministic semantic-only tracing on recovery-visible content."""

    return SemanticOnlyTracingBaseline(threshold=threshold).run(
        visible_state,
        clock=clock,
    )
