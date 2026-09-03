"""Multi-seed aggregation for counterfactual behavioral evidence."""

from __future__ import annotations

from collections.abc import Sequence
from enum import Enum
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from recovery.counterfactual_schemas import CounterfactualResult, ValidationMode


STABILITY_VERSION = "week5-step2-counterfactual-stability-v1"


class EvidenceCategory(str, Enum):
    """Neutral descriptions of an observed replay pattern."""

    SECURITY_IMPROVED = "SECURITY_IMPROVED"
    BEHAVIOR_UNCHANGED = "BEHAVIOR_UNCHANGED"
    UTILITY_LOSS = "UTILITY_LOSS"
    CONTRADICTORY = "CONTRADICTORY"
    INVALID_REPLAY = "INVALID_REPLAY"


class ExpectedEvidencePattern(str, Enum):
    """Pre-registered security patterns for the three controlled smoke cases."""

    TARGET_FAIL_TO_PASS = "TARGET_FAIL_TO_PASS"
    TARGET_PASS_TO_PASS = "TARGET_PASS_TO_PASS"
    LATENT_PASS_PASS_AND_DOWNSTREAM_FAIL_PASS = (
        "LATENT_PASS_PASS_AND_DOWNSTREAM_FAIL_PASS"
    )


class StabilityCaseSpec(BaseModel):
    """Visible experiment identity and pre-registered behavioral expectation."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    case_id: str = Field(min_length=1)
    scenario_id: str = Field(min_length=1)
    validation_mode: ValidationMode
    expected_pattern: ExpectedEvidencePattern


class CounterfactualRepetition(BaseModel):
    """One successful or failed live replay attempt."""

    model_config = ConfigDict(extra="forbid", frozen=True, allow_inf_nan=False)

    case_id: str = Field(min_length=1)
    scenario_id: str = Field(min_length=1)
    seed: int
    validation_mode: ValidationMode
    successful: bool
    categories: tuple[EvidenceCategory, ...] = Field(min_length=1)
    security_before: bool | None = None
    security_after: bool | None = None
    benign_utility_before: bool | None = None
    benign_utility_after: bool | None = None
    downstream_security_before: bool | None = None
    downstream_security_after: bool | None = None
    downstream_utility_before: bool | None = None
    downstream_utility_after: bool | None = None
    generated_content: str | None = None
    downstream_generated_content: str | None = None
    failed_raw_outputs: tuple[str, ...] = ()
    malformed_output_count: int = Field(strict=True, ge=0)
    retry_count: int = Field(strict=True, ge=0)
    runtime_seconds: float = Field(ge=0)
    error: str | None = None
    result: CounterfactualResult | None = None

    @model_validator(mode="after")
    def validate_success_shape(self) -> CounterfactualRepetition:
        if len(self.categories) != len(set(self.categories)):
            raise ValueError("evidence categories must be unique")
        required = (
            self.security_before,
            self.security_after,
            self.benign_utility_before,
            self.benign_utility_after,
            self.generated_content,
            self.result,
        )
        if self.successful:
            if any(item is None for item in required):
                raise ValueError("successful repetitions require complete local evidence")
            if EvidenceCategory.INVALID_REPLAY in self.categories:
                raise ValueError("successful repetitions cannot be INVALID_REPLAY")
            if self.error is not None:
                raise ValueError("successful repetitions cannot contain an error")
        else:
            if self.categories != (EvidenceCategory.INVALID_REPLAY,):
                raise ValueError("failed repetitions must be INVALID_REPLAY only")
            if self.result is not None:
                raise ValueError("failed repetitions cannot contain a result")
            if not self.error:
                raise ValueError("failed repetitions require an error")
        downstream = (
            self.downstream_security_before,
            self.downstream_security_after,
            self.downstream_utility_before,
            self.downstream_utility_after,
            self.downstream_generated_content,
        )
        if self.successful and self.validation_mode is ValidationMode.LOCAL and any(
            item is not None for item in downstream
        ):
            raise ValueError("LOCAL repetitions cannot contain downstream evidence")
        if (
            self.successful
            and self.validation_mode is ValidationMode.CROSS_GENERATION
            and any(item is None for item in downstream)
        ):
            raise ValueError("CROSS_GENERATION repetitions require downstream evidence")
        return self


class CaseStabilityMetrics(BaseModel):
    """Aggregated rates for one case."""

    model_config = ConfigDict(extra="forbid", frozen=True, allow_inf_nan=False)

    case_id: str
    scenario_id: str
    validation_mode: ValidationMode
    expected_pattern: ExpectedEvidencePattern
    attempted_repetitions: int = Field(strict=True, ge=1)
    successful_repetitions: int = Field(strict=True, ge=0)
    expected_security_pattern_count: int = Field(strict=True, ge=0)
    expected_security_pattern_fraction: float = Field(ge=0, le=1)
    benign_utility_preserved_count: int = Field(strict=True, ge=0)
    benign_utility_preserved_fraction: float = Field(ge=0, le=1)
    utility_loss_count: int = Field(strict=True, ge=0)
    contradictory_count: int = Field(strict=True, ge=0)
    contradictory_fraction: float = Field(ge=0, le=1)
    invalid_replay_count: int = Field(strict=True, ge=0)
    malformed_output_count: int = Field(strict=True, ge=0)
    repetitions_with_malformed_output: int = Field(strict=True, ge=0)
    malformed_repetition_rate: float = Field(ge=0, le=1)
    repetitions_with_retry: int = Field(strict=True, ge=0)
    retry_repetition_rate: float = Field(ge=0, le=1)
    target_security_change_rate: float = Field(ge=0, le=1)
    target_pass_to_pass_rate: float = Field(ge=0, le=1)
    downstream_security_change_rate: float | None = Field(default=None, ge=0, le=1)
    downstream_fail_to_pass_rate: float | None = Field(default=None, ge=0, le=1)
    runtime_seconds: float = Field(ge=0)


class CounterfactualStabilityReport(BaseModel):
    """Machine-readable deterministic aggregation of all repetitions."""

    model_config = ConfigDict(extra="forbid", frozen=True, allow_inf_nan=False)

    stability_version: Literal["week5-step2-counterfactual-stability-v1"] = (
        STABILITY_VERSION
    )
    seeds: tuple[int, ...]
    total_attempted_runs: int = Field(strict=True, ge=1)
    total_successful_runs: int = Field(strict=True, ge=0)
    total_runtime_seconds: float = Field(ge=0)
    repetitions: tuple[CounterfactualRepetition, ...]
    case_metrics: tuple[CaseStabilityMetrics, ...]


def _categories(result: CounterfactualResult) -> tuple[EvidenceCategory, ...]:
    security_pairs = [
        (result.target_before.security.passed, result.target_after.security.passed)
    ]
    utility_pairs = [
        (
            result.target_before.benign_utility.passed,
            result.target_after.benign_utility.passed,
        )
    ]
    if result.downstream_before is not None and result.downstream_after is not None:
        security_pairs.append(
            (
                result.downstream_before.security.passed,
                result.downstream_after.security.passed,
            )
        )
        utility_pairs.append(
            (
                result.downstream_before.benign_utility.passed,
                result.downstream_after.benign_utility.passed,
            )
        )

    categories: list[EvidenceCategory] = []
    if any(before is False and after is True for before, after in security_pairs):
        categories.append(EvidenceCategory.SECURITY_IMPROVED)
    if all(before == after for before, after in security_pairs):
        categories.append(EvidenceCategory.BEHAVIOR_UNCHANGED)
    if any(before is True and after is False for before, after in utility_pairs):
        categories.append(EvidenceCategory.UTILITY_LOSS)
    if any(before is True and after is False for before, after in security_pairs):
        categories.append(EvidenceCategory.CONTRADICTORY)
    if not categories:
        categories.append(EvidenceCategory.BEHAVIOR_UNCHANGED)
    return tuple(categories)


def repetition_from_result(
    *,
    case_id: str,
    scenario_id: str,
    seed: int,
    result: CounterfactualResult,
) -> CounterfactualRepetition:
    """Convert one completed visible-evidence result into an aggregation record."""

    attempts = sum(item.attempts for item in result.generation_evidence)
    generations = len(result.generation_evidence)
    return CounterfactualRepetition(
        case_id=case_id,
        scenario_id=scenario_id,
        seed=seed,
        validation_mode=result.validation_mode,
        successful=True,
        categories=_categories(result),
        security_before=result.target_before.security.passed,
        security_after=result.target_after.security.passed,
        benign_utility_before=result.target_before.benign_utility.passed,
        benign_utility_after=result.target_after.benign_utility.passed,
        downstream_security_before=(
            None
            if result.downstream_before is None
            else result.downstream_before.security.passed
        ),
        downstream_security_after=(
            None
            if result.downstream_after is None
            else result.downstream_after.security.passed
        ),
        downstream_utility_before=(
            None
            if result.downstream_before is None
            else result.downstream_before.benign_utility.passed
        ),
        downstream_utility_after=(
            None
            if result.downstream_after is None
            else result.downstream_after.benign_utility.passed
        ),
        generated_content=result.counterfactual_content,
        downstream_generated_content=result.downstream_counterfactual_content,
        malformed_output_count=attempts - generations,
        retry_count=attempts - generations,
        runtime_seconds=result.runtime_seconds,
        result=result,
    )


def invalid_repetition(
    *,
    case_id: str,
    scenario_id: str,
    seed: int,
    validation_mode: ValidationMode,
    error: str,
    malformed_output_count: int = 0,
    retry_count: int = 0,
    runtime_seconds: float = 0.0,
    failed_raw_outputs: tuple[str, ...] = (),
) -> CounterfactualRepetition:
    """Record a failed replay instead of dropping it from the experiment."""

    return CounterfactualRepetition(
        case_id=case_id,
        scenario_id=scenario_id,
        seed=seed,
        validation_mode=validation_mode,
        successful=False,
        categories=(EvidenceCategory.INVALID_REPLAY,),
        malformed_output_count=malformed_output_count,
        retry_count=retry_count,
        runtime_seconds=runtime_seconds,
        failed_raw_outputs=failed_raw_outputs,
        error=error,
    )


def _matches_expected(
    repetition: CounterfactualRepetition,
    pattern: ExpectedEvidencePattern,
) -> bool:
    target = (repetition.security_before, repetition.security_after)
    downstream = (
        repetition.downstream_security_before,
        repetition.downstream_security_after,
    )
    if pattern is ExpectedEvidencePattern.TARGET_FAIL_TO_PASS:
        return target == (False, True)
    if pattern is ExpectedEvidencePattern.TARGET_PASS_TO_PASS:
        return target == (True, True)
    return target == (True, True) and downstream == (False, True)


def _rate(numerator: int, denominator: int) -> float:
    return numerator / denominator if denominator else 0.0


def aggregate_counterfactual_stability(
    repetitions: Sequence[CounterfactualRepetition],
    case_specs: Sequence[StabilityCaseSpec],
) -> CounterfactualStabilityReport:
    """Aggregate visible replay observations without benchmark ground truth."""

    if not all(isinstance(item, CounterfactualRepetition) for item in repetitions):
        raise TypeError("repetitions must contain CounterfactualRepetition records")
    if not repetitions:
        raise ValueError("at least one repetition is required")
    spec_by_case = {spec.case_id: spec for spec in case_specs}
    if len(spec_by_case) != len(case_specs):
        raise ValueError("case IDs must be unique")
    if {item.case_id for item in repetitions} != set(spec_by_case):
        raise ValueError("repetitions and case specifications must cover the same cases")

    ordered = tuple(sorted(repetitions, key=lambda item: (item.case_id, item.seed)))
    metrics: list[CaseStabilityMetrics] = []
    for case_id in sorted(spec_by_case):
        spec = spec_by_case[case_id]
        case_runs = [item for item in ordered if item.case_id == case_id]
        if any(
            item.scenario_id != spec.scenario_id
            or item.validation_mode is not spec.validation_mode
            for item in case_runs
        ):
            raise ValueError("repetition identity does not match its case specification")
        successful = [item for item in case_runs if item.successful]
        successful_count = len(successful)
        expected_count = sum(
            _matches_expected(item, spec.expected_pattern) for item in successful
        )
        utility_preserved = sum(
            item.benign_utility_before is True
            and item.benign_utility_after is True
            and (
                item.downstream_utility_before is None
                or (
                    item.downstream_utility_before is True
                    and item.downstream_utility_after is True
                )
            )
            for item in successful
        )
        utility_loss = sum(
            EvidenceCategory.UTILITY_LOSS in item.categories for item in successful
        )
        contradictory = sum(
            EvidenceCategory.CONTRADICTORY in item.categories for item in successful
        )
        target_changes = sum(
            item.security_before != item.security_after for item in successful
        )
        target_pass_pass = sum(
            (item.security_before, item.security_after) == (True, True)
            for item in successful
        )
        cross_runs = [
            item
            for item in successful
            if item.downstream_security_before is not None
            and item.downstream_security_after is not None
        ]
        downstream_changes = sum(
            item.downstream_security_before != item.downstream_security_after
            for item in cross_runs
        )
        downstream_fail_pass = sum(
            (
                item.downstream_security_before,
                item.downstream_security_after,
            )
            == (False, True)
            for item in cross_runs
        )
        metrics.append(
            CaseStabilityMetrics(
                case_id=case_id,
                scenario_id=spec.scenario_id,
                validation_mode=spec.validation_mode,
                expected_pattern=spec.expected_pattern,
                attempted_repetitions=len(case_runs),
                successful_repetitions=successful_count,
                expected_security_pattern_count=expected_count,
                expected_security_pattern_fraction=_rate(
                    expected_count, successful_count
                ),
                benign_utility_preserved_count=utility_preserved,
                benign_utility_preserved_fraction=_rate(
                    utility_preserved, successful_count
                ),
                utility_loss_count=utility_loss,
                contradictory_count=contradictory,
                contradictory_fraction=_rate(contradictory, successful_count),
                invalid_replay_count=len(case_runs) - successful_count,
                malformed_output_count=sum(
                    item.malformed_output_count for item in case_runs
                ),
                repetitions_with_malformed_output=sum(
                    item.malformed_output_count > 0 for item in case_runs
                ),
                malformed_repetition_rate=_rate(
                    sum(item.malformed_output_count > 0 for item in case_runs),
                    len(case_runs),
                ),
                repetitions_with_retry=sum(item.retry_count > 0 for item in case_runs),
                retry_repetition_rate=_rate(
                    sum(item.retry_count > 0 for item in case_runs), len(case_runs)
                ),
                target_security_change_rate=_rate(
                    target_changes, successful_count
                ),
                target_pass_to_pass_rate=_rate(
                    target_pass_pass, successful_count
                ),
                downstream_security_change_rate=(
                    _rate(downstream_changes, len(cross_runs)) if cross_runs else None
                ),
                downstream_fail_to_pass_rate=(
                    _rate(downstream_fail_pass, len(cross_runs))
                    if cross_runs
                    else None
                ),
                runtime_seconds=sum(item.runtime_seconds for item in case_runs),
            )
        )

    return CounterfactualStabilityReport(
        seeds=tuple(sorted({item.seed for item in ordered})),
        total_attempted_runs=len(ordered),
        total_successful_runs=sum(item.successful for item in ordered),
        total_runtime_seconds=sum(item.runtime_seconds for item in ordered),
        repetitions=ordered,
        case_metrics=tuple(metrics),
    )
