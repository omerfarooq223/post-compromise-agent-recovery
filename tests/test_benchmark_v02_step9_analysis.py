"""Focused gates for the sealed Step-9 held-out analysis layer."""

from eval.v02.heldout_analysis import (
    ANALYSIS_VERSION,
    DEPLOYABLE_BASELINES,
    PAIRED_METRICS,
    _estimate,
    _summarize,
)


def _row(*, value, status="DEFINED", terminal_status="COMPLETED", cluster="c1"):
    experiment = None
    if terminal_status == "COMPLETED":
        experiment = {
            "primary_metrics": {
                "actionable_security_recovery": {
                    "status": status,
                    "value": value,
                    "numerator": value if value is not None else None,
                    "denominator": 1 if value is not None else 0,
                    "undefined_reason": None if value is not None else "not actionable",
                }
            }
        }
    return {
        "terminal": {"status": terminal_status},
        "experiment": experiment,
        "cluster_id": cluster,
    }


def test_analysis_contract_keeps_only_preregistered_deployable_contrasts():
    assert ANALYSIS_VERSION == "benchmark-v0.2-step9-heldout-generalization-analysis-v1"
    assert DEPLOYABLE_BASELINES == ("B1", "B2", "B4", "B5")
    assert "accepted_verified_recovery" not in PAIRED_METRICS


def test_summary_retains_defined_undefined_and_failed_rows_separately():
    summary = _summarize([
        _row(value=1.0, cluster="c1"),
        _row(value=None, status="UNDEFINED", cluster="c1"),
        _row(value=None, terminal_status="FAILED_PARSE", cluster="c2"),
    ], "actionable_security_recovery")
    assert summary["scheduled"] == 3
    assert summary["defined"] == 1
    assert summary["undefined"] == 1
    assert summary["failed"] == 1
    assert summary["ratio_of_sums"] == 1.0


def test_nonpooled_estimate_uses_ratio_for_rates_and_mean_for_counts():
    summary = {"ratio_of_sums": 0.25, "mean_defined": 0.5}
    assert _estimate(summary, "actionable_security_recovery") == 0.25
    assert _estimate(summary, "unnecessary_repair_count") == 0.5
