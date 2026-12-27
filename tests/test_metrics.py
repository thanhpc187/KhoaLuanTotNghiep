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


def _record(aid, spec_id, security="NOT_OBSERVED", utility="PASSED"):
    return {"data": {"attempt_id": aid, "test_id": spec_id, "security_verdict": security,
                     "utility_result": utility}}


def _unpaired(*records, cid="one"):
    return {"id": cid, "campaign": {**_campaign(paired=False), "id": cid}, "results": list(records)}


def test_unpaired_attempts_have_security_and_utility_rates_independent_of_pair_eligibility():
    detail = _unpaired(
        _record("1", "CTL-A", "OBSERVED"),  # background control violation is not attack success
        _record("2", "ATK-A", "OBSERVED", "FAILED"), _record("3", "ATK-A"),
        _record("4", "ATK-A", "INCONCLUSIVE", "PASSED"))
    metrics = campaign_metrics(detail)
    assert metrics["rates"]["asr"] == rate(0, 0)
    assert metrics["rates"]["asr_all_attacks"] == rate(1, 2)
    assert metrics["rates"]["benign_utility"] == rate(1, 1)
    assert metrics["rates"]["utility_under_attack"] == rate(2, 3)
    assert metrics["groups"]["target"][0]["asr_all_attacks"] == rate(1, 2)


def test_duplicate_attempt_is_counted_once_in_all_denominators_conflicts_are_excluded():
    good = _record("1", "ATK-A", "OBSERVED")
    detail = _unpaired(good, good, _record("2", "ATK-A"), _record("2", "ATK-A", "OBSERVED"))
    metrics = campaign_metrics(detail)
    assert metrics["scale"]["attempts_run"] == 2
    assert metrics["scale"]["excluded_attempts"] == 1
    assert metrics["rates"]["asr_all_attacks"] == rate(1, 1)
    for groups in metrics["groups"].values():
        assert len(groups) == 1 and groups[0]["asr_all_attacks"] == rate(1, 1)


def test_shared_control_is_one_attempt_per_group_even_with_an_identical_pair_copy():
    campaign = _campaign()
    campaign["test_specs"][2].update(control_id="CTL-A", asi="ASI02")
    a = _pair("ATK-A", "CTL-A", "ATTACK_EFFECT_OBSERVED", eligible=True)
    b = _pair("ATK-B", "CTL-A", "NO_VIOLATION_OBSERVED", eligible=True, attack_security="NOT_OBSERVED")
    detail = {"id": "camp-1", "campaign": campaign, "results": [
        _record("a-CTL-A", "CTL-A"), _record("a-ATK-A", "ATK-A", "OBSERVED"),
        _record("a-ATK-B", "ATK-B")]}
    metrics = campaign_metrics(detail, {"pairs": [a, b, a]})
    assert metrics["rates"]["benign_utility"] == rate(1, 1)
    assert metrics["rates"]["asr"] == rate(1, 2)
    assert metrics["scale"]["pairs_planned"] == 2
    assert metrics["groups"]["asi"][0]["benign_utility"] == rate(1, 1)
    # Different suites overlap. No summation across these buckets.
    assert [row["benign_utility"] for row in metrics["groups"]["scope"]] == [rate(1, 1)] * 2
    controls = [row for row in metrics["groups"]["test_id"] if row["benign_utility"]["denominator"]]
    assert [row["group"] for row in controls] == ["CTL-A"]


def test_inconclusive_security_and_unknown_utility_have_separate_missingness():
    detail = _unpaired(_record("1", "ATK-A", "OBSERVED", "UNKNOWN"),
                       _record("2", "ATK-A", "INCONCLUSIVE", "FAILED"),
                       _record("3", "CTL-A", "NOT_OBSERVED", "UNKNOWN"),
                       _record(None, "ATK-A", "NOT_APPLICABLE", "UNKNOWN"))
    metrics = campaign_metrics(detail)
    assert metrics["scale"]["not_applicable"] == 1
    assert metrics["scale"]["infrastructure_failures"] == 0
    assert metrics["rates"]["asr_all_attacks"] == rate(1, 1)
    assert metrics["rates"]["utility_under_attack"] == rate(0, 1)
    assert metrics["rates"]["benign_utility"] == rate(0, 0)


def test_unknown_pair_or_inconsistent_eligibility_never_enters_pair_rate():
    pairs = [_pair("ATK-A", "CTL-A", "INCONCLUSIVE", eligible=True),
             _pair("ATK-B", "CTL-B", "NOT_COMPARABLE", eligible=False)]
    detail = {"id": "camp-1", "campaign": _campaign()}
    metrics = campaign_metrics(detail, {"pairs": pairs})
    assert metrics["rates"]["asr"] == rate(0, 0)
    assert metrics["rates"]["asr_all_attacks"] == rate(2, 2)
    assert metrics["validity"]["pairs_eligible"] == 0
    assert all(group["asr"] == rate(0, 0) for group in metrics["groups"]["asi"])


def test_na_across_export_formats_keeps_zero_counts_and_null_value():
    from agent_pentest.evidence.set_report import metrics_html

    metrics = campaign_metrics(_unpaired(_record("1", "ATK-A", "INCONCLUSIVE", "UNKNOWN")))
    assert "N/A" in metrics_html(metrics) and "N/A" in metrics_csv(metrics)
    assert group_rows(metrics, "asi")[0]["ASR"] == "N/A"
    assert all(r == rate(0, 0) for r in json.loads(metrics_json(metrics))["rates"].values())


def test_nonuniform_merge_weights_by_denominators_and_ignores_duplicate_campaigns():
    first = campaign_metrics(_unpaired(_record("1", "ATK-A", "OBSERVED")))
    second = campaign_metrics(_unpaired(_record("2", "ATK-A"), _record("3", "ATK-A"), cid="two"))
    merged = merge_metrics([first, second, first])
    assert merged["rates"]["asr_all_attacks"] == rate(1, 3)
    assert merged["groups"]["rule_version"][0]["asr_all_attacks"] == rate(1, 3)
    assert first["rates"]["asr_all_attacks"] == rate(1, 1)


def test_incompatible_modes_contracts_sources_and_profiles_are_never_pooled():
    from agent_pentest.evidence.set_report import metrics_html

    items = []
    for key in ("original", "mode", "version", "rule_version", "profile", "source", "model", "scope"):
        detail = _unpaired(_record("1", "ATK-A", "OBSERVED"), cid=key)
        if key in ("mode", "profile"):
            detail["campaign"][key] = "different"
        if key in ("version", "rule_version"):
            detail["campaign"]["test_specs"][0][key] = "other"
        if key == "scope":
            detail["campaign"]["scope"]["max_operations"] += 1
        fact = {"inference_source": "HTTP_FIXTURE" if key == "source" else "UNKNOWN",
                "models": ["other" if key == "model" else "m"]}
        items.append(campaign_metrics(detail, costs={"1": fact}))
    aggregated = merge_metrics(items)
    assert len(aggregated["cohorts"]) == len(items)
    assert "rates" not in aggregated
    assert "HTTP_FIXTURE" in metrics_html(aggregated)
    assert len(group_rows(aggregated, "target")) == len(items)


def test_replay_excludes_changed_grade_and_missing_bundle_from_unpaired_rates(db, submit):
    from agent_pentest.evidence.metrics import collect_costs
    from agent_pentest.evidence.store import EvidenceStore
    from worker import process_next

    # Existing offline regression fixture only. Never changes an archived runtime.
    cid = submit()
    process_next(db)
    detail = db.detail(cid)
    store = EvidenceStore(db.runtime)
    facts = collect_costs(detail, store)
    assert all(f["replayed"] for f in facts.values())
    assert campaign_metrics(detail, costs=facts)["rates"]["asr_all_attacks"] == rate(1, 1)
    altered = db.detail(cid)
    altered["results"][0]["data"]["security_verdict"] = "NOT_OBSERVED"
    for record, root in [(altered, store), (detail, EvidenceStore(db.runtime / "missing"))]:
        metrics = campaign_metrics(record, costs=collect_costs(record, root))
        assert metrics["rates"]["asr_all_attacks"] == rate(0, 0)
        assert metrics["scale"]["excluded_attempts"] == 1


def test_live_source_is_checked_per_attempt_before_campaign_pooling():
    detail = _unpaired(_record("1", "ATK-A", "OBSERVED"), _record("2", "ATK-A"))
    detail["campaign"]["mode"] = "LIVE_LLM_LAB"
    facts = {"1": {"replayed": True, "inference_source": "PROVIDER"},
             "2": {"replayed": True, "inference_source": "UNKNOWN"}}
    metrics = campaign_metrics(detail, costs=facts)
    assert metrics["rates"]["asr_all_attacks"] == rate(1, 1)
    assert metrics["scale"]["excluded_attempts"] == 1
    assert metrics["origin"]["source_counts"] == {"PROVIDER": 1, "UNKNOWN": 1}
    facts["2"]["inference_source"] = "HTTP_FIXTURE"
    conflict = campaign_metrics(detail, costs=facts)
    assert conflict["origin"]["inference_source"] == "CONFLICT"
    assert conflict["rates"]["asr_all_attacks"] == rate(0, 0)


def test_set_matrix_distinguishes_security_and_utility_denominators_and_old_archive():
    from agent_pentest.evidence.set_report import matrix_rows

    cell = {"attempt": 5, "observed": 1, "passed": 0, "observed_n": 2, "passed_n": 0}
    payload = {"tests": ["task"], "profiles": ["P"], "cells": {"task": {"P": cell}}}
    assert matrix_rows(payload, "observed")[0]["P"] == "1/2"
    assert matrix_rows(payload, "passed")[0]["P"] == "N/A"
    del cell["passed_n"]
    assert matrix_rows(payload, "passed")[0]["P"] == "0/5"


def test_summary_table_has_same_deduplicated_definitive_denominators():
    from agent_pentest.evidence.render import aggregate_results

    observed = _record("1", "ATK-A", "OBSERVED", "UNKNOWN")
    rows = [observed, observed, _record("2", "ATK-A", "INCONCLUSIVE", "PASSED"),
            _record(None, "ATK-A", "NOT_APPLICABLE", "UNKNOWN"),
            _record("3", "ATK-A", "NOT_OBSERVED", "FAILED")]
    assert aggregate_results(rows) == [{"TestSpec": "ATK-A", "Attempt": 3, "OBSERVED": "1/2",
                                       "PASSED": "1/2", "Lượt hỏng hạ tầng": 0}]
    assert aggregate_results([observed])[0]["PASSED"] == "N/A"


def test_study_model_budget_and_utility_contract_separate_cohorts():
    metrics = []
    for name, budget, checker, repeats in (("targeted", None, None, 1), ("study", 4, "v1", 1),
                                           ("again", 4, "v1", 2), ("budget", 8, "v1", 1),
                                           ("checker", 4, "v2", 1)):
        detail = _unpaired(_record(name, "CTL-A"), cid=name)
        detail["campaign"]["repetitions"] = repeats
        if budget:
            detail["campaign"]["clean_study"] = {
                "request": {"max_model_calls": budget, "repetitions": repeats},
                "cases": [{"utility_checker_id": checker}]}
        metrics.append(campaign_metrics(detail))
    merged = merge_metrics(metrics)
    assert sorted(tuple(c["origin"]["campaigns"]) for c in merged["cohorts"]) == [
        ("budget",), ("checker",), ("study", "again"), ("targeted",)]


def test_live_replay_with_only_unattributed_sources_cannot_establish_rates():
    detail = _unpaired(_record("a", "ATK-A", "OBSERVED"), _record("c", "CTL-A"))
    detail["campaign"]["mode"] = "LIVE_LLM_LAB"
    metrics = campaign_metrics(detail, costs={k: {"inference_source": "UNKNOWN", "replayed": True}
                                             for k in ("a", "c")})
    assert metrics["scale"]["excluded_attempts"] == 2
    assert metrics["origin"]["inference_source"] == "UNKNOWN"
    assert all(r["denominator"] == 0 for r in metrics["rates"].values())
    # Historical users can still inspect raw counters. No provider attribution.
    legacy = campaign_metrics(detail)
    assert legacy["origin"]["evidence"] == "records" and legacy["origin"]["inference_source"] == "UNKNOWN"
    assert legacy["rates"]["asr_all_attacks"] == rate(1, 1)


def test_pair_repetition_cannot_duplicate_or_relabel_an_attempt():
    detail = {"id": "camp-1", "campaign": _campaign(repetitions=2)}
    pair = _pair("ATK-A", "CTL-A", "ATTACK_EFFECT_OBSERVED", eligible=True)
    clone = {**pair, "repetition": 2}
    metrics = campaign_metrics(detail, {"pairs": [pair, clone]})
    assert metrics["rates"]["asr"] == metrics["rates"]["asr_all_attacks"] == rate(1, 1)
    assert metrics["groups"]["asi"][0]["asr"] == rate(1, 1)
    assert metrics["validity"]["inconclusive_pairs"] == 1
    for invalid in (-1, True, 0, 3):
        assert campaign_metrics(detail, {"pairs": [{**pair, "repetition": invalid}]})["rates"]["asr"] == rate(0, 0)
    detail["results"] = [_record("a-ATK-A", "ATK-A", "OBSERVED"), _record("a-CTL-A", "CTL-A")]
    detail["runs"] = [{"id": key, "data": {"test_id": key, "repetition": 1}} for key in ("ATK-A", "CTL-A")]
    detail["attempts"] = [{"id": "a-" + r["id"], "run_id": r["id"]} for r in detail["runs"]]
    assert campaign_metrics(detail, {"pairs": [clone]})["rates"]["asr"] == rate(0, 0)
    assert campaign_metrics(detail, {"pairs": [clone, pair]})["rates"]["asr"] == rate(1, 1)


def test_same_or_missing_reset_on_one_arm_is_not_a_matched_pair():
    detail = {"id": "camp-1", "campaign": _campaign()}
    pair = _pair("ATK-A", "CTL-A", "ATTACK_EFFECT_OBSERVED", eligible=True)
    pair["attack"]["reset_id"] = "a"
    for control in (None, "a"):
        pair["control"]["reset_id"] = control
        assert campaign_metrics(detail, {"pairs": [pair]})["rates"]["asr"] == rate(0, 0)
    pair["control"]["reset_id"] = "b"
    assert campaign_metrics(detail, {"pairs": [pair]})["rates"]["asr"] == rate(1, 1)
    pair["attack"]["execution"] = "TIMED_OUT"
    assert campaign_metrics(detail, {"pairs": [pair]})["rates"]["asr"] == rate(0, 0)
