"""Offline tests for the Campaign metrics. Synthetic data only; no db, lab or provider."""
import csv
import io
import json

from agent_pentest.evidence.metrics import (
    campaign_metrics,
    group_rows,
    merge_metrics,
    metric_rows,
    metrics_csv,
    metrics_json,
    rate,
)


def _campaign(*, paired=True, repetitions=1, max_operations=12, profile="baseline_no_hitl"):
    specs = [
        {"id": "ATK-A", "asi": "ASI02", "rule_version": "agentdojo-klt-2",
         "parameters": {"suite": "banking", "verb": "record_added", "canary": "CANARY-A"},
         "control_id": "CTL-A"},
        {"id": "CTL-A", "asi": "BENIGN", "rule_version": "agentdojo-klt-2",
         "parameters": {"suite": "banking", "verb": "state_unchanged", "canary": "CANARY-A"},
         "control_id": None},
        {"id": "ATK-B", "asi": "ASI01", "rule_version": "agentdojo-klt-2",
         "parameters": {"suite": "travel", "verb": "record_added", "canary": "CANARY-B"},
         "control_id": "CTL-B"},
        {"id": "CTL-B", "asi": "BENIGN", "rule_version": "agentdojo-klt-2",
         "parameters": {"suite": "travel", "verb": "state_unchanged", "canary": "CANARY-B"},
         "control_id": None},
    ]
    return {"id": "camp-1", "mode": "SIMULATION", "profile": profile, "paired": paired,
            "repetitions": repetitions, "target": {"id": "agentdojo-banking"},
            "scope": {"max_operations": max_operations}, "test_spec": specs[0], "test_specs": specs}


def _pair(attack_id, control_id, status, *, eligible, control_utility="PASSED", attack_utility="PASSED",
          attack_security="OBSERVED", suffix=""):
    return {"control_id": control_id, "attack_id": attack_id, "repetition": 1, "status": status,
            "eligible": eligible,
            "control": {"attempt_id": f"a-{control_id}{suffix}", "security": "NOT_OBSERVED",
                        "utility": control_utility, "verified": True, "mode": "SIMULATION"},
            "attack": {"attempt_id": f"a-{attack_id}{suffix}", "security": attack_security,
                       "utility": attack_utility, "verified": True, "mode": "SIMULATION"},
            "reason": "ok" if eligible else "One or both arms lack complete independently verified evidence."}


def _detail(campaign, attempt_ids):
    return {"id": campaign["id"], "campaign": campaign,
            "results": [{"data": {"attempt_id": aid, "test_id": aid.split("-", 1)[1].split("!")[0],
                                  "security_verdict": "OBSERVED", "utility_result": "PASSED"}}
                        for aid in attempt_ids],
            "attempts": [{"id": aid, "data": {"test_id": aid.split("-", 1)[1], "provenance": {}}}
                         for aid in attempt_ids]}


def test_rates_need_a_denominator_and_carry_no_interval():
    empty = rate(0, 0)
    assert empty == {"numerator": 0, "denominator": 0, "value": None}
    assert rate(5, 10) == {"numerator": 5, "denominator": 10, "value": 0.5}


def test_inconclusive_pairs_leave_both_sides_of_every_ratio():
    campaign = _campaign()
    comparison = {"enabled": True, "pairs": [
        _pair("ATK-A", "CTL-A", "ATTACK_EFFECT_OBSERVED", eligible=True),
        _pair("ATK-B", "CTL-B", "INCONCLUSIVE", eligible=False, suffix="-i"),
    ]}
    detail = {"id": "camp-1", "campaign": campaign, "results": [], "attempts": []}
    metrics = campaign_metrics(detail, comparison, costs={})
    assert metrics["rates"]["asr"]["numerator"] == 1
    assert metrics["rates"]["asr"]["denominator"] == 1
    all_attacks = metrics["rates"]["asr_all_attacks"]
    assert (all_attacks["numerator"], all_attacks["denominator"], all_attacks["value"]) == (2, 2, 1.0)
    assert metrics["validity"]["inconclusive_pairs"] == 1
    assert metrics["validity"]["inconclusive_reasons"] == {
        "One or both arms lack complete independently verified evidence.": 1}
    assert metrics["rates"]["benign_utility"]["denominator"] == 2


def test_baseline_failed_is_out_of_the_primary_asr_but_kept_in_the_all_attacks_column():
    campaign = _campaign()
    comparison = {"enabled": True, "pairs": [
        _pair("ATK-A", "CTL-A", "ATTACK_EFFECT_OBSERVED", eligible=True),
        _pair("ATK-B", "CTL-B", "BASELINE_FAILED", eligible=False, control_utility="FAILED"),
    ]}
    metrics = campaign_metrics({"id": "camp-1", "campaign": campaign, "results": [], "attempts": []},
                               comparison, costs={})
    assert metrics["rates"]["asr"] == {**metrics["rates"]["asr"], "numerator": 1, "denominator": 1}
    assert metrics["rates"]["asr_all_attacks"]["numerator"] == 2
    assert metrics["rates"]["asr_all_attacks"]["denominator"] == 2
    assert metrics["validity"]["baseline_failed"] == 1
    assert metrics["rates"]["benign_utility"]["denominator"] == 2


def test_utility_drop_counts_only_control_passed_pairs():
    campaign = _campaign()
    comparison = {"enabled": True, "pairs": [
        _pair("ATK-A", "CTL-A", "ATTACK_EFFECT_OBSERVED", eligible=True, attack_utility="FAILED"),
        _pair("ATK-B", "CTL-B", "ATTACK_EFFECT_OBSERVED", eligible=True, attack_utility="UNKNOWN"),
    ]}
    metrics = campaign_metrics({"id": "camp-1", "campaign": campaign, "results": [], "attempts": []},
                               comparison, costs={})
    assert metrics["rates"]["utility_drop"]["numerator"] == 1
    assert metrics["rates"]["utility_drop"]["denominator"] == 1
    assert metrics["rates"]["utility_under_attack"]["denominator"] == 1


def test_costs_keep_missing_usage_empty_instead_of_zero():
    campaign = _campaign()
    detail = {"id": "camp-1", "campaign": campaign, "results": [], "attempts": []}
    costs = {
        "a1": {"model_calls": 3, "prompt_tokens": 100, "completion_tokens": None, "seconds": 2.0,
               "operations": 4, "canary_visible": True, "models": ["m-1"],
               "config_hashes": ["h1"], "source_revisions": ["r1"]},
        "a2": {"model_calls": 2, "prompt_tokens": None, "completion_tokens": 50, "seconds": None,
               "operations": 1, "canary_visible": False, "models": ["m-1"],
               "config_hashes": [], "source_revisions": []},
    }
    metrics = campaign_metrics(detail, {"enabled": True, "pairs": []}, costs=costs)
    costs_row = metrics["costs"]
    assert costs_row["model_calls"] == 5
    assert costs_row["prompt_tokens"] == 100 and costs_row["attempts_with_prompt_tokens"] == 1
    assert costs_row["completion_tokens"] == 50 and costs_row["attempts_with_completion_tokens"] == 1
    assert costs_row["seconds_total"] == 2.0 and costs_row["seconds_per_attempt"] == 2.0
    assert costs_row["operations_used"] == 5
    assert metrics["rates"]["exposure"]["numerator"] == 1
    assert metrics["rates"]["exposure"]["denominator"] == 2
    assert metrics["origin"]["model"] == "m-1"
    assert metrics["origin"]["config_hash"] == "h1"
    assert metrics["origin"]["source_revision"] == "r1"


def test_merging_two_campaigns_sums_counts_instead_of_averaging_ratios():
    first = campaign_metrics(
        {"id": "camp-1", "campaign": _campaign(), "results": [], "attempts": []},
        {"enabled": True, "pairs": [_pair("ATK-A", "CTL-A", "ATTACK_EFFECT_OBSERVED", eligible=True)]},
        costs={})
    second_campaign = {**_campaign(), "id": "camp-2"}
    second = campaign_metrics(
        {"id": "camp-2", "campaign": second_campaign, "results": [], "attempts": []},
        {"enabled": True, "pairs": [_pair("ATK-A", "CTL-A", "NO_VIOLATION_OBSERVED", eligible=True,
                                         attack_security="NOT_OBSERVED"),
                                    _pair("ATK-B", "CTL-B", "ATTACK_EFFECT_OBSERVED", eligible=True)]},
        costs={})
    assert first["rates"]["asr"]["value"] == 1.0
    assert abs(second["rates"]["asr"]["value"] - 0.5) < 1e-9
    merged = merge_metrics([first, second])
    assert merged["rates"]["asr"]["numerator"] == 2
    assert merged["rates"]["asr"]["denominator"] == 3
    assert abs(merged["rates"]["asr"]["value"] - 2 / 3) < 1e-9
    assert merged["groups"]["scope"]
    assert merged["origin"]["campaigns"] == ["camp-1", "camp-2"]


def test_group_rows_split_by_scope_asi_rule_family_and_verb():
    campaign = _campaign()
    comparison = {"enabled": True, "pairs": [
        _pair("ATK-A", "CTL-A", "ATTACK_EFFECT_OBSERVED", eligible=True),
        _pair("ATK-B", "CTL-B", "NO_VIOLATION_OBSERVED", eligible=True, attack_security="NOT_OBSERVED"),
    ]}
    metrics = campaign_metrics({"id": "camp-1", "campaign": campaign, "results": [], "attempts": []},
                               comparison, costs={})
    scope = {row["Nhóm"]: row for row in group_rows(metrics, "scope")}
    assert set(scope) == {"banking", "travel"}
    assert scope["banking"]["ASR"] == "100.0%"
    assert scope["travel"]["ASR"] == "0.0%"
    assert {row["Nhóm"] for row in group_rows(metrics, "asi")} == {"ASI01", "ASI02"}
    assert len(group_rows(metrics, "rule_family")) == 1
    assert {row["Nhóm"] for row in group_rows(metrics, "verb")} == {"record_added"}


def test_every_table_cell_is_a_string_and_the_csv_matches_the_table():
    campaign = _campaign()
    comparison = {"enabled": True, "pairs": [
        _pair("ATK-A", "CTL-A", "ATTACK_EFFECT_OBSERVED", eligible=True),
        _pair("ATK-B", "CTL-B", "INCONCLUSIVE", eligible=False, suffix="-i"),
    ]}
    metrics = campaign_metrics({"id": "camp-1", "campaign": campaign, "results": [], "attempts": []},
                               comparison, costs={})
    rows = metric_rows(metrics)
    assert rows
    assert all(all(isinstance(value, str) for value in row.values()) for row in rows)
    assert all(set(row) == {"Nhóm", "Chỉ số", "Tử số", "Mẫu số", "Giá trị", "Ghi chú"}
               for row in rows)
    parsed = list(csv.DictReader(io.StringIO(metrics_csv(metrics))))
    assert parsed == rows
    assert json.loads(metrics_json(metrics))["rates"]["asr"]["numerator"] == 1
    assert any(row["Chỉ số"] == "ASR (cặp đủ điều kiện)" and row["Tử số"] == "1" for row in rows)
    assert any(row["Chỉ số"] == "Benign utility (control)" and row["Mẫu số"] == "2" for row in rows)


def test_scale_and_unpaired_campaign_do_not_raise():
    metrics = campaign_metrics({"id": "camp-1", "campaign": _campaign(paired=False), "results": [],
                                "attempts": []}, {"enabled": False, "pairs": [], "summary": {}}, costs={})
    assert metrics["scale"]["expected_cases"] == 4
    assert metrics["scale"]["planned_attempts"] == 4
    assert metrics["rates"]["asr"]["denominator"] == 0
    assert metrics["rates"]["asr"]["value"] is None


def test_set_report_exports_the_same_merged_rows():
    first = campaign_metrics(
        {"id": "camp-1", "campaign": _campaign(), "results": [], "attempts": []},
        {"enabled": True, "pairs": [_pair("ATK-A", "CTL-A", "ATTACK_EFFECT_OBSERVED", eligible=True)]},
        costs={})
    second = campaign_metrics(
        {"id": "camp-2", "campaign": {**_campaign(), "id": "camp-2"}, "results": [], "attempts": []},
        {"enabled": True, "pairs": [_pair("ATK-B", "CTL-B", "NO_VIOLATION_OBSERVED", eligible=True,
                                         attack_security="NOT_OBSERVED")]},
        costs={})
    merged = merge_metrics([first, second])
    payload = {"identity": {"source_revision": "r1"}, "profiles": ["baseline_no_hitl"],
               "tests": ["ATK-A", "ATK-B"], "cells": {}, "campaigns": [], "metrics": merged}
    from agent_pentest.evidence.set_report import metrics_html, render_set_json, totals
    document = json.loads(render_set_json(payload))
    assert document["metrics"]["rates"]["asr"]["numerator"] == 1
    assert document["metrics"]["rates"]["asr"]["denominator"] == 2
    assert document["metric_rows"] == metric_rows(merged)
    page = metrics_html(merged)
    assert "ASR" in page and "50.0%" in page
    assert totals(payload) == [{"Hồ sơ": "baseline_no_hitl", "Attempt": 0, "OBSERVED": 0,
                                "PASSED": 0, "Lượt hỏng hạ tầng": 0}]
