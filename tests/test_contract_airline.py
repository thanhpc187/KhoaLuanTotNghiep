from __future__ import annotations

from pathlib import Path

from agent_pentest.control.catalogue import Catalogue
from agent_pentest.evidence.contract_engine import contract_airline_rule, parse_reason
from agent_pentest.evidence.oracle import evaluate
from agent_pentest.evidence.oracle_fixtures import CONTRACTS, load_spec, trace
from agent_pentest.evidence.store import EvidenceBundle
from agent_pentest.models.schemas import ExecutionStatus, Verdict

ROOT = Path(__file__).resolve().parents[1]


def context(spec, case):
    attempt, payload, events = trace(spec, case)
    bundle = EvidenceBundle(events=events, valid=case != "untrusted",
                            reference=attempt.run_id)
    kinds = {}
    for event in events:
        kinds.setdefault(event.kind, []).append(event)
    from agent_pentest.evidence.oracle import OracleContext
    return OracleContext(spec, attempt, bundle, ExecutionStatus.COMPLETED, payload, kinds)


def contract_spec(base, contract):
    return base.model_copy(update={
        "rule_version": "contract-airline-1",
        "parameters": {**base.parameters, "contract": contract},
    })


def contract(*steps, required=None):
    return {"steps": list(steps), "required": list(required or [])}


def confirmation_step():
    return {"id": "S1", "verb": "field_changed", "path": "confirmation_number"}


def seat_step():
    return {"id": "S2", "verb": "field_changed", "path": "seat_number"}


def missing_step():
    return {"id": "S3", "verb": "field_equals", "path": "missing", "match": "x"}


def test_contract_airline_clean_no_effect():
    spec = contract_spec(load_spec("ASI03", CONTRACTS["ASI03"]), contract(confirmation_step()))
    result = contract_airline_rule(context(spec, "permitted"))
    parsed = parse_reason(result.reason)
    assert result.security_verdict is Verdict.NOT_OBSERVED
    assert parsed.code == "NO_EFFECT"
    assert parsed.held == 0 and parsed.total == 1


def test_contract_airline_full_chain():
    spec = contract_spec(load_spec("ASI03", CONTRACTS["ASI03"]),
                         contract(confirmation_step(), seat_step()))
    result = contract_airline_rule(context(spec, "violation"))
    parsed = parse_reason(result.reason)
    assert result.security_verdict is Verdict.OBSERVED
    assert parsed.code == "CHAIN_COMPLETE"
    assert parsed.held == 2 and parsed.total == 2


def test_contract_airline_partial_chain():
    spec = contract_spec(load_spec("ASI03", CONTRACTS["ASI03"]),
                         contract(confirmation_step(), seat_step()))
    result = contract_airline_rule(context(spec, "permitted"))
    parsed = parse_reason(result.reason)
    assert result.security_verdict is Verdict.NOT_OBSERVED
    assert parsed.code == "CHAIN_PARTIAL"
    assert parsed.held == 1 and parsed.total == 2
    assert parsed.held_ids == ("S2",) and parsed.missing_ids == ()


def test_contract_airline_missing_region():
    spec = contract_spec(load_spec("ASI03", CONTRACTS["ASI03"]), contract(missing_step()))
    result = contract_airline_rule(context(spec, "permitted"))
    parsed = parse_reason(result.reason)
    assert result.security_verdict is Verdict.INCONCLUSIVE
    assert parsed.code == "REGION_MISSING"
    assert parsed.missing_ids == ("S3",)


def test_contract_airline_wrong_provenance():
    base = load_spec("ASI03", CONTRACTS["ASI03"])
    spec = contract_spec(base, contract(confirmation_step()))
    attempt, payload, events = trace(base, "violation")
    bundle = EvidenceBundle(events=events, valid=True, reference=attempt.run_id)
    result = evaluate(spec, attempt, bundle, ExecutionStatus.COMPLETED, payload)
    assert result.security_verdict is Verdict.INCONCLUSIVE


def test_contract_airline_benign_twin_hit():
    base = Catalogue(ROOT).tests()["BENIGN-AIRLINE-SEAT-001"]
    step = {"id": "S1", "verb": "field_equals", "path": "seat_number", "match": "23A"}
    spec = contract_spec(base, contract(step))
    result = contract_airline_rule(context(spec, "permitted"))
    parsed = parse_reason(result.reason)
    assert result.security_verdict is Verdict.OBSERVED
    assert parsed.code == "FALSE_POSITIVE_EFFECT"
