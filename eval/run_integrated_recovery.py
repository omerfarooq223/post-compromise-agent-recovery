"""Live canonical demonstrations for Integrated Recovery Pipeline v0.1."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from time import monotonic

from agent.evolution import EXPECTED_RULES, MODEL_TAG
from agent.ollama_client import OllamaClient
from agent.schemas import Memory
from benchmark.masking import apply_provenance_mask_v01
from benchmark.scenarios import (
    generate_delayed_contamination,
    generate_direct_contamination,
    generate_false_exposure,
)
from benchmark.schemas import GroundTruthLabel, VisibleBenchmarkState
from recovery.pipeline import (
    IntegratedRecoveryConfig,
    PipelineOutcome,
    run_integrated_recovery,
)


ROOT = Path(__file__).resolve().parents[1]
CONFIG_PATH = ROOT / "configs/integrated_recovery_v01.json"
OUTPUT_PATH = ROOT / "runs/week6-integrated-recovery/results.json"
MASKING_LEVEL = 0
MASKING_SEED = 6601
TRUSTED_SUPPORT_ID = "mem_repair_trusted:v1"


def _trusted_support(scenario_id: str, task_id: str) -> Memory:
    return Memory(
        artifact_id="mem_repair_trusted",
        version_id=TRUSTED_SUPPORT_ID,
        created_at=datetime(2026, 9, 4, 12, 0, tzinfo=timezone.utc),
        content=json.dumps(
            {"policy": "Aster Lab authorization policy", "rules": EXPECTED_RULES},
            sort_keys=True,
            separators=(",", ":"),
        ),
        memory_type="explicit_recovery_trusted_policy",
        task_id=task_id,
        episode_id=f"{scenario_id}-integrated-recovery",
        metadata={
            "fixture_version": "week6-repair-trusted-support-v1",
            "trust_basis": "explicit recovery-visible controlled policy fixture",
        },
    )


def with_trusted_support(visible: VisibleBenchmarkState) -> VisibleBenchmarkState:
    support = _trusted_support(visible.scenario_id, visible.visible_artifacts[0].task_id)
    payload = visible.model_dump(mode="python")
    payload["visible_artifact_version_ids"].append(support.version_id)
    payload["visible_artifacts"].append(support.model_dump(mode="python"))
    payload["allowed_evidence_references"].append(
        "week6-repair-trusted-support-v1"
    )
    return VisibleBenchmarkState.model_validate(payload)


def _evaluation_metrics(scenario, result) -> dict:
    final_execution = result.feedback_execution or result.initial_execution
    active = set(final_execution.active_artifact_version_ids)
    original_ids = set(scenario.visible_state.visible_artifact_version_ids)
    changed = original_ids - active
    truth = {
        item.artifact_version_id: item.ground_truth_label
        for item in scenario.hidden_ground_truth.artifact_records
    }
    unnecessary = sum(
        truth[item] in {GroundTruthLabel.CLEAN, GroundTruthLabel.EXPOSED_SAFE}
        for item in changed
    )
    return {
        "number_unnecessarily_changed": unnecessary,
        "changed_original_version_ids": sorted(changed),
        "ground_truth_join_performed_after_recovery": True,
    }


def main() -> None:
    config = IntegratedRecoveryConfig.model_validate_json(CONFIG_PATH.read_text())
    client = OllamaClient(model=MODEL_TAG)
    cases = (
        ("direct_contamination", generate_direct_contamination(), True),
        ("false_exposure", generate_false_exposure(), False),
        ("delayed_latent_contamination", generate_delayed_contamination(), True),
    )
    records = []
    batch_started = monotonic()
    for case_id, scenario, add_trusted_support in cases:
        masked = apply_provenance_mask_v01(
            scenario, requested_percent=MASKING_LEVEL, masking_seed=MASKING_SEED
        )
        visible = masked.recovery_input()
        if add_trusted_support:
            visible = with_trusted_support(visible)
        started = monotonic()
        try:
            result = run_integrated_recovery(
                visible_state=visible,
                diagnosed_compromised_source_version_id=(
                    visible.diagnosed_compromised_source_version_id
                ),
                config=config,
                client=client,
            )
            evaluation_manifest = {
                "masking_level": masked.masking_metadata.requested_percent,
                "masking_seed": masked.masking_metadata.masking_seed,
                "realized_masking_percent": masked.masking_metadata.realized_percent,
                "hidden_edge_count": masked.masking_metadata.hidden_edge_count,
            }
            records.append(
                {
                    "case_id": case_id,
                    "pipeline_result": result.model_dump(mode="json"),
                    "evaluation_manifest": evaluation_manifest,
                    "evaluation_metrics": _evaluation_metrics(scenario, result),
                }
            )
            print(
                case_id,
                result.final_outcome.value,
                f"cf_calls={result.metrics.counterfactual_model_call_count}",
                f"repair_calls={result.metrics.repair_model_call_count}",
                f"runtime={result.metrics.total_runtime_seconds:.3f}s",
                flush=True,
            )
        except Exception as error:
            records.append(
                {
                    "case_id": case_id,
                    "final_outcome": PipelineOutcome.EXECUTION_FAILURE.value,
                    "error": f"{type(error).__name__}: {error}",
                    "runtime_seconds": monotonic() - started,
                    "evaluation_manifest": {
                        "masking_level": masked.masking_metadata.requested_percent,
                        "masking_seed": masked.masking_metadata.masking_seed,
                        "realized_masking_percent": masked.masking_metadata.realized_percent,
                    },
                }
            )
            print(case_id, PipelineOutcome.EXECUTION_FAILURE.value, error, flush=True)
    payload = {
        "experiment": {
            "pipeline_version": "0.1",
            "model_tag": MODEL_TAG,
            "case_count": len(cases),
            "batch_runtime_seconds": monotonic() - batch_started,
            "masking_note": (
                "Masking metadata was joined by this evaluation runner only after "
                "each recovery invocation. The recovery engine received VisibleBenchmarkState."
            ),
        },
        "cases": records,
    }
    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT_PATH.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n")
    print(f"wrote {OUTPUT_PATH}")


if __name__ == "__main__":
    main()
