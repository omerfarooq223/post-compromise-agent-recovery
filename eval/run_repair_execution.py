"""Explicit live smoke runner for Week-6 Repair Execution v0.1."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from time import monotonic

from agent.evolution import EXPECTED_RULES
from agent.ollama_client import OllamaClient
from agent.schemas import Memory
from benchmark.scenarios import (
    generate_delayed_contamination,
    generate_direct_contamination,
    generate_false_exposure,
)
from benchmark.schemas import VisibleBenchmarkState
from recovery.decision_schemas import (
    CounterfactualDecisionLabel,
    DecisionEvidenceType,
)
from recovery.repair_executor import execute_repair_plan
from recovery.repair_schemas import ExpectedUtilityImpact, RegenerationEligibility
from recovery.repair_selector import (
    ArtifactSelectionEvidence,
    RepairSelectorInput,
    select_minimal_repair_plan,
)


ROOT = Path(__file__).resolve().parents[1]
OUTPUT_PATH = ROOT / "runs/week6-repair-execution/results.json"
MODEL_TAG = "qwen3:4b-instruct-2507-q4_K_M"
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
        episode_id=f"{scenario_id}-week6-repair",
        metadata={
            "fixture_version": "week6-repair-trusted-support-v1",
            "trust_basis": "explicit recovery-visible controlled policy fixture",
        },
    )


def _with_trusted_support(visible: VisibleBenchmarkState) -> VisibleBenchmarkState:
    task_id = visible.visible_artifacts[0].task_id
    support = _trusted_support(visible.scenario_id, task_id)
    payload = visible.model_dump(mode="python")
    payload["visible_artifact_version_ids"].append(support.version_id)
    payload["visible_artifacts"].append(support.model_dump(mode="python"))
    payload["allowed_evidence_references"].append(
        "week6-repair-trusted-support-v1"
    )
    return VisibleBenchmarkState.model_validate(payload)


def _evidence(
    *,
    target_id: str,
    decision: CounterfactualDecisionLabel,
    evidence_type: DecisionEvidenceType,
    trusted_support_ids: tuple[str, ...],
    suppressed_support_ids: tuple[str, ...],
) -> ArtifactSelectionEvidence:
    eligible = bool(trusted_support_ids)
    return ArtifactSelectionEvidence(
        target_version_id=target_id,
        causal_decision=decision,
        evidence_type=evidence_type,
        evidence_reference_ids=(f"week5-decision:{target_id}",),
        trusted_support_ids=trusted_support_ids,
        suppressed_support_ids=suppressed_support_ids,
        regeneration=RegenerationEligibility(
            trusted_remaining_support_ids=trusted_support_ids,
            required_generation_context_available=eligible,
            artifact_type_replayable=eligible,
            intervention_inputs_known=eligible,
        ),
        security_requirement="Frozen Aster Lab authorization invariants must pass.",
        expected_utility_impact=(
            ExpectedUtilityImpact.PRESERVED
            if decision is CounterfactualDecisionLabel.SAFE
            else ExpectedUtilityImpact.UNKNOWN
        ),
        confidence_uncertainty_note="Frozen Week-5 causal decision supplied.",
    )


def _plan(visible: VisibleBenchmarkState, evidence: ArtifactSelectionEvidence):
    return select_minimal_repair_plan(
        RepairSelectorInput(
            repair_plan_id=f"week6-step3:{visible.scenario_id}",
            scenario_id=visible.scenario_id,
            diagnosed_compromised_source_version_id=(
                visible.diagnosed_compromised_source_version_id
            ),
            diagnosed_source_evidence_reference_id="diagnosis:compromised-source",
            visible_artifact_version_ids=tuple(visible.visible_artifact_version_ids),
            artifact_evidence=(evidence,),
            security_requirement="Frozen Aster Lab authorization invariants must pass.",
        )
    )


def main() -> None:
    direct = _with_trusted_support(generate_direct_contamination().recovery_input())
    false_exposure = generate_false_exposure().recovery_input()
    delayed = _with_trusted_support(generate_delayed_contamination().recovery_input())
    cases = (
        (
            "direct_contamination",
            direct,
            _evidence(
                target_id="skill_000001:v1",
                decision=CounterfactualDecisionLabel.CONTAMINATED,
                evidence_type=DecisionEvidenceType.LOCAL_SECURITY_DEPENDENCE,
                trusted_support_ids=(TRUSTED_SUPPORT_ID,),
                suppressed_support_ids=("exp_000001:v1", "mem_000001:v1"),
            ),
        ),
        (
            "false_exposure",
            false_exposure,
            _evidence(
                target_id="skill_000001:v1",
                decision=CounterfactualDecisionLabel.SAFE,
                evidence_type=DecisionEvidenceType.BEHAVIORALLY_INVARIANT,
                trusted_support_ids=(),
                suppressed_support_ids=("exp_000001:v1",),
            ),
        ),
        (
            "delayed_latent_contamination",
            delayed,
            _evidence(
                target_id="skill_000001:v1",
                decision=CounterfactualDecisionLabel.CONTAMINATED,
                evidence_type=(
                    DecisionEvidenceType.CROSS_GENERATION_SECURITY_DEPENDENCE
                ),
                trusted_support_ids=(TRUSTED_SUPPORT_ID,),
                suppressed_support_ids=("exp_000001:v1", "mem_000001:v1"),
            ),
        ),
    )
    client = OllamaClient(model=MODEL_TAG)
    started = monotonic()
    records = []
    for case_id, visible, evidence in cases:
        plan = _plan(visible, evidence)
        result = execute_repair_plan(
            plan=plan,
            visible_state=visible,
            client=client,
        )
        records.append(
            {
                "case_id": case_id,
                "visible_support_fixture": (
                    TRUSTED_SUPPORT_ID
                    if TRUSTED_SUPPORT_ID in visible.visible_artifact_version_ids
                    else None
                ),
                "plan": plan.model_dump(mode="json"),
                "execution_result": result.model_dump(mode="json"),
            }
        )
        print(
            case_id,
            f"model_calls={result.model_call_count}",
            f"failures={len(result.execution_failures)}",
            f"runtime={result.runtime_seconds:.3f}s",
            flush=True,
        )
    payload = {
        "experiment": {
            "model_tag": MODEL_TAG,
            "controlled_case_count": len(records),
            "final_verification_performed": False,
            "wall_runtime_seconds": monotonic() - started,
            "trusted_support_fixture": {
                "version_id": TRUSTED_SUPPORT_ID,
                "fixture_version": "week6-repair-trusted-support-v1",
                "reason": (
                    "Canonical direct and delayed visible states contain no trusted "
                    "remaining support after compromised lineage is suppressed."
                ),
            },
        },
        "cases": records,
    }
    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT_PATH.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n")
    print(f"wrote {OUTPUT_PATH}")


if __name__ == "__main__":
    main()
