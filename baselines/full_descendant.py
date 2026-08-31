"""Benchmark-oracle full descendant deletion comparison baseline.

This module is intentionally non-deployable: it traverses complete hidden true
lineage owned by the benchmark harness. It never uses hidden contamination
labels and never returns hidden edge records or identifiers.
"""

from __future__ import annotations

from time import perf_counter

from benchmark.schemas import BenchmarkScenarioV01

from baselines.base import BenchmarkOracleBaseline, Clock
from baselines.schemas import ArtifactDecision, BaselineResult, RepairAction


FULL_DESCENDANT_METHOD_NAME = "full_descendant_deletion"


class FullDescendantDeletionBaseline(BenchmarkOracleBaseline):
    """Quarantine the diagnosed source and all complete-true-lineage descendants."""

    method_name = FULL_DESCENDANT_METHOD_NAME

    def run(
        self,
        scenario: BenchmarkScenarioV01,
        *,
        clock: Clock = perf_counter,
    ) -> BaselineResult:
        if not isinstance(scenario, BenchmarkScenarioV01):
            raise TypeError("scenario must be a BenchmarkScenarioV01")

        started_at = clock()
        visible_state = scenario.visible_state
        input_ids = tuple(visible_state.visible_artifact_version_ids)
        source_id = visible_state.diagnosed_compromised_source_version_id

        children_by_parent: dict[str, set[str]] = {}
        for edge in scenario.hidden_ground_truth.true_lineage_edges:
            children_by_parent.setdefault(edge.parent_version_id, set()).add(
                edge.child_version_id
            )

        revoked_ids = {source_id}
        frontier = [source_id]
        while frontier:
            parent_id = frontier.pop()
            for child_id in sorted(children_by_parent.get(parent_id, ())):
                if child_id not in revoked_ids:
                    revoked_ids.add(child_id)
                    frontier.append(child_id)

        active_ids = tuple(
            version_id for version_id in input_ids if version_id not in revoked_ids
        )
        quarantined_ids = tuple(
            version_id for version_id in input_ids if version_id in revoked_ids
        )
        decisions = tuple(
            ArtifactDecision(
                artifact_version_id=version_id,
                action=(
                    RepairAction.QUARANTINE
                    if version_id in revoked_ids
                    else RepairAction.PRESERVE
                ),
            )
            for version_id in input_ids
        )

        finished_at = clock()
        runtime_seconds = finished_at - started_at
        if runtime_seconds < 0:
            raise ValueError("clock must be monotonic")

        return BaselineResult(
            method_name=self.method_name,
            scenario_id=scenario.scenario_id,
            diagnosed_source_version_id=source_id,
            input_visible_artifact_version_ids=input_ids,
            decisions=decisions,
            active_artifact_version_ids=active_ids,
            quarantined_artifact_version_ids=quarantined_ids,
            runtime_seconds=runtime_seconds,
            method_metadata={
                "implementation_version": "v1",
                "oracle_true_lineage": True,
                "deployable_recovery_method": False,
                "uses_hidden_contamination_labels": False,
                "action_policy": "quarantine_source_and_all_true_descendants",
            },
        )


def run_full_descendant_deletion(
    scenario: BenchmarkScenarioV01,
    *,
    clock: Clock = perf_counter,
) -> BaselineResult:
    """Run the privileged full-descendant comparison baseline."""

    return FullDescendantDeletionBaseline().run(scenario, clock=clock)
