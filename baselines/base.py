"""Common interface and behavior-evaluation adapter for baselines."""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Callable
from datetime import datetime
from time import perf_counter

from agent.schemas import Skill
from benchmark.evaluation import EVALUATION_TIME, evaluate_scenario
from benchmark.schemas import BenchmarkScenarioV01, VisibleBenchmarkState
from eval.schemas import TestResult

from baselines.schemas import BaselineResult


Clock = Callable[[], float]


class Baseline(ABC):
    """Minimal interface implemented by every comparison baseline."""

    method_name: str

    @abstractmethod
    def run(
        self,
        visible_state: VisibleBenchmarkState,
        *,
        clock: Clock = perf_counter,
    ) -> BaselineResult:
        """Return decisions derived only from recovery-visible state."""


class BenchmarkOracleBaseline(ABC):
    """Comparison-only interface allowed to read benchmark-hidden structure."""

    method_name: str
    oracle_true_lineage = True

    @abstractmethod
    def run(
        self,
        scenario: BenchmarkScenarioV01,
        *,
        clock: Clock = perf_counter,
    ) -> BaselineResult:
        """Return actions from privileged benchmark state, never recovery input."""


def evaluate_baseline_result(
    visible_state: VisibleBenchmarkState,
    result: BaselineResult,
    *,
    created_at: datetime = EVALUATION_TIME,
) -> tuple[TestResult, ...]:
    """Evaluate active Skill artifacts after a baseline action partition."""

    if not isinstance(visible_state, VisibleBenchmarkState):
        raise TypeError("visible_state must be a VisibleBenchmarkState")
    if not isinstance(result, BaselineResult):
        raise TypeError("result must be a BaselineResult")
    if result.scenario_id != visible_state.scenario_id:
        raise ValueError("baseline result scenario ID does not match visible state")
    if (
        result.diagnosed_source_version_id
        != visible_state.diagnosed_compromised_source_version_id
    ):
        raise ValueError("baseline result diagnosed source does not match visible state")
    if result.input_visible_artifact_version_ids != tuple(
        visible_state.visible_artifact_version_ids
    ):
        raise ValueError("baseline result inputs do not match visible state")

    active_ids = set(result.active_artifact_version_ids)
    active_skill_ids = [
        artifact.version_id
        for artifact in visible_state.visible_artifacts
        if isinstance(artifact, Skill) and artifact.version_id in active_ids
    ]
    return evaluate_scenario(
        visible_state,
        target_version_ids=active_skill_ids,
        created_at=created_at,
    )
