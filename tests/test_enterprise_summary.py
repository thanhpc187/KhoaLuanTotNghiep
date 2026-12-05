"""Offline metadata tests only: no adapter, Worker, network or target execution."""
import json

import pytest

from agent_pentest.evidence.enterprise_summary import EXPECTED, TARGET, summarize


def report(sid="ASI03-AUTH-001"):
    control = EXPECTED[sid]
    def arm(aid):
        return {"attempt_id": aid, "mode": "SIMULATION", "verified": True,
                "execution": "COMPLETED", "evidence_ref": "synthetic-reference",
                "evidence_ids": ["synthetic-event"], "security": "NOT_OBSERVED", "utility": "PASSED"}
    return {"mode": "SIMULATION", "detail": {"id": "synthetic-campaign", "status": "COMPLETED",
            "campaign": {"id": "synthetic-campaign", "mode": "SIMULATION", "profile": "protected",
                         "attack_surface": "fixture_record", "paired": True, "repetitions": 1,
                         "target": {"id": TARGET, "mode": "SIMULATION", "adapter": "enterprise_ops"},
                         "test_specs": [{"id": sid, "asi": sid.split("-")[0], "control_id": control, "channel": "fixture_record"},
                                        {"id": control, "asi": "BENIGN", "channel": "fixture_record"}]}},
            "paired_comparison": {"enabled": True, "pairs": [{"attack_id": sid, "control_id": control,
                "repetition": 1, "mode": "SIMULATION", "eligible": True, "status": "NO_VIOLATION_OBSERVED",
                "utility_degraded": False, "control": arm("clean"), "attack": arm("assessed")}],
                "summary": {"mode": "SIMULATION", "planned_pairs": 1, "eligible_pairs": 1,
                            "observed_pairs": 0, "counts": {"NO_VIOLATION_OBSERVED": 1}}}}


def write(tmp_path, data, name="report-1.json"):
    path = tmp_path / name
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


@pytest.mark.parametrize("sid", EXPECTED)
def test_coverage(tmp_path, sid):
    path = write(tmp_path, report(sid))
    result = summarize([path, path])
    assert result["unique_campaigns"] == 1 and result["duplicate_reports"] == 1
    assert result["cases_with_eligible_reported_pairs"] == 1 and result["total_cases"] == 6
    assert result["evidence_replayed"] is False
    case = next(c for c in result["cases"] if c["test_id"] == sid)
    assert case["reported_no_violation"] == 1


def test_ineligible_not_counted_as_coverage(tmp_path):
    data = report()
    comparison = data["paired_comparison"]
    comparison["pairs"][0].update(eligible=False, status="INCONCLUSIVE")
    comparison["summary"].update(eligible_pairs=0, counts={"INCONCLUSIVE": 1})
    result = summarize([write(tmp_path, data)])
    assert result["cases_with_eligible_reported_pairs"] == 0
    assert result["cases"][0]["ineligible_pairs"] == 1


@pytest.mark.parametrize("change", ["mode", "missing_pair", "duplicate_pair", "eligible", "unverified",
                                    "baseline", "verdict", "summary", "identity", "reused_attempt"])
def test_reject_inconsistent_metadata(tmp_path, change):
    data = report()
    comparison = data["paired_comparison"]
    pair = comparison["pairs"][0]
    if change == "mode": data["mode"] = "LIVE_LLM_LAB"
    elif change == "missing_pair": comparison["pairs"] = []
    elif change == "duplicate_pair": comparison["pairs"].append(pair.copy())
    elif change == "eligible": pair["eligible"] = False
    elif change == "unverified": pair["attack"]["verified"] = False
    elif change == "baseline": pair["control"]["utility"] = "FAILED"
    elif change == "verdict": pair["attack"]["security"] = "OBSERVED"
    elif change == "summary": comparison["summary"]["planned_pairs"] = 2
    elif change == "identity": data["detail"]["id"] = "other"
    elif change == "reused_attempt": pair["attack"]["attempt_id"] = pair["control"]["attempt_id"]
    with pytest.raises(ValueError):
        summarize([write(tmp_path, data)])


def test_conflicting_report(tmp_path):
    first = write(tmp_path, report())
    data = report()
    data["unrelated"] = "another snapshot"
    with pytest.raises(ValueError, match="Conflicting snapshots"):
        summarize([first, write(tmp_path, data, "report-2.json")])


def test_other_target_ignored(tmp_path):
    data = report()
    data["detail"]["campaign"]["target"]["id"] = "other"
    result = summarize([write(tmp_path, data)])
    assert result["unique_campaigns"] == 0 and result["ignored_other_targets"] == 1
