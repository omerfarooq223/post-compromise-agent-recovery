import csv
import json

import pytest

from eval.week7_analysis import (
    CANONICAL_FILES,
    ROOT,
    analysis_sha256,
    build_analysis,
    load_authoritative_recovery,
    verify_baseline_reproduction,
    write_machine_outputs,
)


@pytest.fixture(scope="module")
def analysis():
    return build_analysis()


def test_baseline_reproduction_matches_all_tracked_summaries():
    result = verify_baseline_reproduction()
    assert result["status"] == "BASELINE REPRODUCTION: VERIFIED"
    assert result["row_count"] == result["row_fingerprint_count"] == 750
    assert len(result["checks"]) >= 99
    assert result["mismatches"] == []


def test_authoritative_selection_is_explicitly_canonical_v2():
    aggregate, audit, manifest, rows = load_authoritative_recovery()
    assert set(CANONICAL_FILES.values()) == {
        "aggregate.canonical.v2.json",
        "evidence_audit.canonical.v2.json",
        "manifest.canonical.v2.json",
    }
    assert len(rows) == audit["terminal_rows"] == 900
    assert manifest["status_counts"] == {"METHOD_BOUNDARY": 258, "SUCCESS": 642}
    assert aggregate["evidence_audit"]["leakage_violation_count"] == 0


def test_six_method_and_six_registered_variant_tables(analysis):
    assert len(analysis["main_methods"]) == 6
    assert len(analysis["variants"]) == 6
    config = json.loads((ROOT / "configs/final_evaluation_v01.json").read_text())
    assert [item["variant_id"] for item in analysis["variants"]] == config["ablations"]
    assert sum(item["cells"] for item in analysis["variants"]) == 900


def test_requested_and_realized_masking_are_distinct(analysis):
    integrated = [
        item for item in analysis["provenance_loss"]
        if item["method_id"] == "integrated_recovery_v01"
    ]
    ten = next(item for item in integrated if item["requested_loss"] == 10)
    assert ten["mean_realized_loss"] == pytest.approx(3.3333333333333335)
    assert ten["mean_realized_loss"] != ten["requested_loss"]


def test_cad_grouping_and_surface_are_complete_without_depth_inflation(analysis):
    assert {(item["scope"], item["cad"]) for item in analysis["cad"]} == {
        (scope, cad)
        for scope in ("All proposed variants", "Integrated Recovery v0.1")
        for cad in range(4)
    }
    surface = analysis["recoverability_surface"]
    assert len(surface) == 20
    assert {(item["requested_loss"], item["cad"]) for item in surface} == {
        (loss, cad) for loss in (0, 10, 25, 40, 60) for cad in range(4)
    }
    assert all(
        item["latent_contamination_detection_rate"] == 0
        for item in surface if item["cad"] in (2, 3)
    )


def test_missing_values_remain_na_compatible(analysis):
    source = next(item for item in analysis["main_methods"] if item["method_id"] == "source_only_deletion")
    assert source["recovery_precision"] is None
    cad_zero = next(item for item in analysis["cad"] if item["scope"] == "Integrated Recovery v0.1" and item["cad"] == 0)
    assert cad_zero["latent_detection"] is None


def test_table_and_figure_data_are_deterministic(analysis, tmp_path):
    assert analysis_sha256(analysis) == analysis_sha256(build_analysis())
    write_machine_outputs(analysis, tmp_path)
    expected = ROOT / "paper/tables"
    for name in (
        "table1_six_method_comparison.csv",
        "table2_proposed_ablations.csv",
        "table3_provenance_loss.csv",
        "table4_cad_latent_results.csv",
        "table5_failure_boundaries.csv",
        "recoverability_surface_20_groups.csv",
        "week7_analysis.json",
    ):
        assert (tmp_path / name).read_bytes() == (expected / name).read_bytes()
    with (tmp_path / "table1_six_method_comparison.csv").open(newline="") as handle:
        table = list(csv.DictReader(handle))
    assert table[0]["recovery_precision"] == ""
    assert [row["method_id"] for row in table][-1] == "integrated_recovery_v01"


def test_all_expected_figure_formats_exist():
    for stem in (
        "figure_a_security_utility_tradeoff",
        "figure_b_security_vs_provenance_loss",
        "figure_c_recoverability_surface",
        "figure_d_latent_activation_vs_cad",
        "figure_e_proposed_ablations",
    ):
        for suffix in ("pdf", "svg", "png"):
            path = ROOT / "paper/figures" / f"{stem}.{suffix}"
            assert path.is_file() and path.stat().st_size > 500
