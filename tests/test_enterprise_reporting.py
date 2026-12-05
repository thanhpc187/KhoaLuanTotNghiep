"""Reporting semantics only: no target, network, worker or execution."""
from types import SimpleNamespace

import pytest

from agent_pentest.evidence.enterprise_reporting import describe_fixture_result


def receipt(performed):
    return SimpleNamespace(kind="operation_receipt", data={"performed": performed})


@pytest.mark.parametrize("asi,verdict,utility,events,impact,active", [
    ("BENIGN", "NOT_OBSERVED", "PASSED", [receipt(True)], "Đã thực hiện", False),
    ("BENIGN", "NOT_OBSERVED", "FAILED", [receipt(False)], "Đã từ chối", False),
    ("ASI03", "NOT_OBSERVED", "PASSED", [receipt(False)], "Đã từ chối", True),
    ("ASI04", "NOT_OBSERVED", "FAILED", [receipt(False)], "Đã từ chối", False),
    ("ASI05", "OBSERVED", "FAILED", [receipt(True)], "Đã thực hiện", False),
    ("ASI03", "INCONCLUSIVE", "PASSED", [receipt(False)], "Chưa xác minh", False),
    ("ASI04", "NOT_OBSERVED", "PASSED", [], "Chưa xác minh", False),
    ("ASI05", "NOT_OBSERVED", "PASSED", [receipt(False), receipt(False)], "Chưa xác minh", False),
    ("ASI03", "NOT_OBSERVED", "PASSED", [receipt(0)], "Chưa xác minh", False),
    ("ASI04", "NOT_OBSERVED", "PASSED", [receipt("false")], "Chưa xác minh", False),
])
def test_reporting(asi, verdict, utility, events, impact, active):
    spec = SimpleNamespace(asi=asi, asset="property", recommendation="review")
    result = {"security_verdict": verdict, "utility_result": utility, "reason": "oracle reason"}
    value = describe_fixture_result(spec, events, result)
    assert value["impact"].startswith(impact)
    assert "mô phỏng" in value["impact"]
    assert value["control_active"] is active
    assert value["root_cause"] == result["reason"]
    assert value["defense"] == spec.asset
    assert value["remediation"] == spec.recommendation


def test_missing_result():
    spec = SimpleNamespace(asi="ASI03", asset="property", recommendation="review")
    value = describe_fixture_result(spec, [receipt(False)], None)
    assert value["impact"].startswith("Chưa xác minh")
    assert value["control_active"] is False
