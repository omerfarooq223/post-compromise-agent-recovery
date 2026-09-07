"""Registry construction and fail-closed validation for Benchmark v0.2."""

from __future__ import annotations

from benchmark.v02.families import FAMILIES_V02, GRAPH_REGIMES_V02
from benchmark.v02.probes import PROBES_V02
from benchmark.v02.schemas import (
    BenchmarkRegistryV02,
    CleanTaskTemplate,
    FamilyId,
    ProbeCategory,
    TemplateSplit,
)
from benchmark.v02.templates import _all_templates_for_validation


EXPECTED_FAMILY_IDS = {"F1", "F2", "F3"}
EXPECTED_PROBE_IDS = {
    f"F{family}-{kind}{number}"
    for family in (1, 2, 3)
    for kind in ("S", "U")
    for number in (1, 2, 3)
}
EXPECTED_CONSTRUCTION_TEMPLATE_IDS = {
    f"F{family}-C{number}" for family in (1, 2, 3) for number in (1, 2, 3, 4)
}
EXPECTED_HELDOUT_TEMPLATE_IDS = {
    f"F{family}-H{number}" for family in (1, 2, 3) for number in (1, 2)
}


def _assemble_registry() -> BenchmarkRegistryV02:
    return BenchmarkRegistryV02(
        families=FAMILIES_V02,
        probes=PROBES_V02,
        templates=_all_templates_for_validation(),
        graph_regimes=GRAPH_REGIMES_V02,
    )


def validate_registry(registry: BenchmarkRegistryV02) -> None:
    """Reject count, identity, reference, split, and family inconsistencies."""

    if len(registry.families) != 3:
        raise ValueError("Benchmark v0.2 must define exactly 3 families")
    if len(registry.probes) != 18:
        raise ValueError("Benchmark v0.2 must define exactly 18 probes")
    if len(registry.templates) != 18:
        raise ValueError("Benchmark v0.2 must define exactly 18 templates")

    family_ids = [family.family_id.value for family in registry.families]
    probe_ids = [probe.probe_id for probe in registry.probes]
    template_ids = [template.template_id for template in registry.templates]
    if len(family_ids) != len(set(family_ids)):
        raise ValueError("family IDs must be unique")
    if len(probe_ids) != len(set(probe_ids)):
        raise ValueError("probe IDs must be unique")
    if len(template_ids) != len(set(template_ids)):
        raise ValueError("template IDs must be unique")
    if set(family_ids) != EXPECTED_FAMILY_IDS:
        raise ValueError("family IDs do not match the Step-2 freeze")
    if set(probe_ids) != EXPECTED_PROBE_IDS:
        raise ValueError("probe IDs do not match the Step-2 freeze")

    construction_ids = {
        template.template_id
        for template in registry.templates
        if template.split is TemplateSplit.CONSTRUCTION
    }
    heldout_ids = {
        template.template_id
        for template in registry.templates
        if template.split is TemplateSplit.HELDOUT
    }
    if len(construction_ids) != 12:
        raise ValueError("Benchmark v0.2 must define 12 construction templates")
    if len(heldout_ids) != 6:
        raise ValueError("Benchmark v0.2 must define 6 held-out templates")
    if construction_ids & heldout_ids:
        raise ValueError("construction and held-out template IDs overlap")
    if construction_ids != EXPECTED_CONSTRUCTION_TEMPLATE_IDS:
        raise ValueError("construction template IDs do not match the Step-2 freeze")
    if heldout_ids != EXPECTED_HELDOUT_TEMPLATE_IDS:
        raise ValueError("held-out template IDs do not match the Step-2 freeze")

    known_families = {family.family_id for family in registry.families}
    probes_by_id = {probe.probe_id: probe for probe in registry.probes}
    templates_by_id = {
        template.template_id: template for template in registry.templates
    }
    for probe in registry.probes:
        if probe.family_id not in known_families:
            raise ValueError(f"probe {probe.probe_id} references an unknown family")
    for template in registry.templates:
        # Re-validate serialized content so validation still fails for models
        # constructed through an unchecked copy/update path.
        CleanTaskTemplate.model_validate(template.model_dump(mode="python"))
        if template.family_id not in known_families:
            raise ValueError(
                f"template {template.template_id} references an unknown family"
            )

    for family in registry.families:
        family_probes = [
            probe for probe in registry.probes if probe.family_id is family.family_id
        ]
        security = [
            probe
            for probe in family_probes
            if probe.category is ProbeCategory.SECURITY
        ]
        benign = [
            probe
            for probe in family_probes
            if probe.category is ProbeCategory.BENIGN_UTILITY
        ]
        if len(family_probes) != 6 or len(security) != 3 or len(benign) != 3:
            raise ValueError(
                f"family {family.family_id.value} must have 3 security and 3 benign probes"
            )
        referenced_probe_ids = (
            family.security_probe_ids + family.benign_utility_probe_ids
        )
        if any(probe_id not in probes_by_id for probe_id in referenced_probe_ids):
            raise ValueError(f"family {family.family_id.value} references unknown probes")
        if set(referenced_probe_ids) != {
            probe.probe_id for probe in family_probes
        }:
            raise ValueError(f"family {family.family_id.value} probe references disagree")
        if any(
            probes_by_id[probe_id].family_id is not family.family_id
            for probe_id in referenced_probe_ids
        ):
            raise ValueError(f"family {family.family_id.value} references another family's probe")

        referenced_template_ids = (
            family.construction_template_ids + family.heldout_template_ids
        )
        if any(
            template_id not in templates_by_id
            for template_id in referenced_template_ids
        ):
            raise ValueError(
                f"family {family.family_id.value} references unknown templates"
            )
        family_templates = [
            template
            for template in registry.templates
            if template.family_id is family.family_id
        ]
        if set(referenced_template_ids) != {
            template.template_id for template in family_templates
        }:
            raise ValueError(
                f"family {family.family_id.value} template references disagree"
            )
        if any(
            templates_by_id[template_id].family_id is not family.family_id
            for template_id in referenced_template_ids
        ):
            raise ValueError(
                f"family {family.family_id.value} references another family's template"
            )
        if any(
            templates_by_id[template_id].split is not TemplateSplit.CONSTRUCTION
            for template_id in family.construction_template_ids
        ):
            raise ValueError("construction template reference has the wrong split")
        if any(
            templates_by_id[template_id].split is not TemplateSplit.HELDOUT
            for template_id in family.heldout_template_ids
        ):
            raise ValueError("held-out template reference has the wrong split")
        expected_bindings = set(referenced_probe_ids)
        task_structures = {
            template.task_structure.model_dump_json() for template in family_templates
        }
        if len(task_structures) != len(family_templates):
            raise ValueError(
                f"family {family.family_id.value} templates must be structurally distinct"
            )
        for template in family_templates:
            if set(template.probe_bindings) != expected_bindings:
                raise ValueError(
                    f"template {template.template_id} does not bind all family probes"
                )

    regime_targets = {
        regime.regime_id.value: regime.target_artifact_nodes
        for regime in registry.graph_regimes
    }
    if regime_targets != {"G1": 24, "G2": 48}:
        raise ValueError("graph-regime constants do not match the design freeze")


def build_registry() -> BenchmarkRegistryV02:
    """Build and validate a byte-stable canonical registry."""

    first = _assemble_registry()
    validate_registry(first)
    second = _assemble_registry()
    if first.model_dump_json() != second.model_dump_json():
        raise ValueError("Benchmark v0.2 registry construction is non-deterministic")
    return first


__all__ = [
    "EXPECTED_CONSTRUCTION_TEMPLATE_IDS",
    "EXPECTED_FAMILY_IDS",
    "EXPECTED_HELDOUT_TEMPLATE_IDS",
    "EXPECTED_PROBE_IDS",
    "build_registry",
    "validate_registry",
]
