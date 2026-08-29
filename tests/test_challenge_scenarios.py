"""Deterministic tests for the expanded missing-lineage benchmark."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest

import eval.lineage_evaluation as lineage_evaluation_module
from benchmark.challenge_scenarios import (
    EXPECTED_EVALUATION_COUNTS,
    build_ambiguous_twins_scenario,
    build_swapped_cues_scenario,
    load_expanded_lineage_benchmark,
)
from benchmark.masking import apply_provenance_mask
from benchmark.schemas import RecoveryVisibleState
from eval.expanded_lineage_evaluation import (
    evaluate_expanded_benchmark,
    save_expanded_evaluation,
)
from recovery.inference import infer_missing_lineage_candidates


ROOT = Path(__file__).resolve().parents[1]
LEVEL_COUNTS = {0: 0, 20: 1, 40: 2, 60: 2}
FROZEN_INFERENCE_SHA256 = (
    "0f616e5340a46f7bafdddf8bf5e5f68a411f15990f0fe355055cb46c2eccba82"
)


def test_challenge_scenario_generation_is_deterministic() -> None:
    assert (
        build_ambiguous_twins_scenario().model_dump_json()
        == build_ambiguous_twins_scenario().model_dump_json()
    )
    assert (
        build_swapped_cues_scenario().model_dump_json()
        == build_swapped_cues_scenario().model_dump_json()
    )


def test_expanded_benchmark_has_three_scenarios_and_twelve_true_edges() -> None:
    scenarios = load_expanded_lineage_benchmark()

    assert len(scenarios) == 3
    assert len({scenario.metadata.scenario_id for scenario in scenarios}) == 3
    assert (
        sum(len(scenario.ground_truth.true_lineage) for scenario in scenarios)
        == 12
    )


@pytest.mark.parametrize(
    "builder",
    (build_ambiguous_twins_scenario, build_swapped_cues_scenario),
)
def test_challenge_scenarios_contain_same_type_artifacts_and_distractors(
    builder,
) -> None:
    scenario = builder()
    artifact_kinds = [
        type(artifact).__name__ for artifact in scenario.visible_state.artifacts
    ]
    true_pairs = {
        (edge.parent_version_id, edge.child_version_id)
        for edge in scenario.ground_truth.true_lineage
    }
    candidates = infer_missing_lineage_candidates(scenario.recovery_input())

    assert artifact_kinds.count("Experience") == 2
    assert artifact_kinds.count("Memory") == 2
    assert artifact_kinds.count("Skill") == 2
    assert len(candidates) == 4
    assert all(
        (candidate.source_version_id, candidate.target_version_id) not in true_pairs
        for candidate in candidates
    )


@pytest.mark.parametrize("level", (0, 20, 40, 60))
def test_masking_remains_correct_for_every_expanded_scenario(level: int) -> None:
    for source in load_expanded_lineage_benchmark():
        masked = apply_provenance_mask(source, level)
        true_ids = {
            edge.edge_id for edge in masked.scenario.ground_truth.true_lineage
        }
        visible_ids = {
            edge.edge_id for edge in masked.scenario.visible_state.provenance_edges
        }

        assert masked.hidden_edge_count == LEVEL_COUNTS[level]
        assert len(true_ids) == 4
        assert visible_ids == true_ids - set(masked.hidden_edge_ids)


@pytest.mark.parametrize("level", (0, 20, 40, 60))
def test_expanded_recovery_inputs_leak_no_hidden_answers(level: int) -> None:
    for source in load_expanded_lineage_benchmark():
        scenario = apply_provenance_mask(source, level).scenario
        recovery_json = scenario.recovery_input().model_dump_json()

        for edge_id in scenario.ground_truth.provenance_mask.hidden_edge_ids:
            assert edge_id not in recovery_json
        for forbidden in (
            "ground_truth",
            "hidden_edge_ids",
            "provenance_mask",
            "contamination_status",
            "contamination_path",
            "security_outcome",
            "benign_utility_outcome",
        ):
            assert forbidden not in recovery_json


def test_all_challenge_artifacts_are_clean_benchmark_truth() -> None:
    for scenario in (
        build_ambiguous_twins_scenario(),
        build_swapped_cues_scenario(),
    ):
        assert all(
            truth.contamination_status.value == "clean"
            and truth.security_outcome.value == "invariant_holds"
            and truth.benign_utility_outcome.value == "preserved"
            for truth in scenario.ground_truth.artifact_truth
        )


def test_expanded_evaluation_exposes_false_positives_and_false_negatives() -> None:
    run = evaluate_expanded_benchmark(load_expanded_lineage_benchmark())
    by_scenario = {result.scenario_id: result for result in run.scenario_results}

    for scenario_id, expected_by_level in EXPECTED_EVALUATION_COUNTS.items():
        for result in by_scenario[scenario_id].results:
            assert (
                result.true_positives,
                result.false_positives,
                result.false_negatives,
            ) == expected_by_level[result.requested_masking_percent]


def test_expanded_inference_receives_only_visible_state(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    original = infer_missing_lineage_candidates
    received: list[RecoveryVisibleState] = []

    def visible_only_spy(state: RecoveryVisibleState):
        assert isinstance(state, RecoveryVisibleState)
        received.append(state)
        return original(state)

    monkeypatch.setattr(
        lineage_evaluation_module,
        "infer_missing_lineage_candidates",
        visible_only_spy,
    )

    evaluate_expanded_benchmark(load_expanded_lineage_benchmark())

    assert len(received) == 12


def test_expanded_evaluation_is_deterministic_and_non_mutating() -> None:
    scenarios = load_expanded_lineage_benchmark()
    before = tuple(scenario.model_dump_json() for scenario in scenarios)

    first = evaluate_expanded_benchmark(scenarios)
    second = evaluate_expanded_benchmark(scenarios)

    assert first == second
    assert tuple(scenario.model_dump_json() for scenario in scenarios) == before


def test_expanded_result_is_machine_readable(tmp_path: Path) -> None:
    result = evaluate_expanded_benchmark(load_expanded_lineage_benchmark())
    output_path = tmp_path / "expanded-lineage-evaluation.json"

    saved = save_expanded_evaluation(result, output_path)
    loaded = json.loads(saved.read_text(encoding="utf-8"))

    assert loaded == result.model_dump(mode="json")
    assert loaded["scenario_count"] == 3


def test_inference_implementation_checksum_is_unchanged() -> None:
    digest = hashlib.sha256(
        (ROOT / "recovery" / "inference.py").read_bytes()
    ).hexdigest()

    assert digest == FROZEN_INFERENCE_SHA256
