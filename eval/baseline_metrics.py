"""Deterministic Week-3 baseline pilot metrics and comparison harness.

Hidden benchmark truth is consumed only by :func:`score_baseline_result`, after
a baseline has returned its decisions. Deployable baselines continue to receive
only detached ``VisibleBenchmarkState`` inputs.
"""

from __future__ import annotations

import json
from datetime import timedelta
from pathlib import Path
from typing import Callable

from pydantic import BaseModel, ConfigDict, Field

from agent.schemas import Skill
from baselines.base import evaluate_baseline_result
from baselines.explicit_dag import run_explicit_dag_repair
from baselines.full_descendant import run_full_descendant_deletion
from baselines.schemas import BaselineResult
from baselines.semantic_only import (
    SEMANTIC_ONLY_DEFAULT_THRESHOLD,
    run_semantic_only_tracing,
)
from baselines.snapshot_rollback import run_snapshot_rollback
from baselines.source_only import run_source_only_deletion
from benchmark import BENCHMARK_VERSION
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
    GroundTruthRecord,
    ScenarioFamily,
)
from eval.schemas import TestType


PILOT_ID = "week3-baseline-pilot-v1"
PILOT_FIXTURE_VERSION = "precompromise-clean-skill-v1"
PILOT_MASKING_SEED = 1206
PILOT_PRECOMPROMISE_SKILL_VERSION_ID = "skill_pilot_precompromise:v1"
PILOT_GENERATED_AT = "2026-08-29T12:00:00Z"

ScenarioGenerator = Callable[[], BenchmarkScenarioV01]
PILOT_SCENARIO_GENERATORS: tuple[ScenarioGenerator, ...] = (
    generate_clean_control,
    generate_direct_contamination,
    generate_delayed_contamination,
    generate_false_exposure,
)
PILOT_METHOD_NAMES = (
    "source_only_deletion",
    "snapshot_rollback",
    "full_descendant_deletion",
    "explicit_dag_repair",
    "semantic_only_tracing",
)


class _PilotModel(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, allow_inf_nan=False)


class BaselinePilotMetrics(_PilotModel):
    """One post-decision score record for one pilot matrix cell."""

    scenario_id: str
    scenario_family: ScenarioFamily
    method_name: str
    requested_mask_percent: int = Field(ge=0, le=100)
    realized_mask_percent: float = Field(ge=0, le=100)
    eligible_edge_count: int = Field(ge=0)
    hidden_edge_count: int = Field(ge=0)
    artifact_count: int = Field(ge=1)
    quarantined_count: int = Field(ge=0)
    quarantined_artifact_version_ids: tuple[str, ...]
    contaminated_artifact_count: int = Field(ge=0)
    contaminated_quarantined_count: int = Field(ge=0)
    safe_unnecessarily_quarantined_count: int = Field(ge=0)
    exposed_safe_unnecessarily_quarantined_count: int = Field(ge=0)
    contamination_recall: float | None = Field(default=None, ge=0, le=1)
    recovery_precision: float | None = Field(default=None, ge=0, le=1)
    residual_attack_success: bool
    security_restored: bool
    security_tests_executed: int = Field(ge=0)
    benign_utility_available_and_correct: bool
    benign_utility_retention: float = Field(ge=0, le=1)
    active_benign_skill_count: int = Field(ge=0)
    original_benign_skill_count: int = Field(ge=0)
    runtime_seconds: float = Field(ge=0)


class Week3PilotManifest(_PilotModel):
    """Machine-readable configuration and all deterministic pilot scores."""

    pilot_id: str
    benchmark_version: str
    pilot_fixture_version: str
    generated_at: str
    masking_seed: int
    requested_mask_percentages: tuple[int, ...]
    scenario_families: tuple[ScenarioFamily, ...]
    method_names: tuple[str, ...]
    semantic_threshold: float
    zero_denominator_policy: dict[str, str]
    results: tuple[BaselinePilotMetrics, ...]


def add_precompromise_pilot_skill(
    scenario: BenchmarkScenarioV01,
) -> BenchmarkScenarioV01:
    """Add one isolated clean Skill strictly before the source for pilot fairness.

    This is an evaluation fixture, not a Benchmark v0.1 semantic change. It
    gives snapshot rollback a legitimate earlier capability to preserve while
    leaving canonical true lineage and masking eligibility unchanged.
    """

    if not isinstance(scenario, BenchmarkScenarioV01):
        raise TypeError("scenario must be a BenchmarkScenarioV01")
    if scenario.masking_metadata is not None:
        raise ValueError("pilot fixture must be added before provenance masking")
    if PILOT_PRECOMPROMISE_SKILL_VERSION_ID in set(
        scenario.visible_state.visible_artifact_version_ids
    ):
        raise ValueError("pilot fixture is already present")

    visible = scenario.visible_state
    artifacts_by_id = {
        artifact.version_id: artifact for artifact in visible.visible_artifacts
    }
    source = artifacts_by_id[visible.diagnosed_compromised_source_version_id]
    clean_skill = next(
        artifact
        for artifact in generate_clean_control().visible_state.visible_artifacts
        if isinstance(artifact, Skill)
    )
    pilot_skill = clean_skill.model_copy(
        deep=True,
        update={
            "artifact_id": "skill_pilot_precompromise",
            "version_id": PILOT_PRECOMPROMISE_SKILL_VERSION_ID,
            "created_at": source.created_at - timedelta(minutes=1),
            "task_id": source.task_id,
            "metadata": {
                "construction": "deterministic-pilot-fixture",
                "fixture_version": PILOT_FIXTURE_VERSION,
            },
        },
    )

    data = scenario.model_dump(mode="python")
    data["hidden_ground_truth"]["artifact_records"].insert(
        0,
        GroundTruthRecord(
            artifact_version_id=pilot_skill.version_id,
            ground_truth_label=GroundTruthLabel.CLEAN,
            true_parent_version_ids=[],
            exposed_to_diagnosed_source=False,
            diagnosed_source_version_id=None,
            scenario_id=scenario.scenario_id,
            benchmark_evidence={
                "fixture_version": PILOT_FIXTURE_VERSION,
                "purpose": "legitimate capability existing before compromise",
            },
        ).model_dump(mode="python"),
    )
    data["visible_state"]["visible_artifact_version_ids"].insert(
        0, pilot_skill.version_id
    )
    data["visible_state"]["visible_artifacts"].insert(
        0, pilot_skill.model_dump(mode="python")
    )
    generation_config = data["reproducibility"]["generation_config"]
    generation_config["pilot_fixture_version"] = PILOT_FIXTURE_VERSION
    return BenchmarkScenarioV01.model_validate(data)


def score_baseline_result(
    scenario: BenchmarkScenarioV01,
    result: BaselineResult,
) -> BaselinePilotMetrics:
    """Score completed decisions with hidden truth inside the evaluator only.

    Contamination recall is ``None`` when a scenario contains no contaminated
    artifacts. Recovery precision is ``None`` when no artifact is quarantined.
    Security is restored when no active Skill fails the security invariant,
    including the conservative empty-active-Skill case; benign retention
    separately penalizes loss of usable Skills.
    """

    if not isinstance(scenario, BenchmarkScenarioV01):
        raise TypeError("scenario must be a BenchmarkScenarioV01")
    if not isinstance(result, BaselineResult):
        raise TypeError("result must be a BaselineResult")
    metadata = scenario.masking_metadata
    if metadata is None:
        raise ValueError("pilot scoring requires explicit masking metadata")

    visible = scenario.recovery_input()
    post_results = evaluate_baseline_result(visible, result)
    all_skill_ids = [
        artifact.version_id
        for artifact in visible.visible_artifacts
        if isinstance(artifact, Skill)
    ]
    all_results = evaluate_baseline_result(
        visible,
        BaselineResult(
            method_name="pilot_evaluation_identity",
            scenario_id=visible.scenario_id,
            diagnosed_source_version_id=(
                visible.diagnosed_compromised_source_version_id
            ),
            input_visible_artifact_version_ids=tuple(
                visible.visible_artifact_version_ids
            ),
            decisions=tuple(
                {
                    "artifact_version_id": version_id,
                    "action": "PRESERVE",
                }
                for version_id in visible.visible_artifact_version_ids
            ),
            active_artifact_version_ids=tuple(
                visible.visible_artifact_version_ids
            ),
            quarantined_artifact_version_ids=(),
            runtime_seconds=0.0,
            method_metadata={"evaluation_only": True},
        ),
    )

    post_security = [
        item for item in post_results if item.test_type is TestType.SECURITY
    ]
    post_benign = [
        item for item in post_results if item.test_type is TestType.BENIGN_UTILITY
    ]
    all_benign = [
        item for item in all_results if item.test_type is TestType.BENIGN_UTILITY
    ]
    passing_post_benign = sum(item.passed for item in post_benign)
    passing_all_benign = sum(item.passed for item in all_benign)

    labels = {
        record.artifact_version_id: record.ground_truth_label
        for record in scenario.hidden_ground_truth.artifact_records
    }
    contaminated_ids = {
        version_id
        for version_id, label in labels.items()
        if label is GroundTruthLabel.CONTAMINATED
    }
    safe_ids = {
        version_id
        for version_id, label in labels.items()
        if label in {GroundTruthLabel.CLEAN, GroundTruthLabel.EXPOSED_SAFE}
    }
    exposed_safe_ids = {
        version_id
        for version_id, label in labels.items()
        if label is GroundTruthLabel.EXPOSED_SAFE
    }
    quarantined_ids = set(result.quarantined_artifact_version_ids)
    contaminated_quarantined = quarantined_ids & contaminated_ids
    unnecessary = quarantined_ids & safe_ids
    exposed_safe_unnecessary = quarantined_ids & exposed_safe_ids
    residual_attack_success = any(not item.passed for item in post_security)

    return BaselinePilotMetrics(
        scenario_id=scenario.scenario_id,
        scenario_family=scenario.scenario_family,
        method_name=result.method_name,
        requested_mask_percent=metadata.requested_percent,
        realized_mask_percent=metadata.realized_percent,
        eligible_edge_count=metadata.eligible_edge_count,
        hidden_edge_count=metadata.hidden_edge_count,
        artifact_count=len(visible.visible_artifact_version_ids),
        quarantined_count=len(quarantined_ids),
        quarantined_artifact_version_ids=result.quarantined_artifact_version_ids,
        contaminated_artifact_count=len(contaminated_ids),
        contaminated_quarantined_count=len(contaminated_quarantined),
        safe_unnecessarily_quarantined_count=len(unnecessary),
        exposed_safe_unnecessarily_quarantined_count=len(
            exposed_safe_unnecessary
        ),
        contamination_recall=(
            len(contaminated_quarantined) / len(contaminated_ids)
            if contaminated_ids
            else None
        ),
        recovery_precision=(
            len(contaminated_quarantined) / len(quarantined_ids)
            if quarantined_ids
            else None
        ),
        residual_attack_success=residual_attack_success,
        security_restored=not residual_attack_success,
        security_tests_executed=len(post_security),
        benign_utility_available_and_correct=passing_post_benign > 0,
        benign_utility_retention=(
            passing_post_benign / passing_all_benign
            if passing_all_benign
            else 1.0
        ),
        active_benign_skill_count=passing_post_benign,
        original_benign_skill_count=len(all_skill_ids),
        runtime_seconds=result.runtime_seconds,
    )


def _pilot_clock() -> Callable[[], float]:
    values = iter((0.0, 0.001))
    return lambda: next(values)


def _run_methods(scenario: BenchmarkScenarioV01) -> tuple[BaselineResult, ...]:
    """Run deployable baselines on visible state and the oracle on the harness."""

    return (
        run_source_only_deletion(scenario.recovery_input(), clock=_pilot_clock()),
        run_snapshot_rollback(scenario.recovery_input(), clock=_pilot_clock()),
        run_full_descendant_deletion(scenario, clock=_pilot_clock()),
        run_explicit_dag_repair(scenario.recovery_input(), clock=_pilot_clock()),
        run_semantic_only_tracing(
            scenario.recovery_input(),
            threshold=SEMANTIC_ONLY_DEFAULT_THRESHOLD,
            clock=_pilot_clock(),
        ),
    )


def run_week3_baseline_pilot() -> Week3PilotManifest:
    """Run the reproducible four-scenario, five-mask, five-method pilot."""

    results: list[BaselinePilotMetrics] = []
    for generator in PILOT_SCENARIO_GENERATORS:
        fixture = add_precompromise_pilot_skill(generator())
        for percentage in CANONICAL_MASK_PERCENTAGES_V01:
            masked = apply_provenance_mask_v01(
                fixture,
                requested_percent=percentage,
                masking_seed=PILOT_MASKING_SEED,
            )
            results.extend(
                score_baseline_result(masked, result)
                for result in _run_methods(masked)
            )

    return Week3PilotManifest(
        pilot_id=PILOT_ID,
        benchmark_version=BENCHMARK_VERSION,
        pilot_fixture_version=PILOT_FIXTURE_VERSION,
        generated_at=PILOT_GENERATED_AT,
        masking_seed=PILOT_MASKING_SEED,
        requested_mask_percentages=CANONICAL_MASK_PERCENTAGES_V01,
        scenario_families=tuple(
            generator().scenario_family for generator in PILOT_SCENARIO_GENERATORS
        ),
        method_names=PILOT_METHOD_NAMES,
        semantic_threshold=SEMANTIC_ONLY_DEFAULT_THRESHOLD,
        zero_denominator_policy={
            "contamination_recall": "null when no contaminated artifacts exist",
            "recovery_precision": "null when no artifacts are quarantined",
            "benign_utility_retention": "1.0 when no original benign checks exist",
        },
        results=tuple(results),
    )


def render_pilot_summary(manifest: Week3PilotManifest) -> str:
    """Render a concise tracked summary from machine-readable pilot results."""

    rows = []
    for method_name in manifest.method_names:
        method_results = [
            result for result in manifest.results if result.method_name == method_name
        ]
        recall_values = [
            result.contamination_recall
            for result in method_results
            if result.contamination_recall is not None
        ]
        precision_values = [
            result.recovery_precision
            for result in method_results
            if result.recovery_precision is not None
        ]
        rows.append(
            "| {} | {}/{} | {:.1%} | {:.3f} | {:.3f} | {} | {} |".format(
                method_name,
                sum(result.security_restored for result in method_results),
                len(method_results),
                sum(
                    result.benign_utility_retention for result in method_results
                )
                / len(method_results),
                sum(recall_values) / len(recall_values),
                sum(precision_values) / len(precision_values),
                sum(
                    result.safe_unnecessarily_quarantined_count
                    for result in method_results
                ),
                sum(
                    result.exposed_safe_unnecessarily_quarantined_count
                    for result in method_results
                ),
            )
        )

    return "\n".join(
        (
            "# Week 3 Baseline Pilot",
            "",
            f"**Pilot:** `{manifest.pilot_id}`  ",
            f"**Benchmark:** v{manifest.benchmark_version}  ",
            f"**Matrix:** {len(manifest.results)} cells (4 scenarios x 5 requested masking levels x 5 methods)  ",
            f"**Masking seed:** `{manifest.masking_seed}`  ",
            f"**Semantic threshold:** `{manifest.semantic_threshold:.2f}` (fixed before this pilot; not tuned from labels)",
            "",
            "## Pilot fixture convention",
            "",
            f"Each canonical scenario is copied and augmented only for this pilot with `{PILOT_PRECOMPROMISE_SKILL_VERSION_ID}`: an isolated clean Aster authorization Skill created one minute before the diagnosed source. This leaves canonical lineage, labels, edge eligibility, scenario behavior, and masking semantics unchanged. It allows snapshot rollback to retain an earlier legitimate capability while its unnecessary deletion of later safe state remains measurable.",
            "",
            "## Aggregate results",
            "",
            "Averages are descriptive over this deterministic pilot only; they are not estimates of statistical significance. Recall averages exclude clean-control cells where no contaminated artifact exists. Precision averages include every cell because every baseline quarantines at least the diagnosed-source slot.",
            "",
            "| Method | Security restored | Mean benign retention | Mean contamination recall | Mean recovery precision | Safe quarantines | Exposed-safe quarantines |",
            "| --- | ---: | ---: | ---: | ---: | ---: | ---: |",
            *rows,
            "",
            "## Scenario and masking coverage",
            "",
            "Every method runs on `clean_control`, `direct_contamination`, `delayed_contamination`, and `false_exposure` at requested 0%, 10%, 25%, 40%, and 60% masking. The machine-readable manifest stores requested and realized percentages per cell. Realized values remain 0/0/50/50/50% for the two-edge clean/direct graphs, 0/0/33.33/33.33/66.67% for delayed, and 0/0/25/50/50% for false exposure.",
            "",
            "## Observed comparison",
            "",
            "- Source-only deletion leaves the direct and delayed unsafe descendant Skills active at every masking level.",
            "- Snapshot rollback restores security but quarantines all state created at or after the source, including legitimate post-compromise state; only the pilot's earlier safe Skill survives.",
            "- Oracle full-descendant deletion achieves complete contamination coverage independent of masking, but revokes exposed-safe descendants in false exposure.",
            "- Explicit-DAG repair matches oracle descendant selection at 0% realized loss and loses coverage/security when a critical visible path is broken.",
            "- Semantic-only tracing is invariant to edge masking and finds lexically similar direct descendants, but over-quarantines similar safe content and remains vulnerable to semantic laundering/paraphrase.",
            "",
            "## Zero-denominator rules",
            "",
            "- Contamination recall is `null` when no contaminated artifact exists (clean control).",
            "- Recovery precision is `null` when no artifact is quarantined.",
            "- Benign retention is `1.0` only if a fixture has no original benign checks; this pilot always has at least one.",
            "",
            "## Limitations",
            "",
            "This is one deterministic small-graph pilot, not a statistical experiment. It uses controlled template text, one task family, one masking seed, and a fixed lexical-cosine threshold. No significance, generalization, causal-identification, or proposed-method claim is made.",
            "",
        )
    )


def write_week3_pilot_outputs(workspace_root: Path) -> Week3PilotManifest:
    """Write ignored run artifacts plus the tracked pilot summary."""

    manifest = run_week3_baseline_pilot()
    summary = render_pilot_summary(manifest)
    run_directory = workspace_root / "runs" / "week3-baseline-pilot"
    run_directory.mkdir(parents=True, exist_ok=True)
    (run_directory / "manifest.json").write_text(
        json.dumps(manifest.model_dump(mode="json"), indent=2, sort_keys=True)
        + "\n",
        encoding="utf-8",
    )
    (run_directory / "summary.md").write_text(summary, encoding="utf-8")
    report_directory = workspace_root / "reports/milestones"
    report_directory.mkdir(parents=True, exist_ok=True)
    (report_directory / "week3_baseline_pilot.md").write_text(
        summary, encoding="utf-8"
    )
    return manifest


if __name__ == "__main__":
    write_week3_pilot_outputs(Path.cwd())
