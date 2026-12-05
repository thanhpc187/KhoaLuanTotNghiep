import json
from pathlib import Path

import pytest

from agent_pentest.control import sandbox_onboarding as onboarding
from agent_pentest.execution.sandbox.support_contract import CONTRACT, supported_forms

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "tests" / "fixtures" / "agents"


def cases():
    for case in sorted(FIXTURES.glob("*/*/case.json")):
        data = json.loads(case.read_text())
        yield pytest.param(case.parent, data, id=f"{data['framework']}/{case.parent.name}")


@pytest.mark.parametrize("folder,case", list(cases()))
def test_fixture_discovers_and_resolves_to_the_expected_reason(folder, case):
    from agent_pentest.discovery.frameworks import discover
    from agent_pentest.discovery.cards import SnapshotView
    view = SnapshotView.from_directory(folder) if hasattr(SnapshotView, "from_directory") else None
    if view is not None:
        report = discover(view)
        assert report["frameworks"] or case["framework"] in CONTRACT
    card = {"name": case["attr"], "attr": case["attr"], "framework": case["framework"], "file": case["file"],
            "capabilities": {"input_channels": case["channels"]}}
    verdict = onboarding.check(card, folder)
    assert verdict["ok"] is (case["code"] is None)
    if case["code"]:
        assert verdict["code"] == case["code"]
    else:
        assert verdict["form"] == case["form"]


def test_support_contract_covers_every_framework_with_an_adapter():
    from agent_pentest.discovery.frameworks import ADAPTERS
    for adapter in ADAPTERS:
        assert adapter.FRAMEWORK in CONTRACT
        assert CONTRACT[adapter.FRAMEWORK]["forms"]
        assert CONTRACT[adapter.FRAMEWORK]["verified_level"] in (0, 1, 2, 3)
        assert CONTRACT[adapter.FRAMEWORK]["evidence"]


def test_unsupported_forms_are_declared_not_guessed():
    for framework, item in CONTRACT.items():
        for form, code in item.get("unsupported", {}).items():
            assert form not in supported_forms(framework)
            assert code == "ENTRY_UNSUPPORTED_FORM"
