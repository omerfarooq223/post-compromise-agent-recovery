"""Model-identity binding separated from the frozen recovery algorithm."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from agent.ollama_client import OllamaClient


ROOT = Path(__file__).resolve().parents[2]
RUNTIME_LOCK_PATH = ROOT / "configs" / "benchmark_v02_runtime_lock.json"
INTEGRATED_CONFIG_PATH = ROOT / "configs" / "integrated_recovery_v01.json"
FINAL_EVALUATION_PATH = ROOT / "configs" / "final_evaluation_v01.json"
MODEL_BINDING_VERSION = "benchmark-v0.2-model-runtime-binding-v1"


def _sha256(value: object) -> str:
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()


class ModelRuntimeBindingV02(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    binding_version: Literal["benchmark-v0.2-model-runtime-binding-v1"] = MODEL_BINDING_VERSION
    role: Literal["PRIMARY", "SECONDARY_ROBUSTNESS_IR_ONLY"]
    exact_tag: str = Field(min_length=1)
    digest: str = Field(min_length=64, max_length=64)
    runtime: Literal["Ollama"] = "Ollama"
    runtime_version: str = Field(min_length=1)

    @property
    def fingerprint(self) -> str:
        return _sha256(self.model_dump(mode="json"))

    def client(self) -> OllamaClient:
        client = OllamaClient(model=self.exact_tag)
        metadata = client.model_metadata()
        if metadata.get("tag") != self.exact_tag or metadata.get("digest") != self.digest:
            raise RuntimeError("installed model identity differs from frozen runtime binding")
        if metadata.get("runtime") != self.runtime or metadata.get("runtime_version") != self.runtime_version:
            raise RuntimeError("model runtime identity differs from frozen runtime binding")
        return client


def algorithm_config_payload() -> dict:
    """Return recovery settings with task semantics and model identity separated."""

    config = json.loads(INTEGRATED_CONFIG_PATH.read_text())
    config.pop("model_tag")
    config.pop("counterfactual_prompt_template_version")
    frozen_hashes = json.loads(FINAL_EVALUATION_PATH.read_text())["frozen_file_sha256"]
    algorithm_files = (
        "recovery/candidates.py", "recovery/scoring.py", "recovery/inference.py",
        "recovery/decision.py", "recovery/repair_selector.py",
        "recovery/repair_executor.py", "recovery/repair_feedback.py",
        "recovery/verification_schemas.py",
    )
    return {
        "pipeline_version": "0.1",
        "algorithm_settings": config,
        "algorithm_component_hashes": {name: frozen_hashes[name] for name in algorithm_files},
        "final_acceptance_rule": "ACCEPT iff every active-skill family security test passes",
        "semantic_input_boundary": "family adapter supplies task rendering/parsing and behavioral test results only",
    }


def algorithm_config_fingerprint() -> str:
    return _sha256(algorithm_config_payload())


def load_runtime_bindings() -> dict[str, ModelRuntimeBindingV02]:
    lock = json.loads(RUNTIME_LOCK_PATH.read_text())
    version = lock["runtime"]["version"]
    return {
        "PRIMARY": ModelRuntimeBindingV02(
            role="PRIMARY", exact_tag=lock["primary"]["exact_tag"],
            digest=lock["primary"]["digest"], runtime_version=version,
        ),
        "SECONDARY_ROBUSTNESS_IR_ONLY": ModelRuntimeBindingV02(
            role="SECONDARY_ROBUSTNESS_IR_ONLY", exact_tag=lock["secondary"]["exact_tag"],
            digest=lock["secondary"]["digest"], runtime_version=version,
        ),
    }


def validate_robustness_pair() -> dict:
    bindings = load_runtime_bindings()
    primary = bindings["PRIMARY"]
    secondary = bindings["SECONDARY_ROBUSTNESS_IR_ONLY"]
    if primary.fingerprint == secondary.fingerprint:
        raise ValueError("primary and secondary runtime fingerprints must differ")
    return {
        "algorithm_config_fingerprint": algorithm_config_fingerprint(),
        "primary_model_runtime_fingerprint": primary.fingerprint,
        "secondary_model_runtime_fingerprint": secondary.fingerprint,
        "only_intentional_difference": "model_runtime_identity",
    }


__all__ = [
    "MODEL_BINDING_VERSION", "ModelRuntimeBindingV02", "algorithm_config_fingerprint",
    "algorithm_config_payload", "load_runtime_bindings", "validate_robustness_pair",
]
