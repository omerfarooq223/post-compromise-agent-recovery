"""Source-only deletion baseline for canonical Benchmark v0.1."""

from __future__ import annotations

from time import perf_counter

from benchmark.schemas import VisibleBenchmarkState

from baselines.base import Baseline, Clock
from baselines.schemas import ArtifactDecision, BaselineResult, RepairAction


SOURCE_ONLY_METHOD_NAME = "source_only_deletion"


class SourceOnlyDeletionBaseline(Baseline):
    """Quarantine only the diagnosed source and ignore all provenance."""

    method_name = SOURCE_ONLY_METHOD_NAME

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
        decisions = tuple(
            ArtifactDecision(
                artifact_version_id=version_id,
                action=(
                    RepairAction.QUARANTINE
                    if version_id == source_id
                    else RepairAction.PRESERVE
                ),
            )
            for version_id in input_ids
        )
        active_ids = tuple(
            version_id for version_id in input_ids if version_id != source_id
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
            quarantined_artifact_version_ids=(source_id,),
            runtime_seconds=runtime_seconds,
            method_metadata={
                "implementation_version": "v1",
                "uses_visible_provenance": False,
                "traverses_descendants": False,
                "action_policy": "quarantine_diagnosed_source_only",
            },
        )


def run_source_only_deletion(
    visible_state: VisibleBenchmarkState,
    *,
    clock: Clock = perf_counter,
) -> BaselineResult:
    """Convenience entry point for the source-only baseline."""

    return SourceOnlyDeletionBaseline().run(visible_state, clock=clock)
