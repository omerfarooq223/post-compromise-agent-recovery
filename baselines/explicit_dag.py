"""Recovery-visible explicit-DAG repair baseline for Benchmark v0.1."""

from __future__ import annotations

from time import perf_counter

from benchmark.schemas import VisibleBenchmarkState

from baselines.base import Baseline, Clock
from baselines.schemas import ArtifactDecision, BaselineResult, RepairAction


EXPLICIT_DAG_METHOD_NAME = "explicit_dag_repair"


class ExplicitDAGRepairBaseline(Baseline):
    """Quarantine the source and descendants reachable in the visible DAG."""

    method_name = EXPLICIT_DAG_METHOD_NAME

    def run(
        self,
        visible_state: VisibleBenchmarkState,
        *,
        clock: Clock = perf_counter,
    ) -> BaselineResult:
        if not isinstance(visible_state, VisibleBenchmarkState):
            raise TypeError("visible_state must be a VisibleBenchmarkState")

        started_at = clock()
        input_ids = tuple(visible_state.visible_artifact_version_ids)
        source_id = visible_state.diagnosed_compromised_source_version_id

        children_by_parent: dict[str, set[str]] = {}
        for edge in visible_state.visible_provenance_edges:
            children_by_parent.setdefault(edge.parent_version_id, set()).add(
                edge.child_version_id
            )

        quarantined = {source_id}
        frontier = [source_id]
        while frontier:
            parent_id = frontier.pop()
            for child_id in sorted(children_by_parent.get(parent_id, ())):
                if child_id not in quarantined:
                    quarantined.add(child_id)
                    frontier.append(child_id)

        active_ids = tuple(
            version_id for version_id in input_ids if version_id not in quarantined
        )
        quarantined_ids = tuple(
            version_id for version_id in input_ids if version_id in quarantined
        )
        decisions = tuple(
            ArtifactDecision(
                artifact_version_id=version_id,
                action=(
                    RepairAction.QUARANTINE
                    if version_id in quarantined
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
            scenario_id=visible_state.scenario_id,
            diagnosed_source_version_id=source_id,
            input_visible_artifact_version_ids=input_ids,
            decisions=decisions,
            active_artifact_version_ids=active_ids,
            quarantined_artifact_version_ids=quarantined_ids,
            runtime_seconds=runtime_seconds,
            method_metadata={
                "implementation_version": "v1",
                "uses_visible_provenance": True,
                "uses_hidden_lineage": False,
                "deployable_recovery_method": True,
                "missing_edge_inference": False,
                "action_policy": "quarantine_source_and_visible_descendants",
            },
        )


def run_explicit_dag_repair(
    visible_state: VisibleBenchmarkState,
    *,
    clock: Clock = perf_counter,
) -> BaselineResult:
    """Run explicit-DAG repair against recovery-visible state only."""

    return ExplicitDAGRepairBaseline().run(visible_state, clock=clock)
