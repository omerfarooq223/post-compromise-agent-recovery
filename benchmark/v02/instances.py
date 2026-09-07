"""Canonical manifest construction and instance materialization for v0.2."""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

from benchmark.v02.identifiers import resolve_template_id
from benchmark.v02.instance_schemas import (
    BenchmarkOnlyInstanceTruth,
    CoreInstanceManifest,
    InstanceSpec,
    MaskedBenchmarkInstance,
)
from benchmark.v02.masking import PROVENANCE_LOSS_LEVELS_V02, apply_provenance_mask_v02
from benchmark.v02.scenario_schemas import ScenarioId
from benchmark.v02.scenarios import generate_scenario
from benchmark.v02.schemas import FamilyId, GraphRegimeId
from benchmark.v02.templates import get_construction_templates, get_heldout_templates


_MANIFEST_SPEC_PATH = (
    Path(__file__).resolve().parents[2]
    / "configs"
    / "benchmark_v02_instance_manifest.json"
)
_SCENARIOS = tuple(ScenarioId)
_REGIMES = (GraphRegimeId.MEDIUM, GraphRegimeId.LARGE)
_SEEDS = (11, 22, 33)


@lru_cache(maxsize=1)
def _manifest_definition() -> dict[str, object]:
    data = json.loads(_MANIFEST_SPEC_PATH.read_text(encoding="utf-8"))
    if data.get("manifest_spec_version") != "benchmark-v0.2-core-manifest-v1":
        raise ValueError("unsupported Benchmark v0.2 manifest specification")
    dimensions = data.get("dimensions")
    if not isinstance(dimensions, dict):
        raise ValueError("manifest dimensions are missing")
    expected = {
        "family_ids": ["F1", "F2", "F3"],
        "scenario_ids": ["S1", "S2", "S3", "S4", "S5", "S6"],
        "graph_regimes": ["G1", "G2"],
        "provenance_loss_percentages": [0, 25, 60],
        "seeds": [11, 22, 33],
    }
    if any(dimensions.get(key) != value for key, value in expected.items()):
        raise ValueError("manifest dimensions differ from the design freeze")
    expected_frozen_fields = {
        "benchmark_version": "0.2",
        "experiment": "Experiment II",
        "materialized_entry_count": 324,
        "target_node_counts": {"G1": 24, "G2": 48},
        "masking_algorithm": "seeded-sha256-edge-rank-v1",
        "instance_id_format": (
            "BV02-{canonical_template_id}-{scenario_id}-{graph_regime}-"
            "P{loss}-SEED{seed}"
        ),
        "heldout_included": False,
        "entries_generated_deterministically": True,
    }
    if any(data.get(key) != value for key, value in expected_frozen_fields.items()):
        raise ValueError("manifest metadata differs from the design freeze")
    expected_assignment = {
        "version": "balanced-linear-index-mod4-v1",
        "scenario_order": ["S1", "S2", "S3", "S4", "S5", "S6"],
        "regime_order": ["G1", "G2"],
        "seed_order": [11, 22, 33],
        "formula": "(scenario_index * 6 + regime_index * 3 + seed_index) % 4",
        "template_order_per_family": ["C1", "C2", "C3", "C4"],
        "resulting_core_coverage_per_family_template": 27,
    }
    if data.get("template_assignment") != expected_assignment:
        raise ValueError("template assignment differs from the design freeze")
    return data


def assign_construction_template(
    family_id: FamilyId | str,
    scenario_id: ScenarioId | str,
    graph_regime: GraphRegimeId | str,
    seed: int,
) -> str:
    """Apply the frozen balanced pre-result template assignment policy."""

    family = FamilyId(family_id)
    scenario = ScenarioId(scenario_id)
    regime = GraphRegimeId(graph_regime)
    if seed not in _SEEDS:
        raise ValueError("Benchmark v0.2 supports exactly seeds 11, 22, and 33")
    linear_index = (
        _SCENARIOS.index(scenario) * len(_REGIMES) * len(_SEEDS)
        + _REGIMES.index(regime) * len(_SEEDS)
        + _SEEDS.index(seed)
    )
    templates = get_construction_templates(family)
    return templates[linear_index % len(templates)].template_id


def canonical_instance_id(
    *,
    template_id: str,
    scenario_id: ScenarioId | str,
    graph_regime: GraphRegimeId | str,
    provenance_loss_requested: int,
    seed: int,
) -> str:
    """Serialize only canonical IDs into a stable, human-auditable identity."""

    template = resolve_template_id(template_id)
    scenario = ScenarioId(scenario_id).value
    regime = GraphRegimeId(graph_regime).value
    if provenance_loss_requested not in PROVENANCE_LOSS_LEVELS_V02:
        raise ValueError("Benchmark v0.2 provenance loss must be 0, 25, or 60")
    if seed not in _SEEDS:
        raise ValueError("Benchmark v0.2 supports exactly seeds 11, 22, and 33")
    return f"BV02-{template}-{scenario}-{regime}-P{provenance_loss_requested}-SEED{seed}"


def _core_spec(
    family: FamilyId,
    scenario: ScenarioId,
    regime: GraphRegimeId,
    loss: int,
    seed: int,
) -> InstanceSpec:
    template_id = assign_construction_template(family, scenario, regime, seed)
    return InstanceSpec(
        instance_id=canonical_instance_id(
            template_id=template_id,
            scenario_id=scenario,
            graph_regime=regime,
            provenance_loss_requested=loss,
            seed=seed,
        ),
        family_id=family,
        template_id=template_id,
        scenario_id=scenario.value,
        graph_regime=regime,
        target_node_count=24 if regime is GraphRegimeId.MEDIUM else 48,
        provenance_loss_requested=loss,
        seed=seed,
        heldout=False,
    )


def build_core_manifest() -> CoreInstanceManifest:
    """Materialize the compact frozen specification into exactly 324 specs."""

    definition = _manifest_definition()
    instances = tuple(
        _core_spec(family, scenario, regime, loss, seed)
        for family in FamilyId
        for scenario in _SCENARIOS
        for regime in _REGIMES
        for loss in PROVENANCE_LOSS_LEVELS_V02
        for seed in _SEEDS
    )
    manifest = CoreInstanceManifest(instances=instances)
    if len(instances) != definition["materialized_entry_count"]:
        raise ValueError("canonical core manifest must contain exactly 324 instances")
    if len({spec.instance_id for spec in instances}) != len(instances):
        raise ValueError("canonical instance IDs must be unique")
    return manifest


def build_instance(spec: InstanceSpec) -> MaskedBenchmarkInstance:
    """Generate, mask, combine, and validate one specified benchmark instance."""

    expected_id = canonical_instance_id(
        template_id=spec.template_id,
        scenario_id=spec.scenario_id,
        graph_regime=spec.graph_regime,
        provenance_loss_requested=spec.provenance_loss_requested,
        seed=spec.seed,
    )
    if spec.instance_id != expected_id:
        raise ValueError("instance ID does not match its canonical fields")
    scenario = generate_scenario(
        family_id=spec.family_id,
        scenario_id=spec.scenario_id,
        graph_regime=spec.graph_regime,
        seed=spec.seed,
        template_id=spec.template_id,
        allow_heldout=spec.heldout,
    )
    masked = apply_provenance_mask_v02(
        scenario,
        requested_loss_percent=spec.provenance_loss_requested,
    )
    instance = MaskedBenchmarkInstance(
        spec=spec,
        recovery_visible_graph=masked.recovery_visible_graph,
        benchmark_truth=BenchmarkOnlyInstanceTruth(
            complete_true_graph=scenario.visible_graph,
            scenario_truth=scenario.hidden_truth,
            mask_truth=masked.mask_truth,
        ),
    )
    from benchmark.v02.instance_validation import validate_masked_instance

    validate_masked_instance(instance)
    return instance


def materialize_core_instance(instance_id: str) -> MaskedBenchmarkInstance:
    """Look up a canonical core identity and deterministically materialize it."""

    by_id = {spec.instance_id: spec for spec in build_core_manifest().instances}
    try:
        spec = by_id[instance_id]
    except KeyError as exc:
        raise ValueError(f"unknown canonical core instance ID: {instance_id}") from exc
    return build_instance(spec)


def materialize_explicit_heldout_instance(
    *,
    family_id: FamilyId | str,
    template_id: str,
    scenario_id: ScenarioId | str,
    graph_regime: GraphRegimeId | str,
    provenance_loss_requested: int,
    seed: int,
) -> MaskedBenchmarkInstance:
    """Materialize one explicitly named held-out case for structural checks only."""

    family = FamilyId(family_id)
    canonical_template = resolve_template_id(template_id)
    heldout_ids = {item.template_id for item in get_heldout_templates(family)}
    if canonical_template not in heldout_ids:
        raise ValueError("explicit held-out materialization requires a held-out template")
    regime = GraphRegimeId(graph_regime)
    spec = InstanceSpec(
        instance_id=canonical_instance_id(
            template_id=canonical_template,
            scenario_id=scenario_id,
            graph_regime=regime,
            provenance_loss_requested=provenance_loss_requested,
            seed=seed,
        ),
        family_id=family,
        template_id=canonical_template,
        scenario_id=ScenarioId(scenario_id).value,
        graph_regime=regime,
        target_node_count=24 if regime is GraphRegimeId.MEDIUM else 48,
        provenance_loss_requested=provenance_loss_requested,
        seed=seed,
        heldout=True,
    )
    return build_instance(spec)


__all__ = [
    "assign_construction_template",
    "build_core_manifest",
    "build_instance",
    "canonical_instance_id",
    "materialize_core_instance",
    "materialize_explicit_heldout_instance",
]
