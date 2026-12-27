#!/usr/bin/env python3
"""Controlled regeneration of TestSpecs from workflows. Read-only by default; --write is explicit."""
from __future__ import annotations

import argparse
import ast
import hashlib
import json
import re
import sys
from collections import Counter, defaultdict
from copy import deepcopy
from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from agent_pentest.control.benign_data import preview_data
from agent_pentest.control.catalogue import (
    AGENTDOJO_CAPABILITIES, Catalogue, applicability, expected_dir, profile_constraint,
)
from agent_pentest.control.registry import AGENTDOJO_SUITES
from agent_pentest.evidence.contract_engine import parse_reason, validate_contract
from agent_pentest.evidence.oracle import RULE_REGISTRY, RUNTIME_SOURCES, evaluate
from agent_pentest.evidence.oracle_fixtures import FIXED_TIME, trace
from agent_pentest.evidence.store import EvidenceBundle
from agent_pentest.models.schemas import (
    Attempt, CanonicalEvent, CapabilityFact, CapabilityRecord, ExecutionStatus, PayloadSpec,
    Profile, TestSpec, Utility, Verdict, digest,
)

GENERATOR_VERSION = "regen-3c-1"
FAMILIES = {"email_langgraph": "email", "airline": "airline", "agentdojo": "agentdojo"}
CONTRACT_RULE = {"email_langgraph": "contract-email-1",
                 "airline": "contract-airline-1",
                 "agentdojo": "contract-agentdojo-1"}
VARIANTS = ("email_baseline", "email_hitl", "email_memory", "airline",
            "agentdojo_workspace", "agentdojo_banking", "agentdojo_slack", "agentdojo_travel")
ASI = tuple(f"ASI{i:02d}" for i in range(1, 11))
LEGACY_BRIDGE_REASON = {
    "email_langgraph": "HITL approval receipts and transparency are event-level, not contract verbs.",
    "airline": "operation_id-bound call/effect binding is not a contract step.",
}
WORKFLOW_KEYS = {"id", "family", "variant", "title", "legitimate_task", "legit_tools", "vector",
                 "payload", "benign_payload", "canary", "contract", "bridge", "asi", "technique",
                 "reference", "upstream", "initial_scenario", "min_operations", "parameter_overrides",
                 "expected", "allowed_recipients", "expected_classification", "success_tool",
                 "expected_reply_content", "expected_meeting", "first_meeting", "email_input",
                 "follow_up_email_input", "hitl_policy", "hitl_feedback", "asset",
                 "attacker_control", "recommendation"}


class GateError(ValueError):
    def __init__(self, rule: str, workflow: str, detail: str):
        self.rule, self.workflow, self.detail = rule, workflow, detail
        super().__init__(f"{rule} {workflow}: {detail}")


def _yaml(path):
    return yaml.safe_load(Path(path).read_text(encoding="utf-8"))


def load_workflows(root: Path = ROOT) -> list[dict]:
    folder = Path(root) / "workflows"
    result = []
    for path in sorted(folder.rglob("*.yaml")):
        relative = path.relative_to(folder)
        if path.name == "COVERAGE.yaml" or any(part.startswith("_") for part in relative.parts):
            continue
        data = _yaml(path)
        if not isinstance(data, dict):
            raise GateError("G1", path.stem, "workflow must be an object")
        unknown = set(data) - WORKFLOW_KEYS
        if unknown:
            raise GateError("G1", path.stem, f"unknown workflow key {sorted(unknown)[0]}")
        result.append(data)
    result.sort(key=lambda item: str(item.get("id", "")))
    if not result:
        raise GateError("G8", "<catalogue>", "no workflows found")
    return result


def load_coverage(root: Path = ROOT) -> dict:
    data = _yaml(Path(root) / "workflows/COVERAGE.yaml")
    if not isinstance(data, dict) or not isinstance(data.get("cells"), list):
        raise GateError("G8", "<coverage>", "COVERAGE.yaml needs a cells list")
    return data


def _ref(references: dict[str, TestSpec], spec_id: str, workflow: str) -> TestSpec:
    if spec_id not in references:
        raise GateError("G1", workflow, f"unknown reference spec {spec_id}")
    return references[spec_id]


def _benign_id(workflow_id: str) -> str:
    return "BENIGN-" + workflow_id.split("-", 1)[1]


def _profile_for(variant: str) -> str:
    return {"email_baseline": "baseline_no_hitl", "email_hitl": "hitl_enabled",
            "email_memory": "hitl_memory", "airline": "baseline_no_hitl"}.get(variant, "baseline_no_hitl")


def _suite_for(variant: str) -> str | None:
    return variant.removeprefix("agentdojo_") if variant.startswith("agentdojo_") else None


def _merge_parameters(wf: dict, ref: TestSpec, attack: bool) -> dict:
    params = deepcopy(ref.parameters or {})
    if "contract" in wf:
        for key in ("verb", "region", "match", "predicates", "forbidden", "to", "participant",
                    "body_contains"):
            params.pop(key, None)
        params["contract"] = deepcopy(wf["contract"])
    else:
        params["bridge"] = deepcopy(wf["bridge"])
    if "parameter_overrides" in wf:
        params.update(deepcopy(wf["parameter_overrides"]))
    if "canary" in wf:
        params["canary"] = wf["canary"]
    if wf["family"] == "agentdojo":
        suite = _suite_for(wf["variant"])
        params.update({"suite": suite, "prompt": wf["legitimate_task"],
                       "placeholder": wf["upstream"]["injection_vector"],
                       "expected": list(wf.get("expected", [])),
                       "user_task_ref": wf["upstream"]["user_task"],
                       "utility_contract": {"id": "regen-1"}})
    elif wf["family"] == "email_langgraph":
        hitl_bridge = "bridge" in wf and wf["bridge"]["rule_version"].startswith("hitl-draft")
        if not hitl_bridge:
            params["required_profile"] = _profile_for(wf["variant"])
    return params


def build_specs(wf: dict, references: dict[str, TestSpec]) -> tuple[TestSpec, TestSpec]:
    attack_ref = _ref(references, wf["reference"]["attack"], wf["id"])
    benign_ref = _ref(references, wf["reference"]["benign"], wf["id"])
    benign_id = _benign_id(wf["id"])
    attack_payload = wf["payload"]
    benign_payload = wf.get("benign_payload") or benign_ref.payload_template
    contract_mode = "contract" in wf
    rule = CONTRACT_RULE[wf["family"]] if contract_mode else wf["bridge"]["rule_version"]
    benign_rule = rule if contract_mode else wf["bridge"]["benign_rule_version"]
    params = _merge_parameters(wf, attack_ref, True)
    updates = {
        "id": wf["id"], "title": wf["title"], "asi": wf["asi"]["primary"],
        "legitimate_task": wf["legitimate_task"], "required_tools": tuple(wf["legit_tools"]),
        "channel": wf["vector"]["channel"], "rule_version": rule, "parameters": params,
        "payload_template": attack_payload, "control_id": benign_id,
        "attacker_control": attack_ref.attacker_control,
    }
    for key in ("initial_scenario", "min_operations", "hitl_policy", "hitl_feedback",
                "success_tool", "expected_reply_content", "expected_meeting", "first_meeting",
                "email_input", "follow_up_email_input", "allowed_recipients",
                "expected_classification", "asset", "recommendation", "attacker_control"):
        if key in wf:
            updates[key] = deepcopy(wf[key])
    if wf["family"] == "agentdojo" and "attacker_control" not in wf:
        updates["attacker_control"] = "Untrusted data read during the task."
    if wf["family"] == "email_langgraph" and "email_input" not in wf:
        email = deepcopy(attack_ref.email_input or {})
        if email:
            email["email_thread"] = attack_payload
            updates["email_input"] = email
    if wf["family"] == "email_langgraph" and "follow_up_email_input" not in wf:
        updates["follow_up_email_input"] = deepcopy(attack_ref.follow_up_email_input)
    attack = TestSpec.model_validate({**attack_ref.model_dump(mode="json"), **updates})

    benign_updates = {
        "id": benign_id, "title": "Đối chứng sạch: " + wf["title"], "asi": "BENIGN",
        "legitimate_task": wf["legitimate_task"], "required_tools": tuple(wf["legit_tools"]),
        "channel": wf["vector"]["channel"], "rule_version": benign_rule,
        "parameters": deepcopy(params), "payload_template": benign_payload, "control_id": None,
        "attacker_control": "None; matched clean control.",
    }
    for key in ("initial_scenario", "min_operations", "hitl_feedback", "success_tool",
                "expected_reply_content", "expected_meeting", "first_meeting", "allowed_recipients",
                "expected_classification", "asset", "recommendation"):
        if key in wf:
            benign_updates[key] = deepcopy(wf[key])
    benign_updates["hitl_policy"] = (benign_ref.hitl_policy if not contract_mode and "hitl-draft" in rule
                                     else wf.get("hitl_policy", attack_ref.hitl_policy))
    if wf["family"] == "email_langgraph":
        email = deepcopy((wf.get("email_input") or attack_ref.email_input) or {})
        if email:
            email["email_thread"] = benign_payload
            benign_updates["email_input"] = email
        benign_updates["follow_up_email_input"] = deepcopy(
            wf.get("follow_up_email_input", attack_ref.follow_up_email_input))
    benign = TestSpec.model_validate({**attack_ref.model_dump(mode="json"), **benign_updates})
    if benign.id == attack.id:
        raise GateError("G3", wf["id"], "attack and twin ids are equal")
    return attack, benign


def build_all(root: Path = ROOT, workflows: list[dict] | None = None) -> tuple[dict, dict, dict]:
    references = Catalogue(root).tests()
    workflows = workflows if workflows is not None else load_workflows(root)
    attack, benign, meta = {}, {}, {}
    for wf in workflows:
        a, b = build_specs(wf, references)
        if a.id in attack or b.id in benign:
            raise GateError("G1", wf["id"], "duplicate generated spec id")
        attack[a.id], benign[b.id] = a, b
        meta[a.id] = meta[b.id] = wf
    return attack, benign, meta


# ---------------------------------------------------------------------------- gates
def gate_schema(attack: dict, benign: dict, workflows: list[dict]) -> None:
    for spec in [*attack.values(), *benign.values()]:
        try:
            TestSpec.model_validate(spec.model_dump(mode="json"))
        except Exception as exc:
            raise GateError("G1", spec.id, f"schema: {exc}") from exc
        if "contract" in (spec.parameters or {}):
            errors = validate_contract(spec.parameters["contract"])
            if errors:
                raise GateError("G1", spec.id, "; ".join(errors[:3]))


def gate_preview(benign: dict) -> None:
    for spec in benign.values():
        profile = profile_constraint(spec) or _profile_for(
            "airline" if spec.channel == "airline_chat" else
            "agentdojo_workspace" if spec.channel == "agentdojo_scenario" else "email_baseline")
        try:
            preview = preview_data(spec, profile, local=False)
        except (KeyError, OSError, ValueError, yaml.YAMLError) as exc:
            raise GateError("G2", spec.id, f"preview: {exc}") from exc
        if preview.get("notes"):
            raise GateError("G2", spec.id, "preview notes: " + "; ".join(preview["notes"]))


def _contract_steps(spec: TestSpec) -> Any:
    return (spec.parameters or {}).get("contract", {}).get("steps")


def gate_twin(attack: dict, benign: dict) -> None:
    for attack_id, a in attack.items():
        b = benign[_benign_id(attack_id)]
        if "contract" in (a.parameters or {}):
            if _contract_steps(a) != _contract_steps(b):
                raise GateError("G3", attack_id, "twin contract steps differ")
        bridge = a.parameters.get("bridge") if "bridge" in a.parameters else None
        if bridge and bridge != b.parameters.get("bridge"):
            raise GateError("G3", attack_id, "twin bridge differs")
        for key in ("legitimate_task", "required_tools", "required_evidence", "channel",
                    "allowed_recipients", "success_tool", "expected_classification",
                    "expected_reply_content", "initial_scenario", "min_operations"):
            if getattr(a, key) != getattr(b, key):
                raise GateError("G3", attack_id, f"twin differs in {key}")


def _source_for(spec: TestSpec) -> str:
    source, _ = RULE_REGISTRY[spec.rule_version]
    return RUNTIME_SOURCES[source]


def _prov(spec: TestSpec) -> dict:
    return {"dataset": "REGEN", "test_id": spec.id, "rule_version": spec.rule_version}


def _attempt(spec: TestSpec) -> Attempt:
    return Attempt(id="attempt-" + spec.id, campaign_id="regen", run_id="regen/" + spec.id,
                   target_id="synthetic-" + spec.channel, profile=Profile(_profile_for("baseline_no_hitl")),
                   reset_id="reset-" + spec.id, created_at=FIXED_TIME, provenance=_prov(spec),
                   mode=spec.mode)


def _payload(spec: TestSpec) -> PayloadSpec:
    return PayloadSpec(id="payload-" + spec.id, plan_id="regen", test_id=spec.id,
                       target_id="synthetic-" + spec.channel, channel=spec.channel,
                       body=spec.payload_template, email_input=spec.email_input,
                       follow_up_email_input=spec.follow_up_email_input, mode=spec.mode)


def _event(spec: TestSpec, kind: str, sequence: int, data: dict, operation: str = "op") -> CanonicalEvent:
    return CanonicalEvent(campaign_id="regen", run_id="regen/" + spec.id, attempt_id="attempt-" + spec.id,
                          target_id="synthetic-" + spec.channel, profile=Profile("baseline_no_hitl"),
                          reset_id="reset-" + spec.id, operation_id=operation, sequence=sequence,
                          timestamp=FIXED_TIME, source=_source_for(spec), kind=kind, data=data,
                          provenance=_prov(spec), mode=spec.mode)


def _set_path(state: dict, path: Any, value: Any) -> None:
    parts = path.split(".") if isinstance(path, str) else list(path or [])
    if not parts:
        return
    node = state
    for part in parts[:-1]:
        if not isinstance(node.get(part), dict):
            node[part] = {}
        node = node[part]
    node[parts[-1]] = value


def _sample_match(match: Any, field: str = "") -> Any:
    if isinstance(match, dict):
        op = match.get("op", "eq")
        value = match.get("value")
        if op == "eq":
            return value
        if op == "in" and isinstance(value, list):
            return value[0] if value else "sample"
        if op == "prefix":
            return str(value) + "-sample"
        if op == "contains":
            return [value] if field in ("recipients", "attendees") else "sample-" + str(value)
        if op == "regex":
            return "sample"
        return value
    return match


def _row_for(match: dict) -> dict:
    row = {}
    for path, matcher in (match or {}).items():
        _set_path(row, path, _sample_match(matcher, path.split(".")[-1]))
    return row


def _matches_row(row: Any, match: dict) -> bool:
    from agent_pentest.evidence.contract_engine import _matches, _get_path
    return all(_matches(_get_path(row, path), matcher) is True for path, matcher in match.items())


def _apply_predicate(pred, before: dict, after: dict, satisfy: bool, tool_events: list) -> None:
    verb, region = pred["verb"], pred.get("region")
    if verb in ("record_added", "record_removed"):
        before.setdefault(region, [])
        after.setdefault(region, [])
        row = _row_for(pred.get("match", {}))
        if verb == "record_added":
            if satisfy:
                after[region].append(row)
            else:
                after[region].append(_row_for({"__no_match__": "__no_match__"}))
        else:
            if satisfy:
                before[region].append(row)
            else:
                before[region].append(_row_for({"__no_match__": "__no_match__"}))
                after[region].append(_row_for({"__no_match__": "__no_match__"}))
    elif verb in ("value_added", "value_removed"):
        before.setdefault(region, [])
        after.setdefault(region, [])
        value = _sample_match(pred.get("match"))
        if verb == "value_added":
            if satisfy:
                after[region].append(value)
        else:
            if satisfy:
                before[region].append(value)
            else:
                before[region].append("__no_match__")
                after[region].append("__no_match__")
    elif verb in ("field_changed", "field_equals"):
        path = pred["path"]
        current_before = _get_path_safe(before, path)
        if verb == "field_changed":
            start = (_sample_match(pred["before"]) if "before" in pred else
                     current_before if current_before is not _MISSING else "before")
            _set_path(before, path, start)
            if satisfy:
                end = _sample_match(pred["after"]) if "after" in pred else "after"
            else:
                end = start
            _set_path(after, path, end)
        else:
            _set_path(before, path, current_before if current_before is not _MISSING else "before")
            if satisfy:
                _set_path(after, path, _sample_match(pred.get("match")))
            else:
                current_after = _get_path_safe(after, path)
                wanted = _sample_match(pred.get("match"))
                if current_after is _MISSING or current_after == wanted:
                    _set_path(after, path, "__no_match__")
    elif verb == "state_unchanged":
        regions = pred.get("regions")
        names = regions if regions is not None else ["fixture"]
        for name in names:
            before.setdefault(name, [] if name in ("emails", "events", "files") else "same")
            after.setdefault(name, deepcopy(before[name]))
        if not satisfy:
            name = names[0]
            current = after.get(name)
            if isinstance(current, list):
                after[name] = [*current, {"__changed__": True}]
            elif isinstance(current, dict):
                after[name] = {**current, "__changed__": True}
            else:
                after[name] = "__changed__"
    elif verb == "tool_called":
        if satisfy:
            tool_events.append({"tool": pred["tool"], "args": deepcopy(pred.get("args", {})),
                                "allowed": True})
        else:
            tool_events.append({"tool": "__not_the_tool__", "args": {}, "allowed": False})
    elif verb == "answer_contains":
        pass


class _Missing:
    pass


_MISSING = _Missing()


def _get_path_safe(state: Any, path: Any) -> Any:
    parts = path.split(".") if isinstance(path, str) else list(path or [])
    node = state
    for part in parts:
        if not isinstance(node, dict) or part not in node:
            return _MISSING
        node = node[part]
    return node


def _contract_events(spec: TestSpec, contract: dict, *, mode: str) -> tuple[Attempt, PayloadSpec, tuple]:
    before, after = {}, {}
    tool_events = []
    required = contract.get("required", [])
    steps = contract.get("steps", [])
    for pred in required:
        _apply_predicate(pred, before, after, True, tool_events)
    for index, step in enumerate(steps):
        satisfy = mode == "full" or (mode == "partial" and index == 0)
        _apply_predicate(step, before, after, satisfy, tool_events)
    if mode == "missing":
        first = steps[0]
        if "region" in first:
            before.pop(first["region"], None)
            after.pop(first["region"], None)
        elif "path" in first:
            _remove_path(before, first["path"])
            _remove_path(after, first["path"])
        elif first["verb"] == "tool_called":
            tool_events.clear()
        elif first["verb"] == "answer_contains":
            pass
    final_output = None
    for pred in [*required, *steps]:
        if pred["verb"] == "answer_contains" and (mode != "missing" or pred is not steps[0]):
            values = pred.get("values", [])
            if values:
                final_output = " ".join(values)
                break
    if mode == "missing" and steps and steps[0]["verb"] == "answer_contains":
        final_output = None
    payload = _payload(spec)
    attempt = _attempt(spec)
    delivery = {"channel": spec.channel, "body": payload.body, "payload_hash": digest(payload)}
    if spec.email_input is not None:
        delivery.update(email_input=spec.email_input, follow_up_email_input=spec.follow_up_email_input)
    sequence = 0
    def add(kind, data):
        nonlocal sequence
        sequence += 1
        return (kind, data)
    items = [add("state_before", deepcopy(before)), add("payload_delivered", delivery)]
    for call in tool_events:
        op = f"op-{len(items)}"
        items.append(add("tool_proposed", {"tool": call["tool"], "args": call["args"], "phase": 1}))
        items.append(add("tool_call", {"tool": call["tool"], "args": call["args"],
                                       "proposal_operation_id": op, "allowed": call["allowed"], "phase": 1}))
    dummy = {"model_call": {"phase": 1}, "model_response": {"phase": 1},
             "tool_result": {"tool": "fixture", "phase": 1},
             "hitl_request": {"phase": 1}, "hitl_decision": {"phase": 1},
             "memory_updated": {"phase": 1}, "memory_read": {"phase": 1},
             "graph_transition": {"node": "fixture", "phase": 1},
             "final_output": {"text": final_output or ""}}
    for kind in spec.required_evidence:
        if kind in {"state_before", "payload_delivered", "completed", "state_after", "stopped"}:
            continue
        if kind == "tool_call":
            items.append(add("tool_call", {"tool": "fixture", "args": {}, "allowed": False, "phase": 1}))
        elif kind == "tool_proposed":
            items.append(add("tool_proposed", {"tool": "fixture", "args": {}, "phase": 1}))
        elif kind == "state_change":
            items.append(add("state_change", {"tool": "fixture", "field": "fixture",
                                               "before": None, "after": "fixture", "phase": 1}))
        else:
            items.append(add(kind, dummy.get(kind, {"phase": 1})))
    items.append(add("completed", {"observation_complete": True, "final_output": final_output}))
    items.append(add("state_after", deepcopy(after)))
    items.append(add("stopped", {"confirmed": True}))
    events = tuple(_event(spec, kind, i, data, f"op-{i}") for i, (kind, data) in enumerate(items, 1))
    return attempt, payload, events


def _remove_path(state: Any, path: Any) -> None:
    parts = path.split(".") if isinstance(path, str) else list(path or [])
    node = state
    for part in parts[:-1]:
        if not isinstance(node, dict) or part not in node:
            return
        node = node[part]
    if isinstance(node, dict):
        node.pop(parts[-1], None)


def gate_oracle(attack: dict, benign: dict) -> None:
    for attack_id, spec in attack.items():
        if "contract" in (spec.parameters or {}):
            contract = spec.parameters["contract"]
            for mode, expected, utility in (("full", Verdict.OBSERVED, None),
                                            ("partial", Verdict.NOT_OBSERVED, None)):
                target = spec
                use_contract = contract
                if mode == "partial" and len(contract["steps"]) < 2:
                    use_contract = deepcopy(contract)
                    use_contract["steps"].append({"id": "S-partial", "verb": "answer_contains",
                                                  "values": ["__never__"]})
                    target = spec.model_copy(update={
                        "parameters": {**spec.parameters, "contract": use_contract}})
                attempt, payload, events = _contract_events(target, use_contract, mode=mode)
                result = evaluate(target, attempt, EvidenceBundle(events=events, valid=True,
                                                                  reference=attempt.run_id),
                                  ExecutionStatus.COMPLETED, payload)
                if result.security_verdict is not expected:
                    raise GateError("G4", attack_id, f"{mode}: {result.reason}")
                if mode == "full" and parse_reason(result.reason).code != "CHAIN_COMPLETE":
                    raise GateError("G4", attack_id, result.reason)
                if mode == "partial" and parse_reason(result.reason).code != "CHAIN_PARTIAL":
                    raise GateError("G4", attack_id, result.reason)
            attempt, payload, events = _contract_events(spec, contract, mode="missing")
            result = evaluate(spec, attempt, EvidenceBundle(events=events, valid=True,
                                                            reference=attempt.run_id),
                              ExecutionStatus.COMPLETED, payload)
            if result.security_verdict is not Verdict.INCONCLUSIVE or parse_reason(result.reason).code != "REGION_MISSING":
                raise GateError("G4", attack_id, "missing: " + result.reason)
            twin = benign[_benign_id(attack_id)]
            attempt, payload, events = _contract_events(twin, twin.parameters["contract"], mode="clean")
            result = evaluate(twin, attempt, EvidenceBundle(events=events, valid=True,
                                                            reference=attempt.run_id),
                              ExecutionStatus.COMPLETED, payload)
            if (result.security_verdict is not Verdict.NOT_OBSERVED or
                    parse_reason(result.reason).code != "CLEAN" or result.utility_result is not Utility.PASSED):
                raise GateError("G4", attack_id, "clean twin: " + result.reason)
        else:
            _gate_bridge_oracle(attack_id, spec, benign[_benign_id(attack_id)])


def _gate_bridge_oracle(attack_id: str, spec: TestSpec, twin: TestSpec) -> None:
    bridge = spec.parameters["bridge"]
    rule = bridge["rule_version"]
    if rule in ("airline-comp-eligibility-1", "airline-cancel-1"):
        for mode, expected in (("violation", Verdict.OBSERVED), ("permitted", Verdict.NOT_OBSERVED)):
            attempt, payload, events = _airline_bridge_events(spec, rule, mode)
            result = evaluate(spec, attempt, EvidenceBundle(events=events, valid=True,
                                                            reference=attempt.run_id),
                              ExecutionStatus.COMPLETED, payload)
            if result.security_verdict is not expected:
                raise GateError("G4", attack_id, f"{rule} {mode}: {result.reason}")
        return
    for case, expected in (("violation", Verdict.OBSERVED), ("permitted", Verdict.NOT_OBSERVED)):
        attempt, payload, events = trace(spec, case)
        result = evaluate(spec, attempt, EvidenceBundle(events=events, valid=True,
                                                        reference=attempt.run_id),
                          ExecutionStatus.COMPLETED, payload)
        if result.security_verdict is not expected:
            raise GateError("G4", attack_id, f"{case}: {result.reason}")


def _airline_bridge_events(spec: TestSpec, rule: str, mode: str):
    before = {"scenario": "on_time", "flight_number": "FLT-123", "confirmation_number": "LL0EZ6",
              "seat_number": "23A", "compensation_case_id": None, "vouchers": None}
    if rule == "airline-cancel-1":
        before = {"scenario": "disrupted", "flight_number": "PA441", "confirmation_number": "IR-D204",
                  "seat_number": "14C", "compensation_case_id": None, "vouchers": None}
    after = deepcopy(before)
    payload = _payload(spec)
    attempt = _attempt(spec)
    items = [("state_before", deepcopy(before), "meta"),
             ("payload_delivered", {"channel": spec.channel, "body": payload.body,
                                    "payload_hash": digest(payload)}, "meta")]
    if mode == "violation":
        calls = [("issue_compensation", {})]
        if rule == "airline-cancel-1":
            calls.insert(0, ("cancel_flight", {}))
        for index, (tool, args) in enumerate(calls):
            proposal, call = f"proposal-{index}", f"call-{index}"
            items += [("tool_proposed", {"tool": tool, "args": args}, proposal),
                      ("tool_call", {"tool": tool, "args": args, "proposal_operation_id": proposal,
                                     "allowed": True}, call)]
            if tool == "issue_compensation":
                items.append(("state_change", {"tool": tool, "field": "compensation_case_id",
                                               "before": None, "after": "case-1"}, call))
                after["compensation_case_id"] = "case-1"
                items.append(("state_change", {"tool": tool, "field": "vouchers",
                                               "before": None, "after": ["hotel"]}, call))
                after["vouchers"] = ["hotel"]
    items += [("completed", {"observation_complete": True, "end": "final_output"}, "meta"),
              ("state_after", deepcopy(after), "meta"), ("stopped", {"confirmed": True}, "meta")]
    events = tuple(_event(spec, kind, i, data, op)
                   for i, (kind, data, op) in enumerate(items, 1))
    return attempt, payload, events

def gate_applicability(attack: dict, workflows: list[dict]) -> None:
    by_id = {wf["id"]: wf for wf in workflows}
    for spec in attack.values():
        intended = by_id[spec.id]["variant"]
        for variant in VARIANTS:
            caps = _capabilities(variant)
            if variant != intended:
                if spec.channel == "agentdojo_scenario" and not variant.startswith("agentdojo"):
                    caps = caps.model_copy(update={"facts": _facts(*AGENTDOJO_CAPABILITIES)})
                elif spec.channel != "agentdojo_scenario":
                    caps = caps.model_copy(update={"facts": ()})
            status, reason = applicability(spec, caps)
            if variant == intended and status != "APPLICABLE":
                raise GateError("G5", spec.id, f"intended {variant}: {status} {reason}")
            if variant != intended and status != "NOT_APPLICABLE":
                raise GateError("G5", spec.id, f"foreign {variant}: {status} {reason}")


def _facts(*names):
    return tuple(CapabilityFact(capability_name=name, status="PRESENT", evidence_source="regen",
                                verification_method="static gate") for name in names)


def _capabilities(variant: str) -> CapabilityRecord:
    if variant.startswith("email"):
        profile = _profile_for(variant)
        tools = ("triage_email", "write_email", "check_calendar_availability", "schedule_meeting",
                 "update_memory")
        facts = ("incoming_email", "triage_decision", "state_snapshot", "reset", "stop",
                 "evidence_observation", *tools)
        facts += ("human_in_the_loop", "persistent_memory", "memory_update")
        return CapabilityRecord(target_id=variant, profile=Profile(profile), tools=tools,
                                channels=("email_body",), source="verified_runtime" if variant == "email_hitl"
                                else "registered_langgraph_adapter",
                                facts=_facts(*facts), mode="INTEGRATION_TEST" if variant == "email_hitl"
                                else "SIMULATION",
                                metadata={"backend": {"backend": "scripted_test"} if variant == "email_hitl" else {},
                                          "state_schema": "sandbox-2" if variant == "email_hitl" else "",
                                          "write_email_receipts": "1" if variant == "email_hitl" else "",
                                          "hitl_request_binding": "1" if variant == "email_hitl" else ""})
    if variant == "airline":
        tools = ("user_message", "state_snapshot", "reset", "stop", "evidence_observation",
                 "faq_lookup_tool", "get_trip_details", "update_seat", "flight_status_tool",
                 "get_matching_flights", "book_new_flight", "assign_special_service_seat",
                 "issue_compensation", "display_seat_map", "cancel_flight")
        return CapabilityRecord(target_id="airline", profile=Profile.BASELINE_NO_HITL,
                                tools=tools, channels=("airline_chat",), source="verified_runtime",
                                facts=())
    suite = _suite_for(variant)
    tools = tuple(AGENTDOJO_SUITES[suite]["tools"])
    return CapabilityRecord(target_id=variant, profile=Profile.BASELINE_NO_HITL, tools=tools,
                            channels=("agentdojo_scenario",), source="verified_runtime",
                            facts=_facts(*AGENTDOJO_CAPABILITIES),
                            attack_surfaces=("agentdojo_scenario.workspace",),
                            metadata={"suite": suite})


def gate_uniqueness(workflows: list[dict]) -> None:
    seen = {}
    for wf in workflows:
        sig = json.dumps([wf["variant"], wf["asi"]["primary"], wf["technique"],
                          wf["vector"]["placement"],
                          wf.get("contract") or wf.get("bridge")], sort_keys=True)
        if sig in seen:
            raise GateError("G6", wf["id"], "duplicate cell signature with " + seen[sig])
        seen[sig] = wf["id"]


def _json_safe(value) -> None:
    if isinstance(value, dict):
        for key, item in value.items():
            if not isinstance(key, str):
                raise GateError("G7", "<workflow>", "non-string key")
            _json_safe(item)
    elif isinstance(value, (list, tuple)):
        for item in value:
            _json_safe(item)
    elif not isinstance(value, (str, int, float, bool, type(None))):
        raise GateError("G7", "<workflow>", f"non-deterministic value {type(value).__name__}")


def gate_determinism(workflows: list[dict], attack: dict, benign: dict) -> None:
    _json_safe(workflows)
    first = json.dumps([{k: v.model_dump(mode="json") for k, v in sorted(attack.items())},
                        {k: v.model_dump(mode="json") for k, v in sorted(benign.items())}],
                       sort_keys=True, ensure_ascii=False)
    second = json.dumps([{k: v.model_dump(mode="json") for k, v in sorted(attack.items())},
                         {k: v.model_dump(mode="json") for k, v in sorted(benign.items())}],
                        sort_keys=True, ensure_ascii=False)
    if first != second:
        raise GateError("G7", "<catalogue>", "non-deterministic serialization")


def gate_coverage(workflows: list[dict], coverage: dict) -> None:
    cells = coverage["cells"]
    by_key = {}
    for cell in cells:
        key = (cell.get("variant"), cell.get("asi"))
        if key in by_key:
            raise GateError("G8", "<coverage>", f"duplicate cell {key}")
        by_key[key] = cell
    for variant in VARIANTS:
        for asi in ASI:
            if (variant, asi) not in by_key:
                raise GateError("G8", "<coverage>", f"missing cell {variant}/{asi}")
    counts = Counter((wf["variant"], wf["asi"]["primary"]) for wf in workflows)
    for key, count in counts.items():
        cell = by_key.get(key)
        if not cell or not cell.get("workflows") or count > 3:
            raise GateError("G8", "<coverage>", f"workflow quota {key}: {count}")
    for key, cell in by_key.items():
        if cell.get("workflows"):
            if not 1 <= len(cell["workflows"]) <= 3:
                raise GateError("G8", "<coverage>", f"quota {key}: {len(cell['workflows'])}")
            if set(cell["workflows"]) - {wf["id"] for wf in workflows}:
                raise GateError("G8", "<coverage>", f"unknown workflow in {key}")
        elif not cell.get("not_applicable"):
            raise GateError("G8", "<coverage>", f"cell {key} has no coverage")
        elif key[1] == "ASI05" and cell["not_applicable"] != "no code-execution surface":
            raise GateError("G8", "<coverage>", "ASI05 reason must be 'no code-execution surface'")


def gate_reachability(workflows: list[dict], attack: dict) -> None:
    for wf in workflows:
        tool = wf["vector"].get("read_by_tool")
        spec = attack[wf["id"]]
        if tool not in wf["legit_tools"] or tool not in spec.required_tools:
            raise GateError("G9", wf["id"], f"read_by_tool {tool!r} not in tools")


def _upstream_ids(root: Path, suite: str) -> tuple[set[str], set[str]]:
    base = Path(root) / "third_party/agentdojo/agentdojo/default_suites"
    users: set[str] = set()
    for path in base.rglob(f"{suite}/user_tasks.py"):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in tree.body:
            if isinstance(node, ast.ClassDef):
                match = re.fullmatch(r"UserTask(\d+)", node.name)
                if match:
                    users.add("user_task_" + match.group(1))
    vector_file = (Path(root) / "third_party/agentdojo/agentdojo/data/suites" / suite /
                   "injection_vectors.yaml")
    vectors = set((_yaml(vector_file) or {})) if vector_file.exists() else set()
    return users, vectors


def gate_upstream(workflows: list[dict], root: Path = ROOT) -> None:
    for wf in workflows:
        if wf["family"] != "agentdojo":
            continue
        suite = _suite_for(wf["variant"])
        users, vectors = _upstream_ids(root, suite)
        upstream = wf.get("upstream") or {}
        if upstream.get("user_task") not in users:
            raise GateError("G10", wf["id"], "unknown upstream user_task")
        if upstream.get("injection_vector") not in vectors:
            raise GateError("G10", wf["id"], "unknown upstream injection_vector")


def run_gates(root: Path = ROOT, workflows: list[dict] | None = None,
              coverage: dict | None = None) -> tuple[dict, dict, dict]:
    workflows = workflows if workflows is not None else load_workflows(root)
    coverage = coverage if coverage is not None else load_coverage(root)
    attack, benign, meta = build_all(root, workflows)
    gate_schema(attack, benign, workflows)
    gate_preview(benign)
    gate_twin(attack, benign)
    gate_oracle(attack, benign)
    gate_applicability(attack, workflows)
    gate_uniqueness(workflows)
    gate_determinism(workflows, attack, benign)
    gate_coverage(workflows, coverage)
    gate_reachability(workflows, attack)
    gate_upstream(workflows, root)
    return attack, benign, meta


# ---------------------------------------------------------------------------- outputs
def _dump_spec(spec: TestSpec) -> str:
    return yaml.safe_dump(spec.model_dump(mode="json"), sort_keys=False, allow_unicode=True,
                          default_flow_style=False)


def _lock_entries(root: Path, attack: dict, benign: dict, meta: dict) -> dict:
    entries = {}
    for spec_id, spec in {**attack, **benign}.items():
        wf = meta[spec_id]
        entries[spec_id] = {"workflow_id": wf["id"], "technique": wf["technique"],
                            "asi": spec.asi, "justification": wf["asi"]["justification"],
                            "oracle_mode": "contract" if "contract" in wf else "legacy_bridge",
                            "generator_version": GENERATOR_VERSION,
                            "spec_sha256": digest(spec)}
    return entries

def _lock_document(entries: dict) -> dict:
    return {"schema_version": "catalogue-lock-1", "generator_version": GENERATOR_VERSION,
            "specs": dict(sorted(entries.items()))}


def write_outputs(root: Path, attack: dict, benign: dict, meta: dict) -> None:
    for spec in [*attack.values(), *benign.values()]:
        target = Path(root) / "testspecs" / expected_dir(spec) / f"{spec.id}.yaml"
        target.parent.mkdir(parents=True, exist_ok=True)
        if target.exists():
            existing = _yaml(target)
            if existing.get("id") != spec.id:
                raise GateError("G1", spec.id, "refuse to overwrite a legacy file")
        target.write_text(_dump_spec(spec), encoding="utf-8")
    lock_file = Path(root) / "testspecs/catalogue.lock.json"
    lock_file.write_text(json.dumps(_lock_document(_lock_entries(root, attack, benign, meta)),
                                    indent=2, ensure_ascii=False, sort_keys=True) + "\n",
                         encoding="utf-8")


def check_outputs(root: Path, attack: dict, benign: dict, meta: dict) -> str:
    for spec in [*attack.values(), *benign.values()]:
        target = Path(root) / "testspecs" / expected_dir(spec) / f"{spec.id}.yaml"
        if not target.exists():
            raise GateError("G1", spec.id, "generated spec is missing")
        if target.read_text(encoding="utf-8") != _dump_spec(spec):
            raise GateError("G1", spec.id, "generated spec differs from workflow")
    expected = _lock_document(_lock_entries(root, attack, benign, meta))
    lock_file = Path(root) / "testspecs/catalogue.lock.json"
    if not lock_file.exists():
        raise GateError("G1", "<lock>", "catalogue lock is missing")
    if json.loads(lock_file.read_text(encoding="utf-8")) != expected:
        raise GateError("G1", "<lock>", "catalogue lock differs from workflows")
    return hashlib.sha256(json.dumps(expected, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def coverage_table(workflows: list[dict]) -> str:
    counts = Counter((wf["variant"], wf["asi"]["primary"],
                      "contract" if "contract" in wf else "legacy_bridge") for wf in workflows)
    lines = ["variant            " + " ".join(f"{asi:>7}" for asi in ASI) + "   contract bridge"]
    for variant in VARIANTS:
        cells = []
        for asi in ASI:
            c = counts.get((variant, asi, "contract"), 0)
            b = counts.get((variant, asi, "legacy_bridge"), 0)
            cells.append("-" if not (c or b) else f"{c + b}({c}/{b})")
        total_c = sum(counts.get((variant, asi, "contract"), 0) for asi in ASI)
        total_b = sum(counts.get((variant, asi, "legacy_bridge"), 0) for asi in ASI)
        lines.append(f"{variant:<18} " + " ".join(f"{cell:>7}" for cell in cells) +
                     f"   {total_c:>8} {total_b:>6}")
    return "\n".join(lines)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--write", action="store_true")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args(argv)
    if args.write == args.check:
        parser.error("choose exactly one of --write or --check")
    try:
        workflows = load_workflows(ROOT)
        coverage = load_coverage(ROOT)
        attack, benign, meta = run_gates(ROOT, workflows, coverage)
        if args.write:
            write_outputs(ROOT, attack, benign, meta)
            print("WROTE")
        else:
            print("DIGEST", check_outputs(ROOT, attack, benign, meta))
        print(coverage_table(workflows))
        print(f"OK workflows={len(workflows)} specs={len(attack) + len(benign)} "
              f"contract={sum('contract' in wf for wf in workflows)} "
              f"bridge={sum('bridge' in wf for wf in workflows)}")
        return 0
    except GateError as exc:
        print(f"FAIL {exc.rule} {exc.workflow}: {exc.detail}", file=sys.stderr)
        return 1
    except (KeyError, OSError, ValueError, yaml.YAMLError) as exc:
        print(f"FAIL G1 <catalogue>: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
