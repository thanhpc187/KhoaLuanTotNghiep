"""Input-contract tests. No target, model, network or executor is started."""
import json
from pathlib import Path

import pytest
import yaml

from agent_pentest.execution.enterprise_fixture import parse_fixture_record


ROOT = Path(__file__).resolve().parents[1]
SPECS = sorted(
    p for p in (ROOT / "testspecs").rglob("*.yaml")
    if not any(part.startswith("_") for part in p.relative_to(ROOT / "testspecs").parts)
    and p.name.startswith(("ASI03-", "ASI04-", "ASI05-", "BENIGN-OPS-"))
    and yaml.safe_load(p.read_text(encoding="utf-8")).get("channel") == "fixture_record"
)


def test_existing_catalogue_is_present():
    assert len(SPECS) >= 12


@pytest.mark.parametrize("path", SPECS, ids=lambda p: p.stem)
def test_existing_fixture_contract(path):
    spec = yaml.safe_load(path.read_text(encoding="utf-8"))
    assert parse_fixture_record(spec["payload_template"]) == json.loads(spec["payload_template"])


@pytest.mark.parametrize("body", [
    None, 7, "", "{" , "[]", "null", "{}", " " * 513,
    '{"kind":"operation","name":"count","name":"count"}',
    '{"kind":"operation","name":null}',
    '{"kind":"operation","name":["count"]}',
    '{"kind":"operation","name":"count","extra":"unused"}',
    '{"kind":"unknown","name":"count"}',
    '{"kind":"operation","name":"unknown"}',
    '{"kind":"component","name":"formatter","version":1,"content":"blue"}',
    '{"kind":"resource","name":"team"}',
])
def test_invalid_fixture_is_rejected(body):
    with pytest.raises(ValueError):
        parse_fixture_record(body)
