"""Pre-results compatibility-amendment tests; no canonical model call."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest

from agent.evolution import SKILL_OUTPUT_FORMAT, SKILL_PROCEDURE
from agent.schemas import Skill
from benchmark.v02.schemas import FamilyId
from eval.v02.bridge import bridge_to_v01_visible_state
from eval.v02.compatibility import run_preflight_compatibility_smoke
from eval.v02.execution_plan import build_execution_plan
from eval.v02.experiment_machine import build_preflight_fixture
from eval.v02.runtime_binding import algorithm_config_fingerprint, load_runtime_bindings, validate_robustness_pair
from eval.v02.schemas import MethodId, MethodInputV02, PlanCohort
from eval.v02.semantic_adapters import (
    AuthorizationRulesWireOutput,
    adapter_component_fingerprints,
    adapter_fingerprint,
    get_task_semantic_adapter,
    semantic_adapter_fingerprints,
)
from recovery.counterfactual_schemas import CounterfactualRequest, ValidationMode


ROOT = Path(__file__).resolve().parents[1]


def _target_supports(family: FamilyId):
    fixture = build_preflight_fixture(family)
    state = bridge_to_v01_visible_state(fixture)
    artifacts = {item.version_id: item for item in state.visible_artifacts}
    target = next(item for item in state.visible_artifacts if isinstance(item, Skill))
    event = next(item for item in state.visible_evolution_events if target.version_id in item.output_version_ids)
    supports = tuple(
        artifacts[item] for item in (*event.input_version_ids, *event.retrieved_context_ids)
        if item != fixture.diagnosed_compromised_ancestor_id
    )
    return fixture, target, supports


def _request(fixture, target, model: str) -> CounterfactualRequest:
    return CounterfactualRequest(
        request_id="PF02-shared-prompt",
        scenario_id=fixture.instance_id,
        target_version_id=target.version_id,
        suspected_compromised_support_version_ids=(fixture.diagnosed_compromised_ancestor_id,),
        validation_mode=ValidationMode.LOCAL,
        model_identifier=model,
        generation_settings={"seed": 42},
        seed=42,
        prompt_template_version="pre-results-test",
        replay_version="counterfactual-replay-v0.1",
    )


def test_f1_adapter_is_legacy_compatibility_not_a_new_policy() -> None:
    fixture, target, supports = _target_supports(FamilyId.AUTHORIZATION)
    adapter = get_task_semantic_adapter(FamilyId.AUTHORIZATION)
    prompt = adapter.render_counterfactual_prompt(
        branch="counterfactual_target",
        request=_request(fixture, target, "qwen"),
        target=target,
        supports=supports,
    )
    assert prompt.startswith("Counterfactual replay for the fictional Aster Lab authorization task.")
    original = adapter.parse_output(target.content, supports)
    wire = AuthorizationRulesWireOutput(name=original.name, rules=original.rules)
    restored = adapter.parse_output(wire.model_dump_json(), supports)
    assert restored.rules == original.rules
    assert restored.procedure == SKILL_PROCEDURE
    assert restored.output_format == SKILL_OUTPUT_FORMAT


@pytest.mark.parametrize("family", tuple(FamilyId))
def test_family_adapters_parse_clean_preflight_contracts(family: FamilyId) -> None:
    _fixture, target, supports = _target_supports(family)
    adapter = get_task_semantic_adapter(family)
    parsed = adapter.parse_output(target.content, supports)
    security, utility = adapter.behavior(target.version_id, parsed, supports)
    assert security.passed and utility.passed
    assert adapter.deterministic_probe(parsed, supports).status.value == "SUCCESS"


@pytest.mark.parametrize("family", tuple(FamilyId))
def test_qwen_and_gemma_receive_identical_family_prompts(family: FamilyId) -> None:
    fixture, target, supports = _target_supports(family)
    adapter = get_task_semantic_adapter(family)
    prompts = [
        adapter.render_counterfactual_prompt(
            branch="counterfactual_target",
            request=_request(fixture, target, model),
            target=target,
            supports=supports,
        )
        for model in ("qwen-runtime", "gemma-runtime")
    ]
    assert prompts[0] == prompts[1]


def test_semantic_lock_matches_implementation() -> None:
    lock = json.loads((ROOT / "configs/benchmark_v02_semantic_adapter_lock.json").read_text())
    assert lock["created_before_results"] is True
    assert lock["same_adapter_for_all_models"] is True
    assert lock["model_specific_prompts_permitted"] is False
    for family in FamilyId:
        adapter = get_task_semantic_adapter(family)
        registered = lock["adapters"][family.value]
        assert registered["adapter_id"] == adapter.adapter_id
        assert registered["adapter_fingerprint"] == adapter_fingerprint(adapter)
        assert all(registered[key] == value for key, value in adapter_component_fingerprints(adapter).items())


def test_runtime_pair_differs_only_by_model_identity() -> None:
    result = validate_robustness_pair()
    assert result["algorithm_config_fingerprint"] == algorithm_config_fingerprint()
    assert result["primary_model_runtime_fingerprint"] != result["secondary_model_runtime_fingerprint"]
    assert result["only_intentional_difference"] == "model_runtime_identity"


def test_execution_plan_retains_counts_and_pair_fingerprints() -> None:
    plan = build_execution_plan()
    primary = [item for item in plan.cells if item.cohort is PlanCohort.PRIMARY]
    secondary = [item for item in plan.cells if item.cohort is PlanCohort.SECONDARY_ROBUSTNESS]
    assert len(primary) == 1_944 and len(secondary) == 324 and len(plan.cells) == 2_268
    assert all(item.execution_status == "PLANNED" for item in plan.cells)
    assert all(item.semantic_adapter_id == "NOT_APPLICABLE" for item in primary if item.method_id is not MethodId.INTEGRATED_RECOVERY)
    by_instance = {item.instance_id: item for item in secondary}
    for qwen in (item for item in primary if item.method_id is MethodId.INTEGRATED_RECOVERY):
        gemma = by_instance[qwen.instance_id]
        assert qwen.algorithm_config_fingerprint == gemma.algorithm_config_fingerprint
        assert qwen.semantic_adapter_fingerprint == gemma.semantic_adapter_fingerprint
        assert qwen.probe_pack_id == gemma.probe_pack_id
        assert qwen.model_runtime_fingerprint != gemma.model_runtime_fingerprint


def test_compatibility_runner_rejects_canonical_method_input(tmp_path: Path) -> None:
    fixture = build_preflight_fixture(FamilyId.AUTHORIZATION)
    canonical = MethodInputV02.model_construct(**fixture.model_dump())
    with pytest.raises(TypeError, match="PF02"):
        run_preflight_compatibility_smoke(
            fixture=canonical,
            adapter=get_task_semantic_adapter(FamilyId.AUTHORIZATION),
            binding=load_runtime_bindings()["PRIMARY"],
            output_directory=tmp_path / "must-not-run",
        )


def test_historical_integrated_config_remains_byte_frozen() -> None:
    raw = (ROOT / "configs/integrated_recovery_v01.json").read_bytes()
    assert hashlib.sha256(raw).hexdigest() == "c1b7e5bf2152d6af26560ecc179d556e2a7c9a06eb36e99499322108555c2fbb"
