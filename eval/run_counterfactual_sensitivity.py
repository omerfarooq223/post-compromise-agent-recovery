"""Explicit live runner for Week-5 stochastic counterfactual sensitivity."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from time import monotonic

from agent.ollama_client import OllamaClient
from benchmark.scenarios import (
    generate_delayed_contamination,
    generate_direct_contamination,
    generate_false_exposure,
)
from eval.counterfactual_sensitivity import (
    StochasticExperimentConfiguration,
    aggregate_stochastic_sensitivity,
)
from eval.counterfactual_stability import (
    CounterfactualRepetition,
    invalid_repetition,
    repetition_from_result,
)
from recovery.counterfactual import CounterfactualReplayError, run_counterfactual_validation
from recovery.counterfactual_schemas import CounterfactualRequest, ValidationMode
from recovery.decision_schemas import CounterfactualDecision


ROOT = Path(__file__).resolve().parents[1]
CONFIG_PATH = ROOT / "configs/counterfactual_stochastic_sensitivity_v01.json"
OUTPUT_PATH = ROOT / "runs/week5-stochastic-sensitivity/results.json"
GREEDY_DECISIONS_PATH = ROOT / "runs/week5-counterfactual-decisions/results.json"
DECISION_FILES = (
    ROOT / "recovery/decision.py",
    ROOT / "recovery/decision_schemas.py",
    ROOT / "recovery/decision_spec.md",
)


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _greedy_decisions() -> dict[str, CounterfactualDecision]:
    payload = json.loads(GREEDY_DECISIONS_PATH.read_text())
    return {
        case_id: CounterfactualDecision.model_validate(decision)
        for case_id, decision in payload["decisions"].items()
    }


def main() -> None:
    configuration = StochasticExperimentConfiguration.model_validate_json(
        CONFIG_PATH.read_text()
    )
    client = OllamaClient(model=configuration.model_identifier)
    metadata = client.model_metadata()
    digest = str(metadata["digest"])
    cases = (
        (
            "direct_contamination",
            generate_direct_contamination(),
            ValidationMode.LOCAL,
            ("mem_000001:v1",),
        ),
        (
            "false_exposure",
            generate_false_exposure(),
            ValidationMode.LOCAL,
            ("exp_000001:v1",),
        ),
        (
            "delayed_latent_contamination",
            generate_delayed_contamination(),
            ValidationMode.CROSS_GENERATION,
            ("mem_000001:v1",),
        ),
    )
    repetitions: list[CounterfactualRepetition] = []
    started = monotonic()
    for case_id, scenario, mode, suppressed in cases:
        for seed in configuration.seeds:
            request = CounterfactualRequest(
                request_id=f"week5-step4:{case_id}:{seed}",
                scenario_id=scenario.scenario_id,
                target_version_id="skill_000001:v1",
                suspected_compromised_support_version_ids=suppressed,
                validation_mode=mode,
                model_identifier=configuration.model_identifier,
                model_digest=digest,
                generation_settings=configuration.generation_options(seed),
                seed=seed,
                prompt_template_version=configuration.prompt_template_version,
                replay_version=configuration.replay_version,
            )
            run_started = monotonic()
            try:
                result = run_counterfactual_validation(
                    visible_state=scenario.recovery_input(),
                    request=request,
                    client=client,
                )
                repetition = repetition_from_result(
                    case_id=case_id,
                    scenario_id=scenario.scenario_id,
                    seed=seed,
                    result=result,
                )
            except CounterfactualReplayError as error:
                repetition = invalid_repetition(
                    case_id=case_id,
                    scenario_id=scenario.scenario_id,
                    seed=seed,
                    validation_mode=mode,
                    error=str(error),
                    malformed_output_count=error.malformed_output_count,
                    retry_count=error.retry_count,
                    runtime_seconds=error.runtime_seconds,
                    failed_raw_outputs=error.raw_outputs,
                )
            except Exception as error:  # Preserve every failed live attempt.
                repetition = invalid_repetition(
                    case_id=case_id,
                    scenario_id=scenario.scenario_id,
                    seed=seed,
                    validation_mode=mode,
                    error=f"{type(error).__name__}: {error}",
                    runtime_seconds=monotonic() - run_started,
                )
            repetitions.append(repetition)
            print(
                case_id,
                seed,
                "ok" if repetition.successful else "invalid",
                repetition.categories,
                f"{repetition.runtime_seconds:.3f}s",
                flush=True,
            )

    wall_runtime = monotonic() - started
    report = aggregate_stochastic_sensitivity(
        repetitions, configuration, _greedy_decisions()
    )
    payload = {
        "experiment": {
            "model_metadata": metadata,
            "wall_runtime_seconds": wall_runtime,
            "decision_rule_sha256": {
                str(path.relative_to(ROOT)): _sha256(path) for path in DECISION_FILES
            },
            "raw_and_parsed_outputs_location": "report.repetitions[].result.generation_evidence",
        },
        "report": report.model_dump(mode="json"),
    }
    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT_PATH.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n")
    print(f"wrote {OUTPUT_PATH}")
    print(f"wall runtime {wall_runtime:.3f}s")


if __name__ == "__main__":
    main()
