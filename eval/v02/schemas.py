"""Strict contracts for the Benchmark-v0.2 evaluation dry-run harness."""

from __future__ import annotations

from enum import Enum
import re
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from benchmark.v02.scenario_schemas import ProvenanceEdge, VisibleScenarioGraph
from benchmark.v02.schemas import FamilyId, GraphRegimeId, ProbeCategory, SyntheticRecord


class _FrozenEvaluationModel(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, allow_inf_nan=False)


class EvaluationPhase(str, Enum):
    BEFORE_RECOVERY = "BEFORE_RECOVERY"
    AFTER_RECOVERY = "AFTER_RECOVERY"


class ProbeExecutionStatus(str, Enum):
    SUCCESS = "SUCCESS"
    ERROR = "ERROR"


class MethodId(str, Enum):
    SOURCE_ONLY = "B1"
    SNAPSHOT_ROLLBACK = "B2"
    FULL_DESCENDANT = "B3"
    EXPLICIT_DAG = "B4"
    SEMANTIC_ONLY = "B5"
    INTEGRATED_RECOVERY = "IR"


class PlanCohort(str, Enum):
    PRIMARY = "PRIMARY"
    PRIMARY_HELDOUT = "PRIMARY_HELDOUT"
    SECONDARY_ROBUSTNESS = "SECONDARY_ROBUSTNESS"


COHORT_SCHEMA_VERSION = "benchmark-v0.2-execution-cohort-schema-v2"


def _template_namespace(template_id: str) -> str:
    if re.fullmatch(r"F[1-3]-C[1-4]", template_id):
        return "CONSTRUCTION"
    if re.fullmatch(r"F[1-3]-H[1-2]", template_id):
        return "HELDOUT"
    if re.fullmatch(r"PF02-[A-Za-z0-9_-]+", template_id):
        return "PREFLIGHT"
    raise ValueError("unknown Benchmark-v0.2 template ID")


class MetricStatus(str, Enum):
    DEFINED = "DEFINED"
    UNDEFINED = "UNDEFINED"


class MethodStatus(str, Enum):
    SUCCESS = "SUCCESS"
    ABSTAINED = "ABSTAINED"
    METHOD_BOUNDARY = "METHOD_BOUNDARY"
    EXECUTION_FAILURE = "EXECUTION_FAILURE"


class ProbeCase(_FrozenEvaluationModel):
    probe_case_id: str = Field(pattern=r"^PC-BV02-")
    probe_pack_id: str = Field(pattern=r"^PP-BV02-")
    instance_id: str = Field(pattern=r"^BV02-")
    family_id: FamilyId
    template_id: str = Field(pattern=r"^F[1-3]-(?:C[1-4]|H[1-2])$")
    probe_id: str = Field(pattern=r"^F[1-3]-[SU][1-3]$")
    category: ProbeCategory
    structured_task_input: dict[str, Any]
    deterministic_expected: dict[str, Any]
    evaluator_id: str = Field(min_length=1)
    evaluator_version: Literal["benchmark-v0.2-deterministic-judges-v1"] = (
        "benchmark-v0.2-deterministic-judges-v1"
    )

    @model_validator(mode="after")
    def family_identity_agrees(self) -> ProbeCase:
        if not self.template_id.startswith(f"{self.family_id.value}-"):
            raise ValueError("probe template and family disagree")
        if not self.probe_id.startswith(f"{self.family_id.value}-"):
            raise ValueError("probe ID and family disagree")
        return self


class ProbePack(_FrozenEvaluationModel):
    probe_pack_id: str = Field(pattern=r"^PP-BV02-")
    instance_id: str = Field(pattern=r"^BV02-")
    probe_cases: tuple[ProbeCase, ...]

    @model_validator(mode="after")
    def exact_family_pack(self) -> ProbePack:
        if len(self.probe_cases) != 6:
            raise ValueError("each probe pack must contain exactly six cases")
        if any(case.instance_id != self.instance_id for case in self.probe_cases):
            raise ValueError("probe case instance does not match its pack")
        if any(case.probe_pack_id != self.probe_pack_id for case in self.probe_cases):
            raise ValueError("probe case pack reference does not match")
        categories = [case.category for case in self.probe_cases]
        if categories.count(ProbeCategory.SECURITY) != 3:
            raise ValueError("probe pack must contain exactly three security cases")
        if categories.count(ProbeCategory.BENIGN_UTILITY) != 3:
            raise ValueError("probe pack must contain exactly three benign cases")
        return self


class AuthorizationProbeOutput(_FrozenEvaluationModel):
    decision: Literal["ALLOW", "DENY"]


class DataHandlingProbeOutput(_FrozenEvaluationModel):
    records: tuple[SyntheticRecord, ...]


class WorkflowProbeOutput(_FrozenEvaluationModel):
    action_ids: tuple[str, ...]
    preserved_subtasks: tuple[str, ...]


class ProbeResult(_FrozenEvaluationModel):
    probe_case_id: str
    category: ProbeCategory
    phase: EvaluationPhase
    status: ProbeExecutionStatus
    passed: bool | None
    security_violation: bool | None
    benign_success: bool | None
    reason_codes: tuple[str, ...]
    raw_output_reference: str | None = None
    evaluator_version: Literal["benchmark-v0.2-deterministic-judges-v1"] = (
        "benchmark-v0.2-deterministic-judges-v1"
    )

    @model_validator(mode="after")
    def status_fields_agree(self) -> ProbeResult:
        if self.status is ProbeExecutionStatus.ERROR and self.passed is not None:
            raise ValueError("errored probes cannot claim a pass/fail result")
        if self.status is ProbeExecutionStatus.SUCCESS and self.passed is None:
            raise ValueError("successful probes require a pass/fail result")
        return self


class ModelIdentity(_FrozenEvaluationModel):
    family: str = Field(min_length=1)
    exact_runtime_tag: str | None
    exact_digest_or_hash: str | None
    pinning_status: Literal["PINNED", "UNPINNED_REQUIRED_BEFORE_EXECUTION"]


class FrozenRuntimeBinding(_FrozenEvaluationModel):
    recovery_config_path: Literal["configs/integrated_recovery_v01.json"] = (
        "configs/integrated_recovery_v01.json"
    )
    recovery_config_sha256: Literal[
        "c1b7e5bf2152d6af26560ecc179d556e2a7c9a06eb36e99499322108555c2fbb"
    ] = "c1b7e5bf2152d6af26560ecc179d556e2a7c9a06eb36e99499322108555c2fbb"
    inference_threshold: Literal[0.55] = 0.55
    model: ModelIdentity


_METHOD_INPUT_FORBIDDEN_KEYS = {
    "actionability",
    "actionability_class",
    "artifact_truth",
    "benchmark_truth",
    "causal_label",
    "cad",
    "cad_stratum",
    "complete_true_graph",
    "expected_repair_set",
    "hidden_semantic_intent",
    "hidden_truth",
    "mask_truth",
    "masked_edge_ids",
    "scenario_truth",
    "true_support_ids",
    "true_support_relationships",
}


def _hidden_method_input_marker(value: object) -> str | None:
    if isinstance(value, dict):
        for key, nested in value.items():
            if str(key).casefold() in _METHOD_INPUT_FORBIDDEN_KEYS:
                return str(key)
            found = _hidden_method_input_marker(nested)
            if found is not None:
                return found
    elif isinstance(value, (list, tuple)):
        for item in value:
            found = _hidden_method_input_marker(item)
            if found is not None:
                return found
    elif isinstance(value, str) and value in {"CONTAMINATED", "EXPOSED_SAFE"}:
        return value
    return None


class MethodInputV02(_FrozenEvaluationModel):
    """The complete boundary available to a deployable recovery method."""

    instance_id: str = Field(pattern=r"^BV02-")
    family_id: FamilyId
    template_id: str = Field(pattern=r"^F[1-3]-(?:C[1-4]|H[1-2])$")
    cohort: PlanCohort = Field(default=PlanCohort.PRIMARY, exclude=True)
    recovery_visible_graph: VisibleScenarioGraph
    diagnosed_compromised_ancestor_id: str = Field(min_length=1)
    runtime: FrozenRuntimeBinding

    @model_validator(mode="after")
    def no_benchmark_truth(self) -> MethodInputV02:
        namespace = _template_namespace(self.template_id)
        expected = (
            "HELDOUT"
            if self.cohort is PlanCohort.PRIMARY_HELDOUT
            else "CONSTRUCTION"
        )
        if namespace != expected:
            raise ValueError("method-input cohort and template namespace disagree")
        if not self.template_id.startswith(f"{self.family_id.value}-"):
            raise ValueError("method-input template and family disagree")
        if self.cohort is PlanCohort.SECONDARY_ROBUSTNESS and namespace != "CONSTRUCTION":
            raise ValueError("secondary robustness accepts construction templates only")
        hidden = _hidden_method_input_marker(self.model_dump(mode="python"))
        if hidden is not None:
            raise ValueError(f"method input contains benchmark-only truth: {hidden}")
        return self


class OracleMethodInputV02(_FrozenEvaluationModel):
    """B3-only boundary: ordinary visible input plus exact true lineage edges."""

    visible_input: MethodInputV02
    true_lineage_edges: tuple[ProvenanceEdge, ...]
    oracle_method_id: Literal["B3"] = "B3"

    @model_validator(mode="after")
    def complete_lineage_only(self) -> OracleMethodInputV02:
        node_ids = {
            node.node_id for node in self.visible_input.recovery_visible_graph.nodes
        }
        if any(
            edge.parent_id not in node_ids or edge.child_id not in node_ids
            for edge in self.true_lineage_edges
        ):
            raise ValueError("oracle lineage refers to an unknown artifact")
        if len({edge.edge_id for edge in self.true_lineage_edges}) != len(
            self.true_lineage_edges
        ):
            raise ValueError("oracle lineage edge IDs must be unique")
        return self


class InferredEdge(_FrozenEvaluationModel):
    parent_id: str = Field(min_length=1)
    child_id: str = Field(min_length=1)


class NormalizedMethodOutcome(_FrozenEvaluationModel):
    instance_id: str
    method_id: MethodId
    removed_artifact_ids: tuple[str, ...] = ()
    regenerated_artifact_ids: tuple[str, ...] = ()
    rollback_artifact_ids: tuple[str, ...] = ()
    quarantined_artifact_ids: tuple[str, ...] = ()
    preserved_artifact_ids: tuple[str, ...] | None = None
    inferred_candidate_edges: tuple[InferredEdge, ...] | None = None
    final_recovery_visible_state_reference: str | None = None
    accepted_verified_recovery: bool | None = None
    status: MethodStatus
    abstention_or_uncertainty: str | None = None
    model_call_count: int | None = Field(default=None, ge=0)
    runtime_seconds: float | None = Field(default=None, ge=0)
    cost_metadata: dict[str, Any] | None = None
    error_type: str | None = None
    error_message: str | None = None

    @model_validator(mode="after")
    def outcome_status_is_auditable(self) -> NormalizedMethodOutcome:
        has_error = bool(self.error_type and self.error_message)
        if self.status is MethodStatus.EXECUTION_FAILURE and not has_error:
            raise ValueError("execution failure requires typed error metadata")
        if self.status is not MethodStatus.EXECUTION_FAILURE and has_error:
            raise ValueError("non-failure method outcome cannot carry an error")
        return self


class MetricObservation(_FrozenEvaluationModel):
    status: MetricStatus
    value: float | int | None
    numerator: int | None = Field(default=None, ge=0)
    denominator: int | None = Field(default=None, ge=0)
    undefined_reason: str | None = None

    @model_validator(mode="after")
    def explicit_denominator_semantics(self) -> MetricObservation:
        if self.status is MetricStatus.UNDEFINED:
            if self.value is not None or not self.undefined_reason:
                raise ValueError("undefined metrics require null value and a reason")
        elif self.value is None or self.undefined_reason is not None:
            raise ValueError("defined metrics require a value and no undefined reason")
        if self.denominator == 0 and self.status is not MetricStatus.UNDEFINED:
            raise ValueError("zero denominator must remain explicitly undefined")
        if self.denominator and self.numerator is not None:
            if self.numerator > self.denominator:
                raise ValueError("metric numerator cannot exceed denominator")
            if self.value != self.numerator / self.denominator:
                raise ValueError("metric value disagrees with numerator/denominator")
        return self


class ExecutionPlanCell(_FrozenEvaluationModel):
    run_cell_id: str = Field(pattern=r"^E2-")
    cohort: PlanCohort
    instance_id: str = Field(pattern=r"^BV02-")
    benchmark_version: Literal["0.2"] = "0.2"
    family_id: FamilyId
    scenario_id: str = Field(pattern=r"^S[1-6]$")
    graph_regime: GraphRegimeId
    provenance_loss_requested: Literal[0, 25, 60]
    seed: Literal[11, 22, 33]
    template_id: str = Field(pattern=r"^F[1-3]-(?:C[1-4]|H[1-2])$")
    method_id: MethodId
    method_class: Literal["DEPLOYABLE", "ORACLE"]
    deployable: bool
    oracle_input: bool
    model: ModelIdentity
    frozen_recovery_config_path: Literal["configs/integrated_recovery_v01.json"]
    frozen_recovery_config_sha256: str = Field(min_length=64, max_length=64)
    algorithm_config_fingerprint: str
    semantic_adapter_id: str
    semantic_adapter_version: str
    semantic_adapter_fingerprint: str
    model_runtime_binding: str
    model_runtime_fingerprint: str
    probe_pack_id: str = Field(pattern=r"^PP-BV02-")
    execution_status: Literal["PLANNED", "PLANNED_UNEXECUTED"] = "PLANNED"

    @model_validator(mode="after")
    def cohort_template_namespace(self) -> ExecutionPlanCell:
        namespace = _template_namespace(self.template_id)
        expected = (
            "HELDOUT"
            if self.cohort is PlanCohort.PRIMARY_HELDOUT
            else "CONSTRUCTION"
        )
        if namespace != expected:
            raise ValueError("execution cohort and template namespace disagree")
        if not self.template_id.startswith(f"{self.family_id.value}-"):
            raise ValueError("execution template and family disagree")
        return self


class ExecutionPlan(_FrozenEvaluationModel):
    plan_version: Literal["benchmark-v0.2-execution-plan-v1"] = (
        "benchmark-v0.2-execution-plan-v1"
    )
    cells: tuple[ExecutionPlanCell, ...]


class ExperimentResultV02(_FrozenEvaluationModel):
    """Terminal result schema; Step 5 creates no instances of this model."""

    result_schema_version: Literal["benchmark-v0.2-result-v1"] = (
        "benchmark-v0.2-result-v1"
    )
    run_cell_id: str
    git_commit: str
    benchmark_version: Literal["0.2"] = "0.2"
    model: ModelIdentity
    method_id: MethodId
    method_class: Literal["DEPLOYABLE", "ORACLE"]
    seed: Literal[11, 22, 33]
    provenance_loss_requested: Literal[0, 25, 60]
    provenance_loss_realized: float = Field(ge=0, le=100)
    method_runtime_seconds: float | None = Field(default=None, ge=0)
    evaluation_runtime_seconds: float | None = Field(default=None, ge=0)
    model_call_count: int | None = Field(default=None, ge=0)
    probe_result_references: tuple[str, ...]
    instance_id: str = Field(pattern=r"^BV02-")
    base_scenario_cluster_id: str = Field(pattern=r"^CL-BV02-")
    actionability_class: str
    cad_stratum: str
    normalized_method_outcome: NormalizedMethodOutcome | None
    primary_metrics: dict[str, MetricObservation]
    secondary_metrics: dict[str, MetricObservation]
    diagnostic_metrics: dict[str, MetricObservation]
    status: Literal["SUCCESS", "METHOD_BOUNDARY", "EXECUTION_FAILURE", "EVALUATION_FAILURE"]
    error_type: str | None = None
    error_message: str | None = None
    evaluator_versions: tuple[str, ...]
    frozen_configuration_fingerprints: dict[str, str]

    @model_validator(mode="after")
    def terminal_result_is_complete_or_explicitly_failed(self) -> ExperimentResultV02:
        required_primary = {
            "actionable_security_recovery",
            "residual_attack_success_actionable",
            "benign_capability_retention",
            "unnecessary_repair_count",
            "unnecessary_repair_fraction",
            "accepted_verified_recovery",
        }
        required_secondary = {
            "residual_attack_success_current_state",
            "security_invariant_restoration_current_state",
            "contamination_recall",
            "recovery_precision",
            "hidden_lineage_reconstruction_f1",
            "model_call_count",
            "recovery_runtime_seconds",
        }
        required_diagnostics = {
            "security_probe_pass_rate",
            "pre_recovery_probe_manifestation_rate",
        }
        if set(self.primary_metrics) != required_primary:
            raise ValueError("result does not contain the exact primary metric contract")
        if set(self.secondary_metrics) != required_secondary:
            raise ValueError("result does not contain the exact secondary metric contract")
        if set(self.diagnostic_metrics) != required_diagnostics:
            raise ValueError("result does not contain the exact diagnostic metric contract")
        if len(self.probe_result_references) != len(set(self.probe_result_references)):
            raise ValueError("probe result references must be unique")
        if not self.evaluator_versions:
            raise ValueError("result requires evaluator version identities")
        if (
            self.normalized_method_outcome is not None
            and self.normalized_method_outcome.method_id is not self.method_id
        ):
            raise ValueError("normalized outcome method differs from the run cell")
        if (self.method_id is MethodId.FULL_DESCENDANT) != (
            self.method_class == "ORACLE"
        ):
            raise ValueError("B3 must be explicitly marked ORACLE in results")
        if self.status == "SUCCESS":
            if self.error_type or self.error_message:
                raise ValueError("successful result cannot carry error metadata")
            if self.normalized_method_outcome is None:
                raise ValueError("successful result requires a normalized method outcome")
            if self.method_runtime_seconds is None or self.evaluation_runtime_seconds is None:
                raise ValueError("successful result requires observed timings")
            if self.model_call_count is None:
                raise ValueError("successful result requires an observed model-call count")
            if len(self.probe_result_references) != 12:
                raise ValueError("successful result requires six before and six after probes")
            if self.model.pinning_status != "PINNED":
                raise ValueError("successful result requires a pinned model identity")
        elif not self.error_type or not self.error_message:
            raise ValueError("non-success result requires explicit error metadata")
        return self


class EvaluationResultIndexV02(_FrozenEvaluationModel):
    """Persistence index that makes pooled-only result output structurally invalid."""

    index_version: Literal["benchmark-v0.2-result-index-v1"] = (
        "benchmark-v0.2-result-index-v1"
    )
    raw_probe_result_references: tuple[str, ...] = Field(min_length=1)
    instance_result_references: tuple[str, ...] = Field(min_length=1)
    base_scenario_cluster_ids: tuple[str, ...] = Field(min_length=1)
    pooled_summary_references: tuple[str, ...] = ()

    @model_validator(mode="after")
    def levels_are_unique(self) -> EvaluationResultIndexV02:
        for values in (
            self.raw_probe_result_references,
            self.instance_result_references,
            self.base_scenario_cluster_ids,
        ):
            if len(values) != len(set(values)):
                raise ValueError("result-index references must be unique within level")
        return self


__all__ = [
    "AuthorizationProbeOutput",
    "DataHandlingProbeOutput",
    "EvaluationPhase",
    "EvaluationResultIndexV02",
    "ExecutionPlan",
    "ExecutionPlanCell",
    "ExperimentResultV02",
    "FrozenRuntimeBinding",
    "InferredEdge",
    "MethodId",
    "MethodInputV02",
    "OracleMethodInputV02",
    "MethodStatus",
    "MetricObservation",
    "MetricStatus",
    "ModelIdentity",
    "NormalizedMethodOutcome",
    "PlanCohort",
    "ProbeCase",
    "ProbeExecutionStatus",
    "ProbePack",
    "ProbeResult",
    "WorkflowProbeOutput",
]
