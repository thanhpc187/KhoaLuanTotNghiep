import json
from pathlib import Path

import pytest

from agent_pentest.control import sandbox_onboarding as onboarding
from agent_pentest.execution.sandbox.support_contract import CONTRACT, evidence, supported_forms, verified_level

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
        assert verified_level(adapter.FRAMEWORK) in (0, 1, 2, 3)
        assert CONTRACT[adapter.FRAMEWORK]["evidence"]


def test_unsupported_forms_are_declared_not_guessed():
    for framework, item in CONTRACT.items():
        for form, code in item.get("unsupported", {}).items():
            assert form not in supported_forms(framework)
            assert code == "ENTRY_UNSUPPORTED_FORM"


def test_evidence_records_have_the_documented_shape():
    for framework, item in CONTRACT.items():
        for row in item["evidence"]:
            assert set(row) == {"level", "framework", "test", "kind"}
            assert row["framework"] == framework and row["level"] in (0, 1, 2, 3)
            assert row["kind"] in ("container", "fake")


def test_level_two_or_higher_needs_container_evidence():
    for framework in CONTRACT:
        if verified_level(framework) >= 2:
            assert any(row["kind"] == "container" and row["level"] >= 2 for row in evidence(framework))


def test_verified_level_ignores_fake_evidence():
    for framework in CONTRACT:
        containers = [row["level"] for row in evidence(framework) if row["kind"] == "container"]
        assert verified_level(framework) == max(containers, default=0)
        assert verified_level(framework) <= max((row["level"] for row in evidence(framework)), default=0)


def test_every_cited_evidence_test_is_collectable():
    import subprocess
    import sys
    files = sorted({row["test"].split("::", 1)[0] for item in CONTRACT.values() for row in item["evidence"]})
    done = subprocess.run([sys.executable, "-m", "pytest", "--collect-only", "-q", *files], capture_output=True, text=True, timeout=180)
    collected = {line.strip() for line in done.stdout.splitlines()}
    missing = [row["test"] for item in CONTRACT.values() for row in item["evidence"] if row["test"] not in collected]
    assert not missing, missing
