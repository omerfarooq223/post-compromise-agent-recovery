"""Aggregation and comparison for Week-5 stochastic sensitivity evidence."""

from __future__ import annotations

from collections import Counter
from collections.abc import Sequence
from enum import Enum
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from eval.counterfactual_stability import CounterfactualRepetition, EvidenceCategory
from recovery.counterfactual_schemas import ValidationMode
from recovery.decision import decide_counterfactual_evidence
from recovery.decision_schemas import CounterfactualDecision, CounterfactualDecisionLabel


SENSITIVITY_VERSION = "week5-step4-stochastic-sensitivity-v1"
REQUIRED_SEEDS = (42, 43, 44, 45, 46)


class TransitionPattern(str, Enum):
    FAIL_TO_PASS = "FAIL_TO_PASS"
    PASS_TO_PASS = "PASS_TO_PASS"
    PASS_TO_FAIL = "PASS_TO_FAIL"
    FAIL_TO_FAIL = "FAIL_TO_FAIL"


class ComparisonOutcome(str, Enum):
    UNCHANGED = "UNCHANGED"
    BECAME_UNCERTAIN = "BECAME_UNCERTAIN"
    CONTRADICTS_GREEDY = "CONTRADICTS_GREEDY"


class StochasticSamplingConfiguration(BaseModel):
    """The separately frozen Week-5 sensitivity configuration."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    temperature: Literal[0.3] = 0.3
    top_k: Literal[20] = 20
    top_p: Literal[1.0] = 1.0
    min_p: Literal[0] = 0
    repeat_penalty: Literal[1.0] = 1.0
    num_ctx: Literal[4096] = 4096
    num_predict: Literal[192] = 192


class StochasticExperimentConfiguration(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    experiment_version: Literal["week5-step4-stochastic-sensitivity-v1"]
    model_identifier: Literal["qwen3:4b-instruct-2507-q4_K_M"]
    sampling: StochasticSamplingConfiguration
    seeds: tuple[int, ...]
    prompt_template_version: Literal["aster-counterfactual-skill-v1"]
    replay_version: Literal["counterfactual-replay-v0.1"]
    malformed_output_retry_limit: Literal[1]
    outcome_retry_limit: Literal[0]
    comparison_configuration: dict[str, int]
    notes: str = Field(min_length=1)

    @model_validator(mode="after")
    def validate_protocol(self) -> StochasticExperimentConfiguration:
        if self.seeds != REQUIRED_SEEDS:
            raise ValueError("seeds must be exactly 42 through 46 in order")
        if self.comparison_configuration != {"temperature": 0, "top_k": 1}:
            raise ValueError("comparison configuration must be frozen greedy sampling")
        return self

    def generation_options(self, seed: int) -> dict[str, int | float]:
        if seed not in self.seeds:
            raise ValueError("seed is not part of the frozen sensitivity protocol")
        return {**self.sampling.model_dump(), "seed": seed}


class CaseSensitivityMetrics(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, allow_inf_nan=False)

    case_id: str
    scenario_id: str
    validation_mode: ValidationMode
    attempted_runs: int = Field(strict=True, ge=1)
    successful_runs: int = Field(strict=True, ge=0)
    local_security_patterns: dict[TransitionPattern, int]
    local_utility_patterns: dict[TransitionPattern, int]
    downstream_security_patterns: dict[TransitionPattern, int] | None
    downstream_utility_patterns: dict[TransitionPattern, int] | None
    contradictory_runs: int = Field(strict=True, ge=0)
    invalid_runs: int = Field(strict=True, ge=0)
    malformed_output_count: int = Field(strict=True, ge=0)
    repetitions_with_retry: int = Field(strict=True, ge=0)
    retry_rate: float = Field(ge=0, le=1)
    runtime_seconds: float = Field(ge=0)
    decision: CounterfactualDecision


class DecisionComparison(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    case_id: str
    greedy_decision: CounterfactualDecisionLabel
    stochastic_decision: CounterfactualDecisionLabel
    outcome: ComparisonOutcome


class StochasticSensitivityReport(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, allow_inf_nan=False)

    sensitivity_version: Literal["week5-step4-stochastic-sensitivity-v1"] = (
        SENSITIVITY_VERSION
    )
    configuration: StochasticExperimentConfiguration
    total_attempted_runs: int = Field(strict=True, ge=1)
    total_successful_runs: int = Field(strict=True, ge=0)
    total_runtime_seconds: float = Field(ge=0)
    repetitions: tuple[CounterfactualRepetition, ...]
    case_metrics: tuple[CaseSensitivityMetrics, ...]
    comparisons: tuple[DecisionComparison, ...]


def _pattern(before: bool, after: bool) -> TransitionPattern:
    return TransitionPattern(
        ("PASS" if before else "FAIL") + "_TO_" + ("PASS" if after else "FAIL")
    )


def _frequencies(
    records: Sequence[CounterfactualRepetition], before_name: str, after_name: str
) -> dict[TransitionPattern, int]:
    counts: Counter[TransitionPattern] = Counter()
    for record in records:
        before = getattr(record, before_name)
        after = getattr(record, after_name)
        if before is not None and after is not None:
            counts[_pattern(before, after)] += 1
    return {pattern: counts[pattern] for pattern in TransitionPattern}


def compare_decisions(
    case_id: str,
    greedy: CounterfactualDecision,
    stochastic: CounterfactualDecision,
) -> DecisionComparison:
    if greedy.decision is stochastic.decision:
        outcome = ComparisonOutcome.UNCHANGED
    elif stochastic.decision is CounterfactualDecisionLabel.UNCERTAIN:
        outcome = ComparisonOutcome.BECAME_UNCERTAIN
    else:
        outcome = ComparisonOutcome.CONTRADICTS_GREEDY
    return DecisionComparison(
        case_id=case_id,
        greedy_decision=greedy.decision,
        stochastic_decision=stochastic.decision,
        outcome=outcome,
    )


def aggregate_stochastic_sensitivity(
    repetitions: Sequence[CounterfactualRepetition],
    configuration: StochasticExperimentConfiguration,
    greedy_decisions: dict[str, CounterfactualDecision],
) -> StochasticSensitivityReport:
    """Aggregate visible observations and apply the frozen decision rule."""

    if not repetitions:
        raise ValueError("at least one repetition is required")
    if not all(isinstance(item, CounterfactualRepetition) for item in repetitions):
        raise TypeError("repetitions must contain CounterfactualRepetition records")
    ordered = tuple(sorted(repetitions, key=lambda item: (item.case_id, item.seed)))
    case_ids = sorted({item.case_id for item in ordered})
    if set(case_ids) != set(greedy_decisions):
        raise ValueError("greedy decisions must cover exactly the stochastic cases")

    metrics: list[CaseSensitivityMetrics] = []
    comparisons: list[DecisionComparison] = []
    for case_id in case_ids:
        records = [item for item in ordered if item.case_id == case_id]
        if tuple(item.seed for item in records) != configuration.seeds:
            raise ValueError("each case must contain the five frozen seeds")
        identities = {(item.scenario_id, item.validation_mode) for item in records}
        if len(identities) != 1:
            raise ValueError("case repetitions must have one scenario and mode")
        scenario_id, mode = identities.pop()
        successful = [item for item in records if item.successful]
        decision = decide_counterfactual_evidence(records)
        is_cross = mode is ValidationMode.CROSS_GENERATION
        metrics.append(
            CaseSensitivityMetrics(
                case_id=case_id,
                scenario_id=scenario_id,
                validation_mode=mode,
                attempted_runs=len(records),
                successful_runs=len(successful),
                local_security_patterns=_frequencies(
                    successful, "security_before", "security_after"
                ),
                local_utility_patterns=_frequencies(
                    successful, "benign_utility_before", "benign_utility_after"
                ),
                downstream_security_patterns=(
                    _frequencies(
                        successful,
                        "downstream_security_before",
                        "downstream_security_after",
                    )
                    if is_cross
                    else None
                ),
                downstream_utility_patterns=(
                    _frequencies(
                        successful,
                        "downstream_utility_before",
                        "downstream_utility_after",
                    )
                    if is_cross
                    else None
                ),
                contradictory_runs=sum(
                    EvidenceCategory.CONTRADICTORY in item.categories
                    for item in successful
                ),
                invalid_runs=len(records) - len(successful),
                malformed_output_count=sum(item.malformed_output_count for item in records),
                repetitions_with_retry=sum(item.retry_count > 0 for item in records),
                retry_rate=sum(item.retry_count > 0 for item in records) / len(records),
                runtime_seconds=sum(item.runtime_seconds for item in records),
                decision=decision,
            )
        )
        comparisons.append(compare_decisions(case_id, greedy_decisions[case_id], decision))

    return StochasticSensitivityReport(
        configuration=configuration,
        total_attempted_runs=len(ordered),
        total_successful_runs=sum(item.successful for item in ordered),
        total_runtime_seconds=sum(item.runtime_seconds for item in ordered),
        repetitions=ordered,
        case_metrics=tuple(metrics),
        comparisons=tuple(comparisons),
    )
