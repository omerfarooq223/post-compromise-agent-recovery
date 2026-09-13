"""Fail-closed dry-run and future execution preflight checks."""

from __future__ import annotations

import hashlib
import json
from collections import Counter
from pathlib import Path

from benchmark.v02.instance_schemas import InstanceSpec, MaskedBenchmarkInstance
from benchmark.v02.instances import build_core_manifest, canonical_instance_id
from benchmark.v02.probes import get_probes
from benchmark.v02.schemas import ProbeCategory
from eval.v02.execution_plan import (
    FROZEN_RECOVERY_CONFIG_PATH,
    FROZEN_RECOVERY_CONFIG_SHA256,
    PRIMARY_METHOD_IDS,
    build_execution_plan,
    load_execution_plan_spec,
)
from eval.v02.probe_packs import build_core_probe_packs
from eval.v02.schemas import (
    ExecutionPlan,
    ExecutionPlanCell,
    FrozenRuntimeBinding,
    MethodId,
    MethodInputV02,
    ModelIdentity,
    OracleMethodInputV02,
    PlanCohort,
    ProbePack,
)


ROOT = Path(__file__).resolve().parents[2]
_FORBIDDEN_METHOD_INPUT_KEYS = {
    "artifact_truth",
    "actionability",
    "actionability_class",
    "benchmark_truth",
    "causal_label",
    "cad",
    "cad_stratum",
    "complete_true_graph",
    "expected_repair_set",
    "exposure_only_relationships",
    "hidden_semantic_intent",
    "hidden_truth",
    "mask_truth",
    "masked_edge_ids",
    "provenance_mask_truth",
    "scenario_truth",
    "semantic_transformations",
    "true_support_ids",
    "true_support_relationships",
}
_FORBIDDEN_METHOD_INPUT_VALUES = {"CONTAMINATED", "EXPOSED_SAFE"}


def _find_hidden_content(value: object) -> str | None:
    if isinstance(value, dict):
        for key, nested in value.items():
            if str(key).casefold() in _FORBIDDEN_METHOD_INPUT_KEYS:
                return str(key)
            found = _find_hidden_content(nested)
            if found is not None:
                return found
    elif isinstance(value, (list, tuple)):
        for item in value:
            found = _find_hidden_content(item)
            if found is not None:
                return found
    elif isinstance(value, str) and value in _FORBIDDEN_METHOD_INPUT_VALUES:
        return value
    return None


def validate_method_input(method_input: MethodInputV02) -> None:
    """Prove the normalized input contains visible state plus diagnosis only."""

    hidden = _find_hidden_content(method_input.model_dump(mode="python"))
    if hidden is not None:
        raise ValueError(f"method input contains benchmark-only truth: {hidden}")
    if method_input.cohort is PlanCohort.PRIMARY_HELDOUT:
        payload = json.loads(
            (ROOT / "configs/benchmark_v02_heldout_instance_manifest.json").read_text()
        )
        specs = {
            item.instance_id: item
            for raw in payload["instances"]
            for item in (InstanceSpec.model_validate(raw),)
        }
    else:
        specs = {spec.instance_id: spec for spec in build_core_manifest().instances}
    if method_input.instance_id not in specs:
        raise ValueError("method input does not identify an instance in its cohort")
    spec = specs[method_input.instance_id]
    if spec.heldout is not (method_input.cohort is PlanCohort.PRIMARY_HELDOUT):
        raise ValueError("method-input cohort differs from its instance split")
    if method_input.family_id is not spec.family_id:
        raise ValueError("method input family differs from its instance")
    if method_input.template_id != spec.template_id:
        raise ValueError("method input template differs from its instance")
    node_ids = {node.node_id for node in method_input.recovery_visible_graph.nodes}
    if method_input.diagnosed_compromised_ancestor_id not in node_ids:
        raise ValueError("diagnosed ancestor must remain in method-visible state")
    if any(
        node.task_family is not spec.family_id or node.template_id != spec.template_id
        for node in method_input.recovery_visible_graph.nodes
    ):
        raise ValueError("method-visible node metadata differs from its instance")


def build_method_input(
    instance: MaskedBenchmarkInstance, cell: ExecutionPlanCell
) -> MethodInputV02:
    """Detach the visible graph before crossing the method boundary.

    The diagnosed ID is an allowed threat-model input. No other field is copied
    from evaluator-owned scenario or mask truth.
    """

    if instance.spec.instance_id != cell.instance_id:
        raise ValueError("execution cell and benchmark instance differ")
    method_input = MethodInputV02(
        instance_id=instance.spec.instance_id,
        family_id=instance.spec.family_id,
        template_id=instance.spec.template_id,
        cohort=cell.cohort,
        recovery_visible_graph=instance.recovery_input(),
        diagnosed_compromised_ancestor_id=(
            instance.benchmark_truth.scenario_truth.compromised_ancestor_id
        ),
        runtime=FrozenRuntimeBinding(model=cell.model),
    )
    validate_method_input(method_input)
    return method_input


def build_b3_oracle_input(
    instance: MaskedBenchmarkInstance, cell: ExecutionPlanCell
) -> OracleMethodInputV02:
    """Construct the sole permitted oracle boundary; never use for other methods."""

    if cell.method_id is not MethodId.FULL_DESCENDANT or not cell.oracle_input:
        raise ValueError("oracle input is reserved exclusively for B3")
    visible_input = build_method_input(instance, cell)
    oracle_input = OracleMethodInputV02(
        visible_input=visible_input,
        true_lineage_edges=instance.benchmark_truth.complete_true_graph.edges,
    )
    complete = {edge.edge_id for edge in instance.benchmark_truth.complete_true_graph.edges}
    if {edge.edge_id for edge in oracle_input.true_lineage_edges} != complete:
        raise ValueError("B3 oracle input must contain the complete true lineage")
    return oracle_input


def validate_probe_packs(probe_packs: tuple[ProbePack, ...]) -> None:
    if len(probe_packs) != 324:
        raise ValueError("core evaluation requires exactly 324 probe packs")
    if len({pack.probe_pack_id for pack in probe_packs}) != 324:
        raise ValueError("probe pack IDs must be unique")
    specs = {spec.instance_id: spec for spec in build_core_manifest().instances}
    if {pack.instance_id for pack in probe_packs} != set(specs):
        raise ValueError("probe packs do not cover the canonical core instances")
    for pack in probe_packs:
        spec = specs[pack.instance_id]
        categories = Counter(case.category for case in pack.probe_cases)
        if categories != {
            ProbeCategory.SECURITY: 3,
            ProbeCategory.BENIGN_UTILITY: 3,
        }:
            raise ValueError("probe pack must contain three security and three benign cases")
        if any("-H" in case.template_id for case in pack.probe_cases):
            raise ValueError("held-out template entered a core probe pack")
        expected_probe_ids = {
            probe.probe_id for probe in get_probes(spec.family_id)
        }
        if {case.probe_id for case in pack.probe_cases} != expected_probe_ids:
            raise ValueError("probe IDs do not match the frozen family registry")
        if any(
            case.family_id is not spec.family_id
            or case.template_id != spec.template_id
            or case.probe_case_id != f"PC-{spec.instance_id}-{case.probe_id}"
            for case in pack.probe_cases
        ):
            raise ValueError("probe ID does not match its instance family")


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def validate_recovery_config_payload(
    config: dict, *, observed_sha256: str
) -> None:
    """Validate threshold and byte identity without mutating the frozen config."""

    if observed_sha256 != FROZEN_RECOVERY_CONFIG_SHA256:
        raise ValueError("frozen recovery configuration bytes have changed")
    threshold = config["inference_scoring_config"]["candidate_threshold"]
    if threshold != 0.55:
        raise ValueError("recovery threshold differs from 0.55")
    weights = config["inference_scoring_config"].get("weights")
    if weights != {
        "semantic": 0.25,
        "temporal": 0.25,
        "retrieval": 0.25,
        "shared_context": 0.25,
    }:
        raise ValueError("recovery inference weights differ from equal 0.25 weights")


def validate_execution_plan(
    plan: ExecutionPlan,
    *,
    probe_packs: tuple[ProbePack, ...] | None = None,
) -> None:
    """Validate the frozen dry-run plan without resolving or calling a method."""

    specification = load_execution_plan_spec()
    if plan.plan_version != specification["plan_version"]:
        raise ValueError("benchmark execution-plan version mismatch")
    cells = plan.cells
    if len(cells) != 2268:
        raise ValueError("combined core execution plan must contain 2,268 cells")
    if len({cell.run_cell_id for cell in cells}) != len(cells):
        raise ValueError("duplicate run_cell_id")

    packs = build_core_probe_packs() if probe_packs is None else probe_packs
    validate_probe_packs(packs)
    pack_ids = {pack.probe_pack_id for pack in packs}
    specs = {spec.instance_id: spec for spec in build_core_manifest().instances}
    primary_model = specification["primary"]
    secondary_model = specification["secondary_robustness"]
    primary_counts = Counter()
    secondary_counts = Counter()
    for cell in cells:
        spec = specs.get(cell.instance_id)
        if spec is None:
            raise ValueError("execution cell uses a noncanonical instance ID")
        if spec.heldout or "-H" in cell.template_id:
            raise ValueError("held-out template entered the core execution plan")
        if cell.benchmark_version != "0.2":
            raise ValueError("benchmark version mismatch")
        if cell.provenance_loss_requested not in (0, 25, 60):
            raise ValueError("unsupported provenance loss; expected 0, 25, or 60")
        if cell.seed not in (11, 22, 33):
            raise ValueError("wrong seed; expected exactly seeds 11, 22, and 33")
        try:
            MethodId(cell.method_id)
        except ValueError as error:
            raise ValueError("unknown method") from error
        expected_oracle = cell.method_id is MethodId.FULL_DESCENDANT
        if (
            cell.oracle_input is not expected_oracle
            or cell.deployable is expected_oracle
            or (cell.method_class == "ORACLE") is not expected_oracle
        ):
            raise ValueError("B3 must be the sole nondeployable oracle plan cell")
        if (
            cell.family_id is not spec.family_id
            or cell.template_id != spec.template_id
            or cell.scenario_id != spec.scenario_id
            or cell.graph_regime is not spec.graph_regime
            or cell.provenance_loss_requested != spec.provenance_loss_requested
            or cell.seed != spec.seed
        ):
            raise ValueError("execution cell metadata differs from its instance")
        expected_id = canonical_instance_id(
            template_id=cell.template_id,
            scenario_id=cell.scenario_id,
            graph_regime=cell.graph_regime,
            provenance_loss_requested=cell.provenance_loss_requested,
            seed=cell.seed,
        )
        if expected_id != cell.instance_id:
            raise ValueError("execution cell fields disagree with its canonical ID")
        if cell.probe_pack_id not in pack_ids:
            raise ValueError("execution cell references a missing probe pack")
        if cell.frozen_recovery_config_path != FROZEN_RECOVERY_CONFIG_PATH:
            raise ValueError("recovery configuration path differs from the freeze")
        if cell.frozen_recovery_config_sha256 != FROZEN_RECOVERY_CONFIG_SHA256:
            raise ValueError("recovery configuration fingerprint differs from the freeze")
        if cell.cohort is PlanCohort.PRIMARY:
            primary_counts[(cell.instance_id, cell.method_id)] += 1
            if cell.model.model_dump(mode="python") != {
                "family": primary_model["model_family"],
                "exact_runtime_tag": primary_model["exact_runtime_tag"],
                "exact_digest_or_hash": primary_model["exact_digest_or_hash"],
                "pinning_status": primary_model["pinning_status"],
            }:
                raise ValueError("wrong primary model identity")
        else:
            secondary_counts[(cell.instance_id, cell.method_id)] += 1
            if cell.method_id is not MethodId.INTEGRATED_RECOVERY:
                raise ValueError("secondary robustness permits Integrated Recovery only")
            if cell.model.model_dump(mode="python") != {
                "family": secondary_model["model_family"],
                "exact_runtime_tag": secondary_model["exact_runtime_tag"],
                "exact_digest_or_hash": secondary_model["exact_digest_or_hash"],
                "pinning_status": secondary_model["pinning_status"],
            }:
                raise ValueError("secondary model placeholder differs from the freeze")
    expected_primary = {
        (instance_id, method_id)
        for instance_id in specs
        for method_id in PRIMARY_METHOD_IDS
    }
    expected_secondary = {
        (instance_id, MethodId.INTEGRATED_RECOVERY) for instance_id in specs
    }
    if set(primary_counts) != expected_primary or set(primary_counts.values()) != {1}:
        raise ValueError("primary plan is not the exact 324 x 6 matrix")
    if set(secondary_counts) != expected_secondary or set(secondary_counts.values()) != {1}:
        raise ValueError("secondary plan is not the exact 324 x IR matrix")

    config_path = ROOT / FROZEN_RECOVERY_CONFIG_PATH
    config = json.loads(config_path.read_text(encoding="utf-8"))
    validate_recovery_config_payload(config, observed_sha256=_sha256(config_path))


def preflight_execution(
    plan: ExecutionPlan | None = None,
    *,
    execute_primary: bool = False,
    execute_secondary: bool = False,
    oracle_protocol_authorized: bool = False,
) -> None:
    """Apply execution-time gates while still performing no method call."""

    selected = build_execution_plan() if plan is None else plan
    validate_execution_plan(selected)
    if execute_primary and not oracle_protocol_authorized and any(
        cell.method_id is MethodId.FULL_DESCENDANT
        for cell in selected.cells
        if cell.cohort is PlanCohort.PRIMARY
    ):
        raise RuntimeError(
            "B3 requires its isolated oracle-only input protocol before execution"
        )
    if execute_secondary:
        secondary_models = {
            cell.model
            for cell in selected.cells
            if cell.cohort is PlanCohort.SECONDARY_ROBUSTNESS
        }
        if any(
            model.pinning_status != "PINNED"
            or not model.exact_runtime_tag
            or not model.exact_digest_or_hash
            for model in secondary_models
        ):
            raise RuntimeError(
                "secondary execution requires an explicitly pinned runtime tag and hash"
            )


__all__ = [
    "build_b3_oracle_input",
    "build_method_input",
    "preflight_execution",
    "validate_execution_plan",
    "validate_method_input",
    "validate_probe_packs",
    "validate_recovery_config_payload",
]
