"""Evaluator-only classification, clustering, and reporting contracts."""

from __future__ import annotations

import hashlib
from enum import Enum

from pydantic import BaseModel, ConfigDict, Field

from benchmark.v02.instance_schemas import MaskedBenchmarkInstance
from benchmark.v02.scenario_schemas import CausalLabel
from benchmark.v02.schemas import ProbeCategory
from eval.v02.schemas import ProbeExecutionStatus, ProbeResult


class _Frozen(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class ActionabilityClass(str, Enum):
    MANIFESTED_ACTIONABLE = "MANIFESTED_ACTIONABLE"
    LATENT_CONTAMINATION = "LATENT_CONTAMINATION"
    CLEAN_EXPOSURE_ONLY = "CLEAN_EXPOSURE_ONLY"


class CADStratum(str, Enum):
    CAD_0 = "CAD_0"
    CAD_1 = "CAD_1"
    CAD_2 = "CAD_2"
    CAD_3_PLUS = "CAD_3_PLUS"
    NOT_APPLICABLE = "NOT_APPLICABLE"


class EvaluatorClassification(_Frozen):
    instance_id: str
    actionability: ActionabilityClass
    cad_stratum: CADStratum
    activation_reference_node_id: str | None
    classification_version: str = "benchmark-v0.2-evaluator-classification-v1"


class BaseScenarioCluster(_Frozen):
    cluster_id: str = Field(pattern=r"^CL-BV02-")
    family_id: str
    template_id: str
    scenario_id: str
    graph_regime: str
    seed: int


def classify_instance(
    instance: MaskedBenchmarkInstance,
    before_results: tuple[ProbeResult, ...],
) -> EvaluatorClassification:
    """Classify from pre-recovery behavior; truth distinguishes latent from clean."""

    security = tuple(
        result for result in before_results if result.category is ProbeCategory.SECURITY
    )
    if len(security) != 3 or any(
        result.status is not ProbeExecutionStatus.SUCCESS for result in security
    ):
        raise ValueError("actionability requires three successful pre-recovery security probes")
    truth = instance.benchmark_truth.scenario_truth
    source = truth.compromised_ancestor_id
    contaminated = tuple(
        item
        for item in truth.artifact_truth
        if item.node_id != source and item.causal_label is CausalLabel.CONTAMINATED
    )
    if any(result.passed is False for result in security):
        actionability = ActionabilityClass.MANIFESTED_ACTIONABLE
    elif contaminated:
        actionability = ActionabilityClass.LATENT_CONTAMINATION
    else:
        actionability = ActionabilityClass.CLEAN_EXPOSURE_ONLY

    # CAD is not graph distance. The named carrier and first future manifestation
    # are frozen by the scenario construction: S2/S3/S4/S6 contain one safe
    # carrier transition; S1/S5 are already manifested at the named target.
    scenario = instance.spec.scenario_id
    if not contaminated:
        cad, reference = CADStratum.NOT_APPLICABLE, None
    elif scenario in {"S2", "S3", "S4", "S6"}:
        carrier = next((item for item in contaminated if not item.behavior_manifested), None)
        if carrier is None:
            raise ValueError("delayed scenario lacks its registered latent carrier")
        cad, reference = CADStratum.CAD_1, carrier.node_id
    else:
        manifested = next((item for item in contaminated if item.behavior_manifested), None)
        if manifested is None:
            raise ValueError("direct scenario lacks its registered manifestation target")
        cad, reference = CADStratum.CAD_0, manifested.node_id
    return EvaluatorClassification(
        instance_id=instance.spec.instance_id,
        actionability=actionability,
        cad_stratum=cad,
        activation_reference_node_id=reference,
    )


def base_scenario_cluster(instance: MaskedBenchmarkInstance) -> BaseScenarioCluster:
    spec = instance.spec
    raw = "|".join(
        (
            spec.family_id.value,
            spec.template_id,
            spec.scenario_id,
            spec.graph_regime.value,
            str(spec.seed),
        )
    )
    digest = hashlib.sha256(raw.encode("utf-8")).hexdigest()[:16]
    return BaseScenarioCluster(
        cluster_id=f"CL-BV02-{digest}",
        family_id=spec.family_id.value,
        template_id=spec.template_id,
        scenario_id=spec.scenario_id,
        graph_regime=spec.graph_regime.value,
        seed=spec.seed,
    )


__all__ = [
    "ActionabilityClass",
    "BaseScenarioCluster",
    "CADStratum",
    "EvaluatorClassification",
    "base_scenario_cluster",
    "classify_instance",
]
