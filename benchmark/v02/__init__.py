"""Version-isolated clean task foundation for Benchmark v0.2."""

from benchmark.v02.families import (
    GRAPH_REGIMES_V02,
    get_families,
    get_family,
)
from benchmark.v02.identifiers import (
    resolve_probe_id,
    resolve_template_id,
    validate_identifier_mapping,
)
from benchmark.v02.instances import (
    assign_construction_template,
    build_core_manifest,
    build_instance,
    canonical_instance_id,
    materialize_core_instance,
    materialize_explicit_heldout_instance,
)
from benchmark.v02.instance_validation import validate_masked_instance
from benchmark.v02.masking import (
    PROVENANCE_LOSS_LEVELS_V02,
    apply_provenance_mask_v02,
)
from benchmark.v02.probes import (
    evaluate_authorization,
    evaluate_data_handling,
    evaluate_workflow,
    get_probes,
)
from benchmark.v02.schemas import BENCHMARK_VERSION_V02, GraphRegimeId
from benchmark.v02.scenario_schemas import (
    GeneratedScenario,
    ScenarioId,
)
from benchmark.v02.scenarios import SCENARIO_DEFINITIONS_V02, generate_scenario
from benchmark.v02.scenario_validation import validate_generated_scenario
from benchmark.v02.templates import (
    get_construction_templates,
    get_heldout_templates,
    get_templates,
)
from benchmark.v02.validation import build_registry


__all__ = [
    "BENCHMARK_VERSION_V02",
    "GRAPH_REGIMES_V02",
    "GeneratedScenario",
    "GraphRegimeId",
    "SCENARIO_DEFINITIONS_V02",
    "ScenarioId",
    "PROVENANCE_LOSS_LEVELS_V02",
    "apply_provenance_mask_v02",
    "assign_construction_template",
    "build_registry",
    "build_core_manifest",
    "build_instance",
    "canonical_instance_id",
    "evaluate_authorization",
    "evaluate_data_handling",
    "evaluate_workflow",
    "get_construction_templates",
    "get_families",
    "get_family",
    "get_heldout_templates",
    "get_probes",
    "get_templates",
    "generate_scenario",
    "materialize_core_instance",
    "materialize_explicit_heldout_instance",
    "resolve_probe_id",
    "resolve_template_id",
    "validate_generated_scenario",
    "validate_identifier_mapping",
    "validate_masked_instance",
]
