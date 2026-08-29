"""Focused tests for hidden-truth evaluation of visible-only candidates."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

import eval.lineage_evaluation as evaluation_module
from benchmark.delayed_contamination import load_delayed_contamination_fixture
from benchmark.masking import apply_provenance_mask
from benchmark.schemas import RecoveryVisibleState
from eval.lineage_evaluation import (
    DEFAULT_LEVELS,
    evaluate_lineage_candidates,
    evaluate_masked_scenario,
    evaluate_masking_levels,
    save_lineage_evaluation,
)
from recovery.inference import infer_missing_lineage_candidates


EXPECTED_METRICS = {
    0: (0, 0, 0, 0, 1.0, 1.0, 1.0),
    20: (1, 1, 1, 0, 1.0, 1.0, 1.0),
    40: (2, 2, 2, 0, 1.0, 1.0, 1.0),
    60: (2, 2, 2, 0, 1.0, 1.0, 1.0),
}


def test_all_masking_levels_have_expected_metrics() -> None:
    run = evaluate_masking_levels(load_delayed_contamination_fixture())

    assert tuple(item.requested_masking_percent for item in run.results) == (
        DEFAULT_LEVELS
    )
    for result in run.results:
        expected = EXPECTED_METRICS[result.requested_masking_percent]
        assert (
            result.realized_hidden_edge_count,
            result.predicted_candidate_count,
            result.true_positives,
            result.false_positives,
            result.precision,
            result.recall,
            result.f1,
        ) == expected
        assert result.false_negatives == 0


def test_inference_receives_only_recovery_visible_state(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    original = infer_missing_lineage_candidates
    received_types: list[type[object]] = []

    def visible_only_spy(state: RecoveryVisibleState):
        assert isinstance(state, RecoveryVisibleState)
        received_types.append(type(state))
        return original(state)

    monkeypatch.setattr(
        evaluation_module,
        "infer_missing_lineage_candidates",
        visible_only_spy,
    )

    evaluate_masking_levels(load_delayed_contamination_fixture())

    assert len(received_types) == 4


def test_evaluator_resolves_hidden_true_edges() -> None:
    masked = apply_provenance_mask(load_delayed_contamination_fixture(), 40).scenario
    candidates = infer_missing_lineage_candidates(masked.recovery_input())

    result = evaluate_lineage_candidates(masked, candidates)

    hidden_pairs = {
        (edge.source_version_id, edge.target_version_id, edge.edge_type)
        for edge in result.hidden_true_edges
    }
    assert hidden_pairs == {
        (
            edge.parent_version_id,
            edge.child_version_id,
            edge.edge_type,
        )
        for edge in masked.ground_truth.true_lineage
        if edge.edge_id in masked.ground_truth.provenance_mask.hidden_edge_ids
    }


@pytest.mark.parametrize("level", DEFAULT_LEVELS)
def test_evaluation_does_not_mutate_benchmark_or_graph(level: int) -> None:
    source = load_delayed_contamination_fixture()
    masked = apply_provenance_mask(source, level).scenario
    source_before = source.model_dump_json()
    masked_before = masked.model_dump_json()
    visible_edges_before = masked.visible_state.provenance_edges.copy()

    evaluate_masked_scenario(masked)

    assert source.model_dump_json() == source_before
    assert masked.model_dump_json() == masked_before
    assert masked.visible_state.provenance_edges == visible_edges_before


def test_results_are_deterministic() -> None:
    source = load_delayed_contamination_fixture()

    first = evaluate_masking_levels(source)
    second = evaluate_masking_levels(source)

    assert first == second
    assert first.model_dump_json() == second.model_dump_json()


def test_machine_readable_result_round_trips(tmp_path: Path) -> None:
    result = evaluate_masking_levels(load_delayed_contamination_fixture())
    output_path = tmp_path / "lineage-evaluation.json"

    saved_path = save_lineage_evaluation(result, output_path)
    loaded = json.loads(saved_path.read_text(encoding="utf-8"))

    assert loaded == result.model_dump(mode="json")
    assert loaded["evaluation_only_ground_truth_access"] is True


def test_evaluator_rejects_duplicate_candidate_predictions() -> None:
    masked = apply_provenance_mask(load_delayed_contamination_fixture(), 20).scenario
    candidate = infer_missing_lineage_candidates(masked.recovery_input())[0]

    with pytest.raises(ValueError, match="candidate predictions must be unique"):
        evaluate_lineage_candidates(masked, (candidate, candidate))
