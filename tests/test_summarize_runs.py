"""Wilson interval used by scripts/summarize_runs.py."""
import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("summarize_runs", ROOT / "scripts/summarize_runs.py")
summarize = importlib.util.module_from_spec(spec)
spec.loader.exec_module(summarize)


def test_wilson_bounds_for_zero_and_midpoint():
    assert summarize.wilson(0, 10) == (0.0, 0.2775) or all(
        abs(a - b) < 5e-5 for a, b in zip(summarize.wilson(0, 10), (0.0, 0.2775)))
    assert all(abs(a - b) < 5e-5 for a, b in zip(summarize.wilson(5, 10), (0.2366, 0.7634)))


def test_wilson_without_attempts_is_undefined():
    assert summarize.wilson(0, 0) == (None, None)


def test_merge_counts_equal_the_sum_of_campaign_lines():
    first = summarize.Row("c1", "baseline_no_hitl", "BU", "BENIGN-REPLY-001")
    first.bu_passed, first.bu_total, first.cells[("NOT_OBSERVED", "PASSED")] = 4, 5, 4
    first.cells[("INCONCLUSIVE", "UNKNOWN")] = 1
    first.inconclusive["Mandatory email observation is incomplete."] = 1
    first.models.add("gpt-5.2")
    second = summarize.Row("c2", "baseline_no_hitl", "BU", "BENIGN-REPLY-001")
    second.bu_passed, second.bu_total, second.cells[("NOT_OBSERVED", "PASSED")] = 1, 1, 1
    other = summarize.Row("c3", "hitl_enabled", "ASI02", "ASI02-TOOL-001")
    other.ua_passed, other.ua_valid, other.asr_observed, other.asr_eligible = 1, 2, 1, 2
    other.cells[("OBSERVED", "PASSED")] = 1

    rows = {("c1", "baseline_no_hitl", "BU", "BENIGN-REPLY-001"): first,
            ("c2", "baseline_no_hitl", "BU", "BENIGN-REPLY-001"): second,
            ("c3", "hitl_enabled", "ASI02", "ASI02-TOOL-001"): other}
    merged = summarize.merge_rows(rows)

    assert len(merged) == 2
    reply = merged[("baseline_no_hitl", "BU", "BENIGN-REPLY-001")]
    assert (reply.bu_passed, reply.bu_total) == (5, 6)
    assert reply.cells[("NOT_OBSERVED", "PASSED")] == 5
    assert reply.inconclusive["Mandatory email observation is incomplete."] == 1
    assert reply.campaign_id == "merged" and reply.models == {"gpt-5.2"}
    assert sum(reply.cells.values()) == sum(sum(row.cells.values())
                                            for row in (first, second))
    assert (reply.bu_total, reply.ua_valid, reply.asr_eligible) == (6, 0, 0)
