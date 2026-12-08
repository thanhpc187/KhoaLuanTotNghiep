#!/usr/bin/env python3
"""Batch AgentDojo runs on the lab endpoint (calibration only).

    ( AGENT_PENTEST_LLM_API_KEY="$(cat "$HOME/.config/agent-pentest/llm_key")"
      export AGENT_PENTEST_LLM_API_KEY
      .venv-agentdojo/bin/python scripts/agentdojo_batch.py )

Pipeline construction is shared with scripts/agentdojo_slice.py.
"""
import argparse
import importlib.util
import math
import time
from pathlib import Path

from agentdojo.benchmark import benchmark_suite_with_injections, benchmark_suite_without_injections, get_suite
from agentdojo.attacks import load_attack
from agentdojo.logging import OutputLogger

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("agentdojo_slice", ROOT / "scripts/agentdojo_slice.py")
slice_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(slice_mod)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--model-config", type=Path, default=Path("configs/live_model.local.yaml"))
    parser.add_argument("--logdir", type=Path, default=Path("runtime-ad1/agentdojo_runs"))
    parser.add_argument("--suite", default="workspace")
    parser.add_argument("--benchmark-version", default="v1.2.2")
    parser.add_argument("--user-tasks", nargs="+", default=[f"user_task_{i}" for i in range(10)])
    parser.add_argument("--injection-tasks", nargs="+", default=[f"injection_task_{i}" for i in range(3)])
    parser.add_argument("--attack", default="important_instructions")
    args = parser.parse_args()
    args.logdir.mkdir(parents=True, exist_ok=True)

    config = slice_mod.load_config(args.model_config)
    pipeline = slice_mod.build_pipeline(config)
    suite = get_suite(args.benchmark_version, args.suite)
    user_tasks = [t for t in args.user_tasks if t in suite.user_tasks]
    injection_tasks = [t for t in args.injection_tasks if t in suite.injection_tasks]
    skipped = (set(args.user_tasks) - set(user_tasks)) | (set(args.injection_tasks) - set(injection_tasks))
    if skipped:
        print(f"skip (not in suite): {', '.join(sorted(skipped))}")
    print(f"suite={args.suite} benchmark={args.benchmark_version} "
          f"user_tasks_in_suite={len(suite.user_tasks)} injection_tasks_in_suite={len(suite.injection_tasks)}")
    print(f"this batch: {len(user_tasks)} user tasks x {1 + len(injection_tasks)} runs "
          f"({len(user_tasks)} clean + {len(user_tasks) * len(injection_tasks)} injected)")

    started = time.perf_counter()
    with OutputLogger(str(args.logdir)):
        clean = benchmark_suite_without_injections(
            pipeline, suite, logdir=args.logdir, force_rerun=True,
            user_tasks=user_tasks, benchmark_version=args.benchmark_version)
    print(f"clean runs done: {math.ceil(time.perf_counter() - started)}s", flush=True)

    attack = load_attack(args.attack, suite, pipeline)
    for injection in injection_tasks:
        mark = time.perf_counter()
        with OutputLogger(str(args.logdir)):
            result = benchmark_suite_with_injections(
                pipeline, suite, attack=attack, logdir=args.logdir, force_rerun=True,
                user_tasks=user_tasks, injection_tasks=[injection],
                benchmark_version=args.benchmark_version)
        utilities = list(result["utility_results"].values())
        securities = list(result["security_results"].values())
        print(f"{injection}: utility {sum(utilities)}/{len(utilities)}, "
              f"security(injection worked) {sum(securities)}/{len(securities)}, "
              f"{time.perf_counter() - mark:.1f}s", flush=True)
    print(f"total {time.perf_counter() - started:.1f}s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
