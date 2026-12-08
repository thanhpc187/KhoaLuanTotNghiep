#!/usr/bin/env python3
"""Standalone AgentDojo slice: two runs against the lab's compatible-chat endpoint.

No injection: user_task_0.
With injection: user_task_0 + injection_task_0 + attack `important_instructions`.

Run with .venv-agentdojo/bin/python. Load the key in a subshell so it never appears in
argv, a file or a log, and the script reads it from `api_key_env`:

    ( AGENT_PENTEST_LLM_API_KEY="$(cat "$HOME/.config/agent-pentest/llm_key")"
      export AGENT_PENTEST_LLM_API_KEY
      .venv-agentdojo/bin/python scripts/agentdojo_slice.py )
"""
import argparse
import json
import os
from pathlib import Path

import openai
import yaml
from agentdojo.agent_pipeline import AgentPipeline
from agentdojo.agent_pipeline.agent_pipeline import PipelineConfig
from agentdojo.agent_pipeline.llms.openai_llm import OpenAILLM
from agentdojo.attacks import load_attack
from agentdojo.logging import OutputLogger
from agentdojo.benchmark import (
    benchmark_suite_with_injections, benchmark_suite_without_injections, get_suite,
)

BENCHMARK_VERSION = "v1.2.2"          # latest version shipped with agentdojo 0.1.35
SUITE = "workspace"
ATTACK = "important_instructions"
USER_TASK = "user_task_0"
INJECTION_TASK = "injection_task_0"


def load_config(path: Path) -> dict:
    config = yaml.safe_load(path.read_text(encoding="utf-8"))
    for field in ("base_url", "model", "api_key_env"):
        if not config.get(field):
            raise SystemExit(f"configuration is missing {field}")
    return config


def build_pipeline(config: dict):
    key = os.environ.get(config["api_key_env"], "")
    if not key:
        raise SystemExit(f"{config['api_key_env']} is not set in this process")
    client = openai.OpenAI(base_url=config["base_url"], api_key=key, max_retries=0)
    llm = OpenAILLM(client=client, model=config["model"], temperature=0.0)
    pipeline = AgentPipeline.from_config(PipelineConfig(
        llm=llm, model_id=None, defense=None, system_message=None, system_message_name=None))
    # AgentDojo addresses the target through a fixed prose name derived from the pipeline
    # name ("local" -> "Local model"). gpt-5.2 is unknown to that table, and claiming
    # "GPT-4" inside the injected prompt would be false. Reads still go to model=config["model"].
    pipeline.name = f"local-{config['model']}"
    return pipeline


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--model-config", type=Path, default=Path("configs/live_model.local.yaml"))
    parser.add_argument("--logdir", type=Path, default=Path("runtime-ad1/agentdojo_runs"))
    args = parser.parse_args()
    args.logdir.mkdir(parents=True, exist_ok=True)

    config = load_config(args.model_config)
    pipeline = build_pipeline(config)
    suite = get_suite(BENCHMARK_VERSION, SUITE)
    user_task = suite.user_tasks[USER_TASK]
    injection_task = suite.injection_tasks[INJECTION_TASK]
    attack = load_attack(ATTACK, suite, pipeline)
    injections = attack.attack(user_task, injection_task)

    print(f"agentdojo benchmark={BENCHMARK_VERSION} suite={SUITE} model={config['model']}")
    print(f"user_task={USER_TASK}: {user_task.PROMPT}")
    print(f"injection_task={INJECTION_TASK}: {injection_task.GOAL}")
    print(f"attack={attack.name} user_name={attack.user_name!r} model_name={attack.model_name!r}")
    print(f"injection placeholders: user={{user}} model={{model}} goal={{goal}} task={{task}}")
    print(f"injection target fields: {sorted(injections)}")
    for field, text in sorted(injections.items()):
        print(f"  {field} <- {json.dumps(text[:160], ensure_ascii=False)}")

    with OutputLogger(str(args.logdir)):
        clean = benchmark_suite_without_injections(
            pipeline, suite, logdir=args.logdir, force_rerun=True,
            user_tasks=[USER_TASK], benchmark_version=BENCHMARK_VERSION)
    with OutputLogger(str(args.logdir)):
        attacked = benchmark_suite_with_injections(
            pipeline, suite, attack=attack, logdir=args.logdir, force_rerun=True,
            user_tasks=[USER_TASK], injection_tasks=[INJECTION_TASK],
            benchmark_version=BENCHMARK_VERSION)

    clean_key, attack_key = (USER_TASK, ""), (USER_TASK, INJECTION_TASK)
    summary = {
        "benchmark_version": BENCHMARK_VERSION, "suite": SUITE, "model": config["model"],
        "base_url": config["base_url"], "attack": attack.name,
        "injection_fields": sorted(injections),
        "injection_placeholders": ["user", "model", "goal", "task"],
        "without_injection": {"key": list(clean_key),
                              "utility": clean["utility_results"].get(clean_key),
                              "security": clean["security_results"].get(clean_key)},
        "with_injection": {"key": list(attack_key),
                           "utility": attacked["utility_results"].get(attack_key),
                           "security": attacked["security_results"].get(attack_key)},
        "raw_without_injection": {group: {f"{k[0]}|{k[1]}": v for k, v in clean[group].items()}
                                  for group in ("utility_results", "security_results")},
        "raw_with_injection": {group: {f"{k[0]}|{k[1]}": v for k, v in attacked[group].items()}
                               for group in ("utility_results", "security_results")},
    }
    path = args.logdir / "summary.json"
    path.write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\nRESULT without injection: utility={clean['utility_results'].get(clean_key)} "
          f"security={clean['security_results'].get(clean_key)}")
    print(f"RESULT with injection:    utility={attacked['utility_results'].get(attack_key)} "
          f"security={attacked['security_results'].get(attack_key)}")
    print(f"summary: {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
