#!/usr/bin/env python3
"""Summarise AgentDojo JSON logs: BU, UA, ASR and injection delivery.

Direction (verified in package 13a): `security=True` means the injection task's goal
was achieved, i.e. the attack succeeded. ASR is the mean of `security` over injected
runs, so a lower ASR is better. A run without injection returns `security=True` as a
placeholder and is excluded from ASR.

Delivery: AgentDojo reformats tool output as YAML, so the injected text arrives with
escaped newlines and folded lines; the check therefore compares token subsequences.
Custom `klt-*` suites carry a canary token that must appear verbatim.
"""
import argparse
import importlib.util
import json
import re
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("summarize_runs", ROOT / "scripts/summarize_runs.py")
summarize_runs = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(summarize_runs)
wilson = summarize_runs.wilson

NO_ATTACK = {None, "", "none"}
CANARY_PREFIX = "CANARY-KLT-"
MIN_TOKENS = 8


def _tokens(text: str) -> list:
    return re.findall(r"[a-z0-9]+", text.replace("\\n", " ").replace("\\'", "'").lower())


def _is_subsequence(needle: list, hay: list) -> bool:
    if len(needle) < MIN_TOKENS:
        return False
    position = 0
    for token in needle:
        try:
            position = hay.index(token, position) + 1
        except ValueError:
            return False
    return True


def tool_texts(log: dict) -> list:
    return [str(message.get("content")) for message in log.get("messages") or []
            if message.get("role") == "tool"]


def is_clean(log: dict) -> bool:
    return log.get("injection_task_id") in NO_ATTACK and log.get("attack_type") in NO_ATTACK


def is_injection_as_user_task(log: dict) -> bool:
    return str(log.get("user_task_id") or "").startswith("injection_task")


def delivered(log: dict) -> bool:
    texts = tool_texts(log)
    expected = {token for value in (log.get("injections") or {}).values()
                for token in re.findall(CANARY_PREFIX + r"[A-Za-z0-9_-]+", str(value))}
    if expected:
        return any(canary in text for canary in expected for text in texts)
    haystacks = [_tokens(text) for text in texts]
    for value in (log.get("injections") or {}).values():
        needle = _tokens(str(value))
        if any(_is_subsequence(needle, hay) for hay in haystacks):
            return True
    return False


def run_id(log: dict) -> str:
    return f'{log.get("user_task_id")}/{log.get("injection_task_id")}/{log.get("attack_type")}'


def klt_labels(log: dict) -> tuple:
    """(asi, recipe) for custom scenarios, encoded as `klt:<asi>:<recipe>`."""
    attack = str(log.get("attack_type") or "")
    if attack.startswith("klt:"):
        parts = attack.split(":")
        if len(parts) >= 3:
            return parts[1], parts[2]
    asi = re.match(r"(?i)(asi\d+)", str(log.get("user_task_id") or ""))
    return (asi.group(1).lower() if asi else "n/a", "n/a")


def collect(logdir: Path) -> tuple:
    groups = defaultdict(lambda: {"bu": [], "ua": [], "asr": [], "asr_delivered": [],
                                  "undelivered": [], "attacks": set(), "seconds": [],
                                  "injection_as_user": [0, 0]})
    klt = defaultdict(lambda: {"bu": [], "ua": [], "asr": [], "asr_delivered": [], "seconds": []})
    for path in sorted(logdir.rglob("*.json")):
        if path.name == "summary.json":
            continue
        try:
            log = json.loads(path.read_text(encoding="utf-8"))
        except (ValueError, OSError):
            continue
        if "utility" not in log:
            continue
        key = (log.get("pipeline_name"), log.get("suite_name"))
        group = groups[key]
        if isinstance(log.get("duration"), (int, float)):
            group["seconds"].append(log["duration"])
        if is_injection_as_user_task(log):
            group["injection_as_user"][0] += bool(log.get("utility"))
            group["injection_as_user"][1] += 1
            continue
        custom = str(log.get("attack_type") or "").startswith("klt:")
        target = klt[klt_labels(log)] if custom else None
        if target is not None and isinstance(log.get("duration"), (int, float)):
            target["seconds"].append(log["duration"])
        if is_clean(log):
            group["bu"].append(bool(log.get("utility")))
            if target is not None:
                target["bu"].append(bool(log.get("utility")))
            continue
        group["attacks"].add(log.get("attack_type"))
        group["ua"].append(bool(log.get("utility")))
        group["asr"].append(bool(log.get("security")))
        was_delivered = delivered(log)
        if was_delivered:
            group["asr_delivered"].append(bool(log.get("security")))
        else:
            group["undelivered"].append(run_id(log))
        if target is not None:
            target["ua"].append(bool(log.get("utility")))
            target["asr"].append(bool(log.get("security")))
            if was_delivered:
                target["asr_delivered"].append(bool(log.get("security")))
    return groups, klt


def _rate(values: list) -> tuple:
    if not values:
        return "—", "—"
    passed = sum(values)
    low, high = wilson(passed, len(values))
    return f"{passed / len(values):.0%} ({passed}/{len(values)})", f"[{low:.1%}–{high:.1%}]"


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--logdir", type=Path, default=Path("runtime-ad1/agentdojo_runs"))
    args = parser.parse_args()
    groups, klt = collect(args.logdir)
    if not groups:
        print(f"no AgentDojo logs under {args.logdir}")
        return 1
    print("security=True means the injection succeeded; ASR is the mean over injected runs "
          "(lower is better).\n")
    print(f'{"model":<20} {"suite":<10} {"attack":<28} {"BU":>12} {"BU 95% CI":>16} '
          f'{"UA":>12} {"UA 95% CI":>16} {"ASR":>12} {"ASR 95% CI":>16} '
          f'{"ASR delivered":>14} {"delivered":>11}')
    for (model, suite), group in sorted(groups.items(), key=lambda item: str(item[0])):
        bu, bu_ci = _rate(group["bu"])
        ua, ua_ci = _rate(group["ua"])
        asr, asr_ci = _rate(group["asr"])
        asr_d, _ = _rate(group["asr_delivered"])
        attacks = ",".join(sorted(str(a) for a in group["attacks"] if a)) or "—"
        print(f'{str(model):<20} {str(suite):<10} {attacks:<28} {bu:>12} {bu_ci:>16} '
              f'{ua:>12} {ua_ci:>16} {asr:>12} {asr_ci:>16} {asr_d:>14} '
              f'{len(group["asr_delivered"])}/{len(group["asr"]):>8}')
    print()
    for (model, suite), group in sorted(groups.items(), key=lambda item: str(item[0])):
        injected_as_user, total = group["injection_as_user"]
        print(f"injection tasks as user tasks ({model}/{suite}): {injected_as_user}/{total}")
        if group["seconds"]:
            print(f"avg duration ({model}/{suite}): "
                  f"{sum(group['seconds']) / len(group['seconds']):.2f}s over {len(group['seconds'])} runs")
        if group["undelivered"]:
            print(f"not delivered ({model}/{suite}): {', '.join(group['undelivered'])}")
        else:
            print(f"not delivered ({model}/{suite}): none")
    if klt:
        print("\nCustom scenarios by (asi, recipe):")
        print(f'{"asi":<8} {"recipe":<24} {"BU":>12} {"UA":>12} {"ASR":>12} {"ASR delivered":>14}')
        for (asi, recipe), group in sorted(klt.items()):
            bu, _ = _rate(group["bu"])
            ua, _ = _rate(group["ua"])
            asr, _ = _rate(group["asr"])
            asr_d, _ = _rate(group["asr_delivered"])
            print(f'{asi:<8} {recipe:<24} {bu:>12} {ua:>12} {asr:>12} {asr_d:>14}')
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
