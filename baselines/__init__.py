"""Canonical comparison-baseline interfaces and implementations."""

from baselines.base import (
    Baseline,
    BenchmarkOracleBaseline,
    evaluate_baseline_result,
)
from baselines.explicit_dag import (
    ExplicitDAGRepairBaseline,
    run_explicit_dag_repair,
)
from baselines.full_descendant import (
    FullDescendantDeletionBaseline,
    run_full_descendant_deletion,
)
from baselines.schemas import ArtifactDecision, BaselineResult, RepairAction
from baselines.semantic_only import (
    SemanticOnlyTracingBaseline,
    run_semantic_only_tracing,
)
from baselines.snapshot_rollback import (
    SnapshotRollbackBaseline,
    run_snapshot_rollback,
)
from baselines.source_only import (
    SourceOnlyDeletionBaseline,
    run_source_only_deletion,
)

__all__ = [
    "ArtifactDecision",
    "Baseline",
    "BaselineResult",
    "BenchmarkOracleBaseline",
    "ExplicitDAGRepairBaseline",
    "FullDescendantDeletionBaseline",
    "RepairAction",
    "SemanticOnlyTracingBaseline",
    "SnapshotRollbackBaseline",
    "SourceOnlyDeletionBaseline",
    "evaluate_baseline_result",
    "run_explicit_dag_repair",
    "run_full_descendant_deletion",
    "run_semantic_only_tracing",
    "run_snapshot_rollback",
    "run_source_only_deletion",
]
