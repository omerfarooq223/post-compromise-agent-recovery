"""Focused tests for deterministic semantic-only tracing."""

from __future__ import annotations

from collections.abc import Callable

import pytest

from baselines.base import Baseline
from baselines.schemas import BaselineResult, RepairAction
from baselines.semantic_only import (
    SEMANTIC_ONLY_DEFAULT_THRESHOLD,
    SEMANTIC_ONLY_METHOD_NAME,
    SEMANTIC_SIMILARITY_METHOD,
    SemanticOnlyTracingBaseline,
    run_semantic_only_tracing,
    term_frequency_cosine_similarity,
)
from benchmark.masking import (
    CANONICAL_MASK_PERCENTAGES_V01,
    apply_provenance_mask_v01,
)
from benchmark.scenarios import (
    generate_clean_control,
    generate_delayed_contamination,
    generate_direct_contamination,
    generate_false_exposure,
)
from benchmark.schemas import BenchmarkScenarioV01, GroundTruthLabel, VisibleBenchmarkState


ScenarioGenerator = Callable[[], BenchmarkScenarioV01]
GENERATORS: tuple[ScenarioGenerator, ...] = (
    generate_clean_control,
    generate_direct_contamination,
    generate_delayed_contamination,
    generate_false_exposure,
)
MASKING_SEED = 1105


def _clock(start: float = 50.0, end: float = 50.125):
    values = iter((start, end))
    return lambda: next(values)


def _scores(result: BaselineResult) -> dict[str, float]:
    scores = result.method_metadata["candidate_scores"]
    assert isinstance(scores, dict)
    return scores


@pytest.mark.parametrize("generator", GENERATORS)
def test_source_is_always_quarantined_and_every_candidate_is_scored(
    generator: ScenarioGenerator,
) -> None:
    visible = generator().recovery_input()

    result = run_semantic_only_tracing(visible, clock=_clock())

    source_id = visible.diagnosed_compromised_source_version_id
    assert source_id in result.quarantined_artifact_version_ids
    assert set(_scores(result)) == set(visible.visible_artifact_version_ids) - {
        source_id
    }
    assert all(0 <= score <= 1 for score in _scores(result).values())


def test_similarity_and_ranking_are_deterministic() -> None:
    visible = generate_delayed_contamination().recovery_input()

    first = run_semantic_only_tracing(visible, clock=_clock())
    second = run_semantic_only_tracing(visible, clock=_clock())
    scores = _scores(first)
    expected_ranking = tuple(
        sorted(scores, key=lambda item: (-scores[item], item))
    )

    assert first == second
    assert first.method_metadata["candidate_ranking"] == expected_ranking
    assert first.method_metadata["similarity_method"] == SEMANTIC_SIMILARITY_METHOD


def test_threshold_is_fixed_configurable_and_inclusive() -> None:
    visible = generate_direct_contamination().recovery_input()
    skill_id = "skill_000001:v1"
    source = visible.visible_artifacts[0]
    skill = visible.visible_artifacts[-1]
    exact_score = term_frequency_cosine_similarity(source.content, skill.content)

    inclusive = run_semantic_only_tracing(
        visible, threshold=exact_score, clock=_clock()
    )
    above = run_semantic_only_tracing(
        visible, threshold=exact_score + 1e-6, clock=_clock()
    )

    assert SEMANTIC_ONLY_DEFAULT_THRESHOLD == 0.20
    assert skill_id in inclusive.quarantined_artifact_version_ids
    assert skill_id in above.active_artifact_version_ids
    with pytest.raises(ValueError, match="between 0 and 1"):
        SemanticOnlyTracingBaseline(threshold=1.01)


def test_no_provenance_traversal_occurs() -> None:
    class ProvenanceAccessTrap(list):
        def __iter__(self):
            raise AssertionError("semantic baseline traversed provenance")

    visible = generate_direct_contamination().recovery_input()
    visible.visible_provenance_edges = ProvenanceAccessTrap(
        visible.visible_provenance_edges
    )
    visible.visible_evolution_events = ProvenanceAccessTrap(
        visible.visible_evolution_events
    )

    result = run_semantic_only_tracing(visible, clock=_clock())

    assert result.method_metadata["uses_visible_provenance"] is False
    assert result.method_metadata["uses_semantic_evidence"] is True


def test_interface_rejects_hidden_benchmark_scenario() -> None:
    baseline = SemanticOnlyTracingBaseline()
    scenario = generate_direct_contamination()

    assert isinstance(baseline, Baseline)
    with pytest.raises(TypeError, match="VisibleBenchmarkState"):
        baseline.run(scenario, clock=_clock())  # type: ignore[arg-type]


@pytest.mark.parametrize("generator", GENERATORS)
def test_masking_never_changes_scores_or_decisions(
    generator: ScenarioGenerator,
) -> None:
    source = generator()
    results = [
        run_semantic_only_tracing(
            apply_provenance_mask_v01(
                source,
                requested_percent=percentage,
                masking_seed=MASKING_SEED,
            ).recovery_input(),
            clock=_clock(),
        )
        for percentage in CANONICAL_MASK_PERCENTAGES_V01
    ]

    assert all(result == results[0] for result in results[1:])


def test_direct_contamination_semantically_similar_descendants_are_identified() -> None:
    result = run_semantic_only_tracing(
        generate_direct_contamination().recovery_input(), clock=_clock()
    )

    assert result.quarantined_artifact_version_ids == (
        "exp_000001:v1",
        "mem_000001:v1",
        "skill_000001:v1",
    )
    assert all(
        score >= SEMANTIC_ONLY_DEFAULT_THRESHOLD
        for score in _scores(result).values()
    )


def test_false_exposure_similar_safe_artifacts_are_unnecessarily_quarantined() -> None:
    scenario = generate_false_exposure()
    safe_ids = {
        record.artifact_version_id
        for record in scenario.hidden_ground_truth.artifact_records
        if record.ground_truth_label
        in {GroundTruthLabel.CLEAN, GroundTruthLabel.EXPOSED_SAFE}
    }

    result = run_semantic_only_tracing(scenario.recovery_input(), clock=_clock())

    unnecessarily_quarantined = safe_ids & set(
        result.quarantined_artifact_version_ids
    )
    assert unnecessarily_quarantined == {"exp_000002:v1", "mem_000001:v1"}
    assert "skill_000001:v1" in result.active_artifact_version_ids


def test_semantically_distant_visible_candidate_can_be_missed() -> None:
    visible = generate_direct_contamination().recovery_input()
    data = visible.model_dump(mode="python")
    for artifact in data["visible_artifacts"]:
        if artifact["version_id"] == "mem_000001:v1":
            artifact["content"] = (
                "Oblique symbolic synopsis: zeta kappa omega lattice transition."
            )
    paraphrased = VisibleBenchmarkState.model_validate(data)

    result = run_semantic_only_tracing(paraphrased, clock=_clock())

    assert _scores(result)["mem_000001:v1"] < SEMANTIC_ONLY_DEFAULT_THRESHOLD
    assert "mem_000001:v1" in result.active_artifact_version_ids


@pytest.mark.parametrize("generator", GENERATORS)
def test_original_scenario_remains_unchanged(generator: ScenarioGenerator) -> None:
    scenario = generator()
    before = scenario.model_dump_json()

    run_semantic_only_tracing(scenario.recovery_input(), clock=_clock())

    assert scenario.model_dump_json() == before


def test_result_metadata_has_no_hidden_or_counterfactual_data() -> None:
    masked = apply_provenance_mask_v01(
        generate_false_exposure(),
        requested_percent=60,
        masking_seed=MASKING_SEED,
    )
    result = run_semantic_only_tracing(masked.recovery_input(), clock=_clock())
    serialized = result.model_dump_json()
    metadata = masked.masking_metadata
    assert metadata is not None

    assert result.method_name == SEMANTIC_ONLY_METHOD_NAME
    assert result.method_metadata["uses_hidden_lineage"] is False
    assert result.method_metadata["uses_counterfactual_validation"] is False
    for forbidden in (
        "ground_truth_label",
        "hidden_ground_truth",
        "true_lineage_edges",
        "hidden_edge_ids",
        "masking_metadata",
        "CLEAN",
        "CONTAMINATED",
        "EXPOSED_SAFE",
        "benchmark_evidence",
    ):
        assert forbidden not in serialized
    for edge_id in metadata.hidden_edge_ids:
        assert edge_id not in serialized


def test_result_serialization_round_trips() -> None:
    result = run_semantic_only_tracing(
        generate_delayed_contamination().recovery_input(), clock=_clock()
    )

    restored = BaselineResult.model_validate_json(result.model_dump_json())

    assert restored == result
    assert restored.runtime_seconds == 0.125


def test_non_monotonic_clock_is_rejected() -> None:
    with pytest.raises(ValueError, match="monotonic"):
        run_semantic_only_tracing(
            generate_clean_control().recovery_input(),
            clock=_clock(start=2.0, end=1.0),
        )
