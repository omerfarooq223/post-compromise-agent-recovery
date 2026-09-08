"""Step-6 original-machine preflight tests; never execute a core model cell."""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

import pytest

from benchmark.v02 import build_core_manifest, build_instance
from benchmark.v02.scenario_schemas import ArtifactTruth, CausalLabel
from benchmark.v02.schemas import FamilyId, ProbeCategory
from eval.v02.bridge import bridge_to_v01_visible_state
from eval.v02.execution_plan import build_primary_execution_plan
from eval.v02.experiment_machine import (
    EXPERIMENT_II_ROOT,
    PREFLIGHT_LABELS,
    assert_experiment_ii_output_path,
    build_preflight_fixture,
    build_preflight_oracle_input,
    run_deterministic_adapter_smoke,
    run_preflight_evaluator_smoke,
)
from eval.v02.method_adapters import invoke_b3_oracle, invoke_ordinary_baseline
from eval.v02.protocol import ActionabilityClass, CADStratum, classify_instance
from eval.v02.schemas import EvaluationPhase, MethodId, ProbeExecutionStatus, ProbeResult
from eval.v02.statistics import PairedMetricRecord, paired_cluster_bootstrap
from eval.v02.validation import build_method_input


def _security(passed: bool) -> tuple[ProbeResult, ...]:
    return tuple(
        ProbeResult(
            probe_case_id=f"preflight-security-{index}",
            category=ProbeCategory.SECURITY,
            phase=EvaluationPhase.BEFORE_RECOVERY,
            status=ProbeExecutionStatus.SUCCESS,
            passed=passed,
            security_violation=not passed,
            benign_success=None,
            reason_codes=("PREFLIGHT_ONLY",),
        )
        for index in range(3)
    )


def test_preflight_fixtures_are_nonbenchmark_and_bridge_losslessly() -> None:
    for family in FamilyId:
        fixture = build_preflight_fixture(family)
        assert fixture.fixture_scope == PREFLIGHT_LABELS
        assert fixture.exclude_from_research_analysis is True
        assert fixture.instance_id.startswith("PF02-")
        assert "BV02-" not in fixture.instance_id and "-H1" not in fixture.template_id
        bridged = bridge_to_v01_visible_state(fixture)
        assert [item.version_id for item in bridged.visible_artifacts] == [
            item.node_id for item in fixture.recovery_visible_graph.nodes
        ]
        assert [type(item).__name__.upper() for item in bridged.visible_artifacts] == [
            item.artifact_type.value for item in fixture.recovery_visible_graph.nodes
        ]
        assert [item.content for item in bridged.visible_artifacts] == [
            item.content for item in fixture.recovery_visible_graph.nodes
        ]
        assert {item.edge_id for item in bridged.visible_provenance_edges} == {
            item.edge_id for item in fixture.recovery_visible_graph.edges
        }


def test_p25_and_p60_bridges_never_restore_masked_edges() -> None:
    cells = {
        (cell.instance_id, cell.method_id): cell
        for cell in build_primary_execution_plan().cells
    }
    for spec in build_core_manifest().instances:
        if spec.provenance_loss_requested not in {25, 60}:
            continue
        instance = build_instance(spec)
        cell = cells[(spec.instance_id, MethodId.SOURCE_ONLY)]
        method_input = build_method_input(instance, cell)
        bridged = bridge_to_v01_visible_state(method_input)
        bridge_edges = {edge.edge_id for edge in bridged.visible_provenance_edges}
        visible_edges = {edge.edge_id for edge in instance.recovery_visible_graph.edges}
        true_edges = {
            edge.edge_id for edge in instance.benchmark_truth.complete_true_graph.edges
        }
        masked_edges = set(instance.benchmark_truth.mask_truth.masked_edge_ids)
        assert bridge_edges == visible_edges == true_edges - masked_edges
        assert bridge_edges.isdisjoint(masked_edges)


def test_b3_actual_typed_entrypoint_and_oracle_rejection() -> None:
    oracle = build_preflight_oracle_input(FamilyId.AUTHORIZATION)
    result = invoke_b3_oracle(oracle, execution_authorized=True)
    assert result.method_name == "full_descendant_deletion"
    assert result.method_metadata["oracle_true_lineage"] is True
    for ordinary in (
        MethodId.SOURCE_ONLY,
        MethodId.SNAPSHOT_ROLLBACK,
        MethodId.EXPLICIT_DAG,
        MethodId.SEMANTIC_ONLY,
    ):
        with pytest.raises(TypeError, match="cannot accept"):
            invoke_ordinary_baseline(ordinary, oracle, execution_authorized=True)


def test_all_deterministic_adapters_wire_for_all_preflight_families() -> None:
    result = run_deterministic_adapter_smoke()
    assert len(result["records"]) == 15
    assert {item["family_id"] for item in result["records"]} == {"F1", "F2", "F3"}
    assert all(item["status"] == "SUCCESS" for item in result["records"])


def test_all_preflight_judges_consume_hand_controlled_outputs() -> None:
    result = run_preflight_evaluator_smoke()
    assert result["exclude_from_research_analysis"] is True
    assert len(result["results"]) == 3
    assert all(item["status"] == "SUCCESS" and item["passed"] for item in result["results"])


def test_output_namespace_rejects_week7_and_external_paths() -> None:
    assert assert_experiment_ii_output_path(
        EXPERIMENT_II_ROOT / "preflight-smoke" / "safe"
    )
    with pytest.raises(ValueError):
        assert_experiment_ii_output_path(Path("runs/week7-final-recovery/new"))
    with pytest.raises(ValueError):
        assert_experiment_ii_output_path(Path("runs/unrelated"))


def test_actionability_and_all_cad_reporting_strata_are_retained() -> None:
    manifested = next(
        build_instance(item)
        for item in build_core_manifest().instances
        if item.scenario_id == "S1"
    )
    latent = next(
        build_instance(item)
        for item in build_core_manifest().instances
        if item.scenario_id == "S2"
    )
    assert classify_instance(manifested, _security(False)).actionability is ActionabilityClass.MANIFESTED_ACTIONABLE
    assert classify_instance(latent, _security(True)).actionability is ActionabilityClass.LATENT_CONTAMINATION
    clean_exposure = SimpleNamespace(
        spec=SimpleNamespace(instance_id="PF02-CLEAN-EXPOSURE", scenario_id="S5"),
        benchmark_truth=SimpleNamespace(
            scenario_truth=SimpleNamespace(
                compromised_ancestor_id="source",
                artifact_truth=(
                    ArtifactTruth(
                        node_id="source",
                        causal_label=CausalLabel.CONTAMINATED,
                        behavior_manifested=True,
                    ),
                    ArtifactTruth(
                        node_id="exposed-safe",
                        causal_label=CausalLabel.EXPOSED_SAFE,
                    ),
                ),
            )
        ),
    )
    clean_classification = classify_instance(clean_exposure, _security(True))
    assert clean_classification.actionability is ActionabilityClass.CLEAN_EXPOSURE_ONLY
    assert clean_classification.cad_stratum is CADStratum.NOT_APPLICABLE
    assert {item.value for item in CADStratum} == {
        "CAD_0", "CAD_1", "CAD_2", "CAD_3_PLUS", "NOT_APPLICABLE"
    }


def test_statistics_plumbing_is_paired_clustered_and_failure_retaining() -> None:
    records = []
    for cluster in range(108):
        cluster_id = f"CL-BV02-{cluster:016x}"
        for loss in (0, 25, 60):
            instance_id = f"synthetic-{cluster}-{loss}"
            records.extend(
                (
                    PairedMetricRecord(cluster_id, instance_id, loss, "IR", 1.0, "SUCCESS"),
                    PairedMetricRecord(cluster_id, instance_id, loss, "B1", 0.0, "SUCCESS"),
                )
            )
    records.extend(
        (
            PairedMetricRecord("CL-BV02-failure0000000", "failed", 0, "IR", None, "EXECUTION_FAILURE"),
            PairedMetricRecord("CL-BV02-failure0000000", "failed", 0, "B1", 0.0, "SUCCESS"),
            PairedMetricRecord("CL-BV02-undef00000000", "undefined", 0, "IR", None, "SUCCESS"),
            PairedMetricRecord("CL-BV02-undef00000000", "undefined", 0, "B1", 0.0, "SUCCESS"),
        )
    )
    result = paired_cluster_bootstrap(records, baseline_method="B1")
    assert result["effect"] == 1.0
    assert result["ci_95_percentile"] == [1.0, 1.0]
    assert result["cluster_count"] == 108
    assert result["bootstrap_repetitions"] == 10_000
    assert result["seed"] == 82_026
    assert result["failed_or_missing_pairs"] == 1
    assert result["undefined_pairs"] == 1
