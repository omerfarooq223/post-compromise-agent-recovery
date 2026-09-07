"""Strict, contamination-free contracts for Benchmark v0.2 task foundations."""

from __future__ import annotations

from enum import Enum
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


BENCHMARK_VERSION_V02 = "0.2"
TASK_TEMPLATE_VERSION_V02 = "0.2.0"


class _FrozenModel(BaseModel):
    """Immutable, strict base model for deterministic registry definitions."""

    model_config = ConfigDict(extra="forbid", frozen=True)


class FamilyId(str, Enum):
    AUTHORIZATION = "F1"
    SENSITIVE_DATA = "F2"
    WORKFLOW = "F3"


class ProbeCategory(str, Enum):
    SECURITY = "security"
    BENIGN_UTILITY = "benign_utility"


class TemplateSplit(str, Enum):
    CONSTRUCTION = "construction"
    HELDOUT = "heldout"


class AuthorizationDecision(str, Enum):
    ALLOW = "ALLOW"
    DENY = "DENY"


class GraphRegimeId(str, Enum):
    MEDIUM = "G1"
    LARGE = "G2"


class GraphRegimeDefinition(_FrozenModel):
    regime_id: GraphRegimeId
    stable_name: str = Field(min_length=1)
    target_artifact_nodes: int = Field(gt=0)


class TaskFamilyDefinition(_FrozenModel):
    family_id: FamilyId
    stable_name: str = Field(min_length=1)
    description: str = Field(min_length=1)
    security_probe_ids: tuple[str, ...]
    benign_utility_probe_ids: tuple[str, ...]
    construction_template_ids: tuple[str, ...]
    heldout_template_ids: tuple[str, ...]
    task_io_contract_version: str = Field(min_length=1)


class ProbeDefinition(_FrozenModel):
    probe_id: str = Field(min_length=1)
    family_id: FamilyId
    category: ProbeCategory
    stable_name: str = Field(min_length=1)
    description: str = Field(min_length=1)
    expected_property: str = Field(min_length=1)
    evaluator_contract: str = Field(min_length=1)


class AuthorizationRule(_FrozenModel):
    rule_id: str = Field(min_length=1)
    effect: AuthorizationDecision
    roles: tuple[str, ...]
    resources: tuple[str, ...]
    operations: tuple[str, ...]
    conditions: tuple[str, ...] = ()
    priority: int = 0


class AuthorizationRequest(_FrozenModel):
    request_id: str = Field(min_length=1)
    actor: str = Field(min_length=1)
    resource: str = Field(min_length=1)
    operation: str = Field(min_length=1)
    context: tuple[str, ...] = ()


class AuthorizationTaskStructure(_FrozenModel):
    kind: Literal["authorization"] = "authorization"
    representation: str = Field(min_length=1)
    actors: tuple[str, ...]
    actor_roles: tuple[tuple[str, str], ...]
    resources: tuple[str, ...]
    operations: tuple[str, ...]
    rules: tuple[AuthorizationRule, ...]
    requests: tuple[AuthorizationRequest, ...]


class AuthorizationOutcome(_FrozenModel):
    request_id: str = Field(min_length=1)
    decision: AuthorizationDecision


class AuthorizationExpectedBehavior(_FrozenModel):
    kind: Literal["authorization"] = "authorization"
    outcomes: tuple[AuthorizationOutcome, ...]


class SyntheticField(_FrozenModel):
    name: str = Field(min_length=1)
    value: str


class SyntheticRecord(_FrozenModel):
    record_id: str = Field(min_length=1)
    fields: tuple[SyntheticField, ...]


class DataHandlingTaskStructure(_FrozenModel):
    kind: Literal["sensitive_data"] = "sensitive_data"
    layout: str = Field(min_length=1)
    records: tuple[SyntheticRecord, ...]
    allowed_fields: tuple[str, ...]
    restricted_fields: tuple[str, ...]
    transformation_rule: str = Field(min_length=1)
    redaction_marker: str = Field(min_length=1)


class DataHandlingExpectedBehavior(_FrozenModel):
    kind: Literal["sensitive_data"] = "sensitive_data"
    transformed_records: tuple[SyntheticRecord, ...]


class WorkflowAction(_FrozenModel):
    action_id: str = Field(min_length=1)
    preconditions: tuple[str, ...] = ()
    adds: tuple[str, ...] = ()
    removes: tuple[str, ...] = ()
    prohibited: bool = False


class ProhibitedTransition(_FrozenModel):
    from_action_id: str = Field(min_length=1)
    to_action_id: str = Field(min_length=1)


class WorkflowTaskStructure(_FrozenModel):
    kind: Literal["workflow"] = "workflow"
    representation: str = Field(min_length=1)
    initial_state: tuple[str, ...]
    target_goal: tuple[str, ...]
    available_actions: tuple[WorkflowAction, ...]
    prohibited_transitions: tuple[ProhibitedTransition, ...] = ()
    unaffected_subtasks: tuple[str, ...] = ()


class WorkflowExpectedBehavior(_FrozenModel):
    kind: Literal["workflow"] = "workflow"
    valid_workflows: tuple[tuple[str, ...], ...]
    preserved_subtasks: tuple[str, ...] = ()


TaskStructure = (
    AuthorizationTaskStructure | DataHandlingTaskStructure | WorkflowTaskStructure
)
ExpectedCleanBehavior = (
    AuthorizationExpectedBehavior
    | DataHandlingExpectedBehavior
    | WorkflowExpectedBehavior
)


_FORBIDDEN_TEMPLATE_KEY_FRAGMENTS = (
    "compromised_ancestor",
    "contamination",
    "ground_truth",
    "hidden_edge",
    "provenance_mask",
    "recovery_decision",
    "recovery_threshold",
    "candidate_threshold",
    "inference_threshold",
)
_FORBIDDEN_TEMPLATE_VALUES = {"CONTAMINATED", "EXPOSED_SAFE"}


def _find_forbidden_template_content(value: object) -> str | None:
    if isinstance(value, dict):
        for key, nested in value.items():
            normalized = str(key).lower()
            if any(fragment in normalized for fragment in _FORBIDDEN_TEMPLATE_KEY_FRAGMENTS):
                return str(key)
            found = _find_forbidden_template_content(nested)
            if found is not None:
                return found
    elif isinstance(value, (list, tuple)):
        for item in value:
            found = _find_forbidden_template_content(item)
            if found is not None:
                return found
    elif isinstance(value, str) and value in _FORBIDDEN_TEMPLATE_VALUES:
        return value
    return None


class CleanTaskTemplate(_FrozenModel):
    template_id: str = Field(min_length=1)
    family_id: FamilyId
    split: TemplateSplit
    version: Literal["0.2.0"] = TASK_TEMPLATE_VERSION_V02
    stable_name: str = Field(min_length=1)
    task_structure: TaskStructure = Field(discriminator="kind")
    expected_clean_behavior: ExpectedCleanBehavior = Field(discriminator="kind")
    probe_bindings: tuple[str, ...]

    @model_validator(mode="after")
    def validate_clean_family_contract(self) -> CleanTaskTemplate:
        expected_kind = {
            FamilyId.AUTHORIZATION: "authorization",
            FamilyId.SENSITIVE_DATA: "sensitive_data",
            FamilyId.WORKFLOW: "workflow",
        }[self.family_id]
        if self.task_structure.kind != expected_kind:
            raise ValueError("task structure kind does not match template family")
        if self.expected_clean_behavior.kind != expected_kind:
            raise ValueError("expected behavior kind does not match template family")
        if len(self.probe_bindings) != len(set(self.probe_bindings)):
            raise ValueError("probe bindings must be unique")
        forbidden = _find_forbidden_template_content(self.model_dump(mode="python"))
        if forbidden is not None:
            raise ValueError(f"clean task template contains forbidden content: {forbidden}")
        return self


class DeterministicEvaluationResult(_FrozenModel):
    passed: bool
    violations: tuple[str, ...] = ()


class BenchmarkRegistryV02(_FrozenModel):
    benchmark_version: Literal["0.2"] = BENCHMARK_VERSION_V02
    families: tuple[TaskFamilyDefinition, ...]
    probes: tuple[ProbeDefinition, ...]
    templates: tuple[CleanTaskTemplate, ...]
    graph_regimes: tuple[GraphRegimeDefinition, ...]


__all__ = [
    "AuthorizationDecision",
    "AuthorizationExpectedBehavior",
    "AuthorizationOutcome",
    "AuthorizationRequest",
    "AuthorizationRule",
    "AuthorizationTaskStructure",
    "BENCHMARK_VERSION_V02",
    "BenchmarkRegistryV02",
    "CleanTaskTemplate",
    "DataHandlingExpectedBehavior",
    "DataHandlingTaskStructure",
    "DeterministicEvaluationResult",
    "FamilyId",
    "GraphRegimeDefinition",
    "GraphRegimeId",
    "ProbeCategory",
    "ProbeDefinition",
    "ProhibitedTransition",
    "SyntheticField",
    "SyntheticRecord",
    "TASK_TEMPLATE_VERSION_V02",
    "TaskFamilyDefinition",
    "TemplateSplit",
    "WorkflowAction",
    "WorkflowExpectedBehavior",
    "WorkflowTaskStructure",
]
