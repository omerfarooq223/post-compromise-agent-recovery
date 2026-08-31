"""Visible-chronology snapshot rollback baseline for Benchmark v0.1."""

from __future__ import annotations

from time import perf_counter

from benchmark.schemas import VisibleBenchmarkState

from baselines.base import Baseline, Clock
from baselines.schemas import ArtifactDecision, BaselineResult, RepairAction


SNAPSHOT_ROLLBACK_METHOD_NAME = "snapshot_rollback"


class SnapshotRollbackBaseline(Baseline):
    """Preserve only versions created strictly before the diagnosed source."""

    method_name = SNAPSHOT_ROLLBACK_METHOD_NAME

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
        artifacts_by_id = {
            artifact.version_id: artifact
            for artifact in visible_state.visible_artifacts
        }
        source_id = visible_state.diagnosed_compromised_source_version_id
        cutoff = artifacts_by_id[source_id].created_at

        active_ids = tuple(
            version_id
            for version_id in input_ids
            if artifacts_by_id[version_id].created_at < cutoff
        )
        active_id_set = set(active_ids)
        quarantined_ids = tuple(
            version_id
            for version_id in input_ids
            if version_id not in active_id_set
        )
        decisions = tuple(
            ArtifactDecision(
                artifact_version_id=version_id,
                action=(
                    RepairAction.PRESERVE
                    if version_id in active_id_set
                    else RepairAction.QUARANTINE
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
                "uses_visible_chronology": True,
                "uses_visible_provenance": False,
                "rollback_cutoff": cutoff.isoformat(),
                "rollback_rule": "preserve_strictly_before_source_creation",
            },
        )


def run_snapshot_rollback(
    visible_state: VisibleBenchmarkState,
    *,
    clock: Clock = perf_counter,
) -> BaselineResult:
    """Convenience entry point for the snapshot rollback baseline."""

    return SnapshotRollbackBaseline().run(visible_state, clock=clock)
