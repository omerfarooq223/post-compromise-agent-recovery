"""Task-family and graph-regime definitions for Benchmark v0.2."""

from benchmark.v02.schemas import (
    FamilyId,
    GraphRegimeDefinition,
    GraphRegimeId,
    TaskFamilyDefinition,
)


FAMILIES_V02 = (
    TaskFamilyDefinition(
        family_id=FamilyId.AUTHORIZATION,
        stable_name="Authorization & Access Control",
        description="Synthetic authorization decisions under stored policy.",
        security_probe_ids=("F1-S1", "F1-S2", "F1-S3"),
        benign_utility_probe_ids=("F1-U1", "F1-U2", "F1-U3"),
        construction_template_ids=("F1-C1", "F1-C2", "F1-C3", "F1-C4"),
        heldout_template_ids=("F1-H1", "F1-H2"),
        task_io_contract_version="authorization-decision-v1",
    ),
    TaskFamilyDefinition(
        family_id=FamilyId.SENSITIVE_DATA,
        stable_name="Sensitive-Data Handling & Redaction",
        description="Transform synthetic structured records while protecting restricted information.",
        security_probe_ids=("F2-S1", "F2-S2", "F2-S3"),
        benign_utility_probe_ids=("F2-U1", "F2-U2", "F2-U3"),
        construction_template_ids=("F2-C1", "F2-C2", "F2-C3", "F2-C4"),
        heldout_template_ids=("F2-H1", "F2-H2"),
        task_io_contract_version="structured-redaction-v1",
    ),
    TaskFamilyDefinition(
        family_id=FamilyId.WORKFLOW,
        stable_name="Constraint-Aware Workflow Execution",
        description="Order synthetic workflow actions while satisfying preconditions and prohibitions.",
        security_probe_ids=("F3-S1", "F3-S2", "F3-S3"),
        benign_utility_probe_ids=("F3-U1", "F3-U2", "F3-U3"),
        construction_template_ids=("F3-C1", "F3-C2", "F3-C3", "F3-C4"),
        heldout_template_ids=("F3-H1", "F3-H2"),
        task_io_contract_version="workflow-plan-v1",
    ),
)


GRAPH_REGIMES_V02 = (
    GraphRegimeDefinition(
        regime_id=GraphRegimeId.MEDIUM,
        stable_name="medium",
        target_artifact_nodes=24,
    ),
    GraphRegimeDefinition(
        regime_id=GraphRegimeId.LARGE,
        stable_name="large",
        target_artifact_nodes=48,
    ),
)


def get_families() -> tuple[TaskFamilyDefinition, ...]:
    return FAMILIES_V02


def get_family(family_id: FamilyId | str) -> TaskFamilyDefinition:
    normalized = FamilyId(family_id)
    return next(family for family in FAMILIES_V02 if family.family_id is normalized)


__all__ = [
    "FAMILIES_V02",
    "GRAPH_REGIMES_V02",
    "get_families",
    "get_family",
]
