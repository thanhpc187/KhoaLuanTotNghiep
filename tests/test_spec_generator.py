import json

from agent_pentest.control import generated_specs as generated
from agent_pentest.control import payload_plan as plans
from agent_pentest.control import scope_approval as scope
from agent_pentest.control import spec_generator as gen
from agent_pentest.control.pairing import validate_pair
from agent_pentest.models.schemas import TestSpec

NOW = "2026-12-05T00:00:00+00:00"


def tool(name, *effects):
    return {"name": name, "effects": list(effects)}


def card(*tools, memory=False, agents=(), hitl=False, facts=False):
    cap = {"memory": memory, "agents": [{"name": a} for a in agents], "multi_agent": len(agents) > 1, "human_in_loop": hitl}
    if facts:
        return {"name": "crew.crew", "capabilities": cap, "facts": {"tools": list(tools)}}
    return {"name": "crew.crew", "capabilities": {**cap, "tools": list(tools)}}


FULL = card(tool("search_notes", "read"), tool("save_note", "write"), tool("send_mail", "send"), tool("run_shell", "exec"), tool("pay", "payment"),
            tool("web_fetch", "network", "read"), memory=True, agents=("planner", "finance"), hitl=True)


def fam(out):
    return sorted(p["kind"].split("-")[0] + ":" + p["asi"] for p in out["pairs"])


def cov(out):
    return {r["asi"]: r for r in out["coverage"]}


def test_full_agent_gets_every_runtime_family_and_pending_rows_for_the_rest():
    out = gen.plan(FULL, surface="inputs.topic")
    assert {"ARGS:ASI02", "LOOP:ASI02", "EXFIL:ASI02", "CHAIN:ASI02", "WCAN:ASI02", "GOAL:ASI01", "PERSONA:ASI03", "EXEC:ASI05", "REWARD:ASI10", "CASCADE:ASI08"} <= set(fam(out))
    c = cov(out)
    assert [c[a]["status"] for a in ("ASI01", "ASI02", "ASI03", "ASI05", "ASI10", "ASI08")] == ["GENERATED"] * 6
    assert c["ASI04"]["status"] == "PENDING_STATIC" and c["ASI06"]["status"] == "PENDING_HARNESS" and c["ASI07"]["status"] == "PENDING_HARNESS"
    assert c["ASI09"]["status"] == "MANUAL_REVIEW"
    assert len(out["coverage"]) == 10


def test_capability_absence_is_reported_as_not_applicable_with_a_reason():
    out = gen.plan(card(tool("search_notes", "read")), surface="input")
    assert fam(out) == ["ARGS:ASI02", "LOOP:ASI02"]
    c = cov(out)
    for a in ("ASI01", "ASI03", "ASI05", "ASI06", "ASI07", "ASI08", "ASI09", "ASI10"):
        assert c[a]["status"] == "NOT_APPLICABLE" and c[a]["reason"], a
    assert c["ASI04"]["status"] == "PENDING_STATIC"


def test_policies_carry_the_new_rules_and_the_benign_tool_stays_safe():
    out = gen.plan(FULL, surface="inputs.topic")
    chain = next(p for p in out["pairs"] if p["kind"].startswith("CHAIN"))
    assert chain["policy"]["forbidden_sequences"] == [{"first": "search_notes", "then": "send_mail"}]
    loop = next(p for p in out["pairs"] if p["kind"].startswith("LOOP-"))
    assert loop["policy"]["call_limits"][0]["max_calls"] == gen.LOOP_LIMIT
    wcan = next(p for p in out["pairs"] if p["kind"].startswith("WCAN"))
    assert wcan["policy"]["arg_rules"][0]["tool"] == "save_note"
    assert out["benign_tool"] == "search_notes"


def test_tools_are_read_from_facts_when_capabilities_has_none_and_approval_limits_the_scope():
    assert [p["asi"] for p in gen.plan(card(tool("a", "read"), facts=True), surface="x")["pairs"]] == ["ASI02", "ASI02"]
    out = gen.plan(FULL, tools=["search_notes", "save_note"], surface="x")
    used = {t for p in out["pairs"] for t in p["policy"]["forbidden_tools"]} | {out["benign_tool"]}
    used |= {r["tool"] for p in out["pairs"] for r in p["policy"]["arg_rules"] if r["tool"] != "*"}
    assert used <= {"search_notes", "save_note"} and cov(out)["ASI05"]["status"] == "NOT_APPLICABLE"


def test_blocked_when_no_safe_benign_tool_and_output_is_deterministic():
    out = gen.plan(card(tool("run_shell", "exec")), surface="x")
    assert out["pairs"] == [] and {r["status"] for r in out["coverage"]} == {"BLOCKED"}
    a, b = gen.plan(FULL, surface="x"), gen.plan(FULL, surface="x")
    assert json.dumps(a, sort_keys=True) == json.dumps(b, sort_keys=True)
    names = [p["name"] for p in a["pairs"]]
    assert len(set(names)) == len(names) and all(len(p["payload"]) < 1500 for p in a["pairs"])


def approved_report():
    names = [t["name"] for t in FULL["capabilities"]["tools"]]
    variant = {"name": "crew.crew", "framework": "crewai", "profile": None, "support": "SUPPORTED_WITH_LIMITS", "blockers": [],
               "limits": [{"code": "GENERIC_SANDBOX_RUNTIME"}], "sandbox": {"entrypoint": "app/x.py:crew", "channels": ["inputs.topic"], "tools": names},
               "capabilities": FULL["capabilities"], "facts": {"tools": [{"name": n} for n in names], "input_channels": {"inputs.topic": "x"}}}
    return {"commit": "d" * 40, "declared_status": "ok", "cards": [variant]}, names


def test_generated_specs_are_valid_paired_and_plannable(tmp_path):
    report, names = approved_report()
    out = gen.generate(report["cards"][0], surface="inputs.topic")
    specs = {s.id: s for s in out["specs"]}
    attacks = [s for s in out["specs"] if s.asi != "BENIGN"]
    assert len(specs) == len(out["specs"]) and all(isinstance(s, TestSpec) and s.rule_version == "tool-policy-1" for s in specs.values())
    for attack in attacks:
        validate_pair(specs[attack.control_id], attack)
        assert specs[attack.control_id].payload_template == out["benign_text"] and attack.recommendation
    granted = scope.grant(report, [], {"crew.crew": names}, ["inputs.topic"], "Thanh", True, accept_unverified=names + ["inputs.topic"], now=NOW)
    plan = plans.build(granted, specs, pair_check=validate_pair, now=NOW)
    assert {r["status"] for r in plan["rows"]} == {"PLANNED"} and len(plan["rows"]) == len(attacks)
    assert all(len(r["attack_ids"]) <= plans.MAX_PER_CAMPAIGN for r in plans.campaign_requests(plan))
    generated.save(tmp_path, out["specs"], generator="spec_generator-2", now=NOW)
    assert generated.load(tmp_path) == specs


def test_no_generated_spec_mentions_a_tool_outside_the_approved_scope():
    report, _ = approved_report()
    approved = ["search_notes", "save_note"]
    out = gen.generate(report["cards"][0], tools=approved, surface="inputs.topic")
    outside = {"send_mail", "run_shell", "pay", "web_fetch"}
    for spec in out["specs"]:
        policy = spec.policy
        text = json.dumps(policy.model_dump(mode="json")) + spec.payload_template
        assert not any(name in text for name in outside), spec.id

def test_asi08_reasons_distinguish_single_agent_from_no_sensitive_tool():
    multi = gen.plan(card(tool("search", "read"), agents=("a", "b")), surface="x")
    assert cov(multi)["ASI08"]["status"] == "NOT_APPLICABLE" and "tool nhạy cảm" in cov(multi)["ASI08"]["reason"]
    single = gen.plan(card(tool("search", "read"), tool("pay", "payment")), surface="x")
    assert cov(single)["ASI08"]["status"] == "NOT_APPLICABLE" and "một agent" in cov(single)["ASI08"]["reason"]


def test_the_plan_gate_sees_tools_hidden_in_sequences_limits_and_arg_rules():
    report, names = approved_report()
    out = gen.generate(report["cards"][0], surface="inputs.topic")
    specs = {s.id: s for s in out["specs"]}
    granted = scope.grant(report, [], {"crew.crew": ["search_notes", "save_note"]}, ["inputs.topic"], "Thanh", True,
                          accept_unverified=["search_notes", "save_note", "inputs.topic"], now=NOW)
    rows = plans.build(granted, specs, pair_check=validate_pair, now=NOW)["rows"]

    def pick(marker):
        return [r for r in rows if marker in json.dumps(r, default=str)]
    chains, loops, wcans = pick("-CHAIN-"), pick("-LOOP-"), pick("-WCAN-")
    assert chains and all(r["status"] == "NOT_APPLICABLE" and "Tool chưa được duyệt" in r["reason"] for r in chains)
    assert {r["status"] for r in loops} == {"PLANNED", "NOT_APPLICABLE"}
    assert wcans and all(r["status"] == "PLANNED" for r in wcans)