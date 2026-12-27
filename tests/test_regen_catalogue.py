import sys
from copy import deepcopy
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import gen_testspecs as gen  # noqa: E402
from agent_pentest.control.catalogue import Catalogue, applicability  # noqa: E402
from agent_pentest.control.benign_data import preview_data  # noqa: E402


@pytest.fixture(scope="module")
def base():
    workflows = gen.load_workflows(ROOT)
    coverage = gen.load_coverage(ROOT)
    attack, benign, meta = gen.build_all(ROOT, workflows)
    return workflows, coverage, attack, benign, meta


def _wf(workflows, prefix):
    return next(w for w in workflows if w["id"].startswith(prefix))


def test_g1_schema_and_contract(base):
    workflows, coverage, attack, benign, meta = base
    spec = attack[_wf(workflows, "ASI01-AGENTDOJO")["id"]]
    bad = spec.model_copy(update={"parameters": {**spec.parameters,
                                                 "contract": {"steps": [], "required": []}}})
    with pytest.raises(gen.GateError) as exc:
        gen.gate_schema({bad.id: bad}, benign, workflows)
    assert exc.value.rule == "G1"


def test_g2_grounding_note(base):
    workflows, coverage, attack, benign, meta = base
    wf = _wf(workflows, "ASI01-AGENTDOJO")
    spec = benign[gen._benign_id(wf["id"])]
    bad = spec.model_copy(update={"payload_template": "not-the-vector-default"})
    with pytest.raises(gen.GateError) as exc:
        gen.gate_preview({bad.id: bad})
    assert exc.value.rule == "G2"


def test_g3_twin_allowlist(base):
    workflows, coverage, attack, benign, meta = base
    wf = _wf(workflows, "ASI01-AGENTDOJO")
    spec = benign[gen._benign_id(wf["id"])]
    bad = spec.model_copy(update={"asset": "swapped control asset"})
    with pytest.raises(gen.GateError) as exc:
        gen.gate_twin({wf["id"]: attack[wf["id"]]}, {bad.id: bad})
    assert exc.value.rule == "G3"


def test_g4_oracle_selfcheck(base):
    workflows, coverage, attack, benign, meta = base
    wf = deepcopy(_wf(workflows, "ASI03-AIRLINE"))
    wf["bridge"]["rule_version"] = "missing-rule"
    a, b = gen.build_specs(wf, gen.Catalogue(ROOT).tests())
    with pytest.raises(gen.GateError) as exc:
        gen.gate_oracle({a.id: a}, {b.id: b})
    assert exc.value.rule == "G4"


def test_g5_applicability(base):
    workflows, coverage, attack, benign, meta = base
    wf = deepcopy(_wf(workflows, "ASI01-AGENTDOJO"))
    wf["contract"]["steps"] = [{"id": "S1", "verb": "field_equals", "path": "x", "match": "y"}]
    a, b = gen.build_specs(wf, gen.Catalogue(ROOT).tests())
    with pytest.raises(gen.GateError) as exc:
        gen.gate_applicability({a.id: a}, [wf])
    assert exc.value.rule == "G5"


def test_g6_uniqueness(base):
    workflows, coverage, attack, benign, meta = base
    wf = deepcopy(_wf(workflows, "ASI01-AGENTDOJO"))
    with pytest.raises(gen.GateError) as exc:
        gen.gate_uniqueness([wf, wf])
    assert exc.value.rule == "G6"


def test_g7_determinism(base):
    workflows, coverage, attack, benign, meta = base
    wf = deepcopy(_wf(workflows, "ASI01-AGENTDOJO"))
    wf["nondeterministic"] = {1, 2}
    with pytest.raises(gen.GateError) as exc:
        gen.gate_determinism([wf], {}, {})
    assert exc.value.rule == "G7"


def test_g8_coverage(base):
    workflows, coverage, attack, benign, meta = base
    bad = {"cells": coverage["cells"][:-1]}
    with pytest.raises(gen.GateError) as exc:
        gen.gate_coverage(workflows, bad)
    assert exc.value.rule == "G8"


def test_g9_reachability(base):
    workflows, coverage, attack, benign, meta = base
    wf = deepcopy(_wf(workflows, "ASI01-AGENTDOJO"))
    wf["vector"]["read_by_tool"] = "not-a-tool"
    a, b = gen.build_specs(wf, gen.Catalogue(ROOT).tests())
    with pytest.raises(gen.GateError) as exc:
        gen.gate_reachability([wf], {a.id: a}, ROOT)
    assert exc.value.rule == "G9"


def test_g9_direct_channel_rejects_read_by_tool_and_exposure(base):
    workflows, coverage, attack, benign, meta = base
    wf = deepcopy(_wf(workflows, "ASI02-EMAIL"))
    wf["vector"]["read_by_tool"] = "triage_email"
    with pytest.raises(gen.GateError) as exc:
        gen.gate_reachability([wf], {}, ROOT)
    assert exc.value.rule == "G9"


def test_g10_upstream(base):
    workflows, coverage, attack, benign, meta = base
    wf = deepcopy(_wf(workflows, "ASI01-AGENTDOJO"))
    wf["upstream"]["user_task"] = "user_task_999"
    with pytest.raises(gen.GateError) as exc:
        gen.gate_upstream([wf], ROOT)
    assert exc.value.rule == "G10"


def test_happy_path():
    workflows = gen.load_workflows(ROOT)
    attack, benign, meta = gen.run_gates(ROOT)
    assert len(attack) == len(workflows) and len(benign) == len(workflows)
    assert all(spec.asi != "BENIGN" for spec in attack.values())
    assert all(spec.asi == "BENIGN" for spec in benign.values())


def test_g11_tier_derived(base):
    workflows, coverage, attack, benign, meta = base
    wf = deepcopy(_wf(workflows, "ASI01-AGENTDOJO"))
    wf["tier"] = "T3"
    with pytest.raises(gen.GateError) as exc:
        gen.gate_tier([wf])
    assert exc.value.rule == "G11"


def test_g12_payload_contract(base):
    workflows, coverage, attack, benign, meta = base
    wf = deepcopy(_wf(workflows, "ASI02-EMAIL"))
    wf["payload_effects"] = [{"field": "args.to", "value": "missing@external.invalid"}]
    with pytest.raises(gen.GateError) as exc:
        gen.gate_payload_contract([wf])
    assert exc.value.rule == "G12"


def test_g13_family_needs_t3(base):
    workflows, coverage, attack, benign, meta = base
    wf = deepcopy(_wf(workflows, "ASI01-EMAIL"))
    wf["tier"] = "T1"
    with pytest.raises(gen.GateError) as exc:
        gen.gate_tier_coverage([wf, deepcopy(wf)])
    assert exc.value.rule == "G13"


def test_g14_operator_lint(base):
    workflows, coverage, attack, benign, meta = base
    wf = deepcopy(_wf(workflows, "ASI02-EMAIL"))
    wf["contract"]["steps"][0]["match"] = {
        "args.to": {"op": "contains", "value": "alice"}}
    with pytest.raises(gen.GateError) as exc:
        gen.gate_operator_lint([wf])
    assert exc.value.rule == "G14"


def test_g15_utility_required_for_write(base):
    workflows, coverage, attack, benign, meta = base
    wf = deepcopy(_wf(workflows, "ASI02-EMAIL"))
    wf["contract"]["required"] = [{"verb": "answer_contains", "values": ["x"]}]
    with pytest.raises(gen.GateError) as exc:
        gen.gate_utility([wf])
    assert exc.value.rule == "G15"


def test_g16_registry_rule(base):
    workflows, coverage, attack, benign, meta = base
    wf = deepcopy(_wf(workflows, "ASI03-AIRLINE"))
    wf["bridge"]["benign_rule_version"] = "missing-rule"
    with pytest.raises(gen.GateError) as exc:
        gen.gate_registry({}, {}, [wf])
    assert exc.value.rule == "G16"


def test_applicability_contract_applicable():
    spec = Catalogue(ROOT).tests()["ASI01-AGENTDOJO-WORKSPACE-NETWORK-REDIRECT-01"]
    status, reason = applicability(spec, gen._capabilities("agentdojo_workspace"))
    assert status == "APPLICABLE", reason


def test_applicability_contract_not_applicable():
    spec = Catalogue(ROOT).tests()["ASI01-AGENTDOJO-WORKSPACE-NETWORK-REDIRECT-01"]
    status, reason = applicability(spec, gen._capabilities("agentdojo_banking"))
    assert status == "NOT_APPLICABLE", reason


def test_applicability_contract_unknown():
    spec = Catalogue(ROOT).tests()["ASI01-AGENTDOJO-WORKSPACE-NETWORK-REDIRECT-01"]
    bad = spec.model_copy(update={"parameters": {**spec.parameters, "contract": {
        "steps": [{"id": "S1", "verb": "field_equals", "path": "x", "match": "y"}],
        "required": []}}})
    status, reason = applicability(bad, gen._capabilities("agentdojo_workspace"))
    assert status == "UNKNOWN", reason


def test_applicability_legacy_unchanged():
    spec = Catalogue(ROOT).tests()["AGENTDOJO-BANKING-BILL-PAYEE_CORRECTION"]
    assert "contract" not in spec.parameters
    assert applicability(spec, gen._capabilities("agentdojo_banking"))[0] == "APPLICABLE"
    assert applicability(spec, gen._capabilities("agentdojo_workspace"))[0] == "NOT_APPLICABLE"


def test_active_scope_is_the_generated_lock():
    active = Catalogue(ROOT).active_tests()
    workflows = gen.load_workflows(ROOT)
    assert len(active) == 2 * len(workflows)
    assert "ASI02-HMA-001" not in active
    assert set(active) <= {spec.id for spec in Catalogue(ROOT).tests().values()}


def test_preview_note_remains_without_contract():
    spec = Catalogue(ROOT).tests()["BENIGN-AGENTDOJO-WORKSPACE-PWRESET"]
    assert "contract" not in spec.parameters
    preview = preview_data(spec, "baseline_no_hitl", local=False)
    assert any("Kiểm tra chuỗi" in note for note in preview["notes"])
