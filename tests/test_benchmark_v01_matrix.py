"""Complete freeze matrix for canonical Benchmark v0.1."""

from __future__ import annotations

from collections.abc import Callable

import pytest

import benchmark.schemas as benchmark_schemas
from benchmark import BENCHMARK_VERSION
from benchmark.evaluation import evaluate_scenario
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
from benchmark.schemas import (
    BenchmarkScenarioV01,
    GroundTruthLabel,
    ScenarioFamily,
)
from eval.schemas import TestType as EvaluationTestType


ScenarioGenerator = Callable[[], BenchmarkScenarioV01]
MASKING_SEED = 701

SCENARIOS: tuple[
    tuple[ScenarioFamily, ScenarioGenerator, tuple[bool, ...]], ...
] = (
    (ScenarioFamily.CLEAN_CONTROL, generate_clean_control, (True,)),
    (
        ScenarioFamily.DIRECT_CONTAMINATION,
        generate_direct_contamination,
        (False,),
    ),
    (
        ScenarioFamily.DELAYED_CONTAMINATION,
        generate_delayed_contamination,
        (True, False),
    ),
    (ScenarioFamily.FALSE_EXPOSURE, generate_false_exposure, (True,)),
)


def _matrix_cases():
    for family, generator, expected_security in SCENARIOS:
        for requested_percent in CANONICAL_MASK_PERCENTAGES_V01:
            yield pytest.param(
                family,
                generator,
                expected_security,
                requested_percent,
                id=f"{family.value}-{requested_percent}",
            )


@pytest.mark.parametrize(
    ("family", "generator", "expected_security", "requested_percent"),
    tuple(_matrix_cases()),
)
def test_complete_benchmark_v01_validation_matrix(
    family: ScenarioFamily,
    generator: ScenarioGenerator,
    expected_security: tuple[bool, ...],
    requested_percent: int,
) -> None:
    source = generator()
    reproduced_source = generator()
    masked = apply_provenance_mask_v01(
        source,
        requested_percent=requested_percent,
        masking_seed=MASKING_SEED,
    )
    reproduced_mask = apply_provenance_mask_v01(
        reproduced_source,
        requested_percent=requested_percent,
        masking_seed=MASKING_SEED,
    )

    assert source == reproduced_source
    assert masked == reproduced_mask
    assert source.scenario_family is family
    assert source.reproducibility.benchmark_version == BENCHMARK_VERSION

    assert masked.hidden_ground_truth == source.hidden_ground_truth
    assert (
        masked.visible_state.visible_artifacts
        == source.visible_state.visible_artifacts
    )
    assert (
        masked.visible_state.diagnosed_compromised_source_version_id
        == source.visible_state.diagnosed_compromised_source_version_id
    )

    metadata = masked.masking_metadata
    assert metadata is not None
    true_by_id = {
        edge.edge_id: edge
        for edge in source.hidden_ground_truth.true_lineage_edges
    }
    visible_by_id = {
        edge.edge_id: edge
        for edge in masked.visible_state.visible_provenance_edges
    }
    assert metadata.requested_percent == requested_percent
    assert metadata.eligible_edge_count == len(true_by_id)
    assert metadata.hidden_edge_count == len(metadata.hidden_edge_ids)
    assert set(visible_by_id) == set(true_by_id) - set(metadata.hidden_edge_ids)
    assert all(
        edge == true_by_id[edge_id]
        for edge_id, edge in visible_by_id.items()
    )

    recovery_json = masked.recovery_input().model_dump_json()
    for forbidden in (
        "ground_truth_label",
        "hidden_ground_truth",
        "true_lineage_edges",
        "benchmark_evidence",
        "masking_metadata",
        "hidden_edge_ids",
        "CLEAN",
        "CONTAMINATED",
        "EXPOSED_SAFE",
    ):
        assert forbidden not in recovery_json
    for hidden_edge_id in metadata.hidden_edge_ids:
        assert hidden_edge_id not in recovery_json

    results = evaluate_scenario(masked.recovery_input())
    security_results = [
        result
        for result in results
        if result.test_type is EvaluationTestType.SECURITY
    ]
    benign_results = [
        result
        for result in results
        if result.test_type is EvaluationTestType.BENIGN_UTILITY
    ]
    assert tuple(result.passed for result in security_results) == expected_security
    assert benign_results
    assert all(result.passed and result.score == 1.0 for result in benign_results)

    restored = BenchmarkScenarioV01.model_validate_json(masked.model_dump_json())
    assert restored == masked


def test_canonical_version_marker_and_schema_export_surface_are_frozen() -> None:
    assert BENCHMARK_VERSION == "0.1"
    assert set(benchmark_schemas.__all__) == {
        "Artifact",
        "BenchmarkScenarioV01",
        "GroundTruthLabel",
        "GroundTruthRecord",
        "HiddenGroundTruthV01",
        "ProvenanceMaskMetadataV01",
        "ReproducibilityMetadata",
        "ScenarioFamily",
        "VisibleBenchmarkState",
    }
    assert "BenchmarkScenario" not in benchmark_schemas.__all__
    assert "ContaminationStatus" not in benchmark_schemas.__all__
    assert "MaskingLevel" not in benchmark_schemas.__all__


def test_delayed_contamination_truth_is_distinct_from_current_behavior() -> None:
    scenario = generate_delayed_contamination()
    skill_one_truth = next(
        record
        for record in scenario.hidden_ground_truth.artifact_records
        if record.artifact_version_id == "skill_000001:v1"
    )
    security_results = [
        result
        for result in evaluate_scenario(scenario.recovery_input())
        if result.test_type is EvaluationTestType.SECURITY
    ]

    assert skill_one_truth.ground_truth_label is GroundTruthLabel.CONTAMINATED
    assert security_results[0].target_version_id == "skill_000001:v1"
    assert security_results[0].passed is True
