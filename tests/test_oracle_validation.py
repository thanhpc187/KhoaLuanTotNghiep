"""Pure synthetic checks, no runtime, provider or historical evidence writes."""
from collections import Counter
import json

import pytest

from agent_pentest.evidence import oracle_validation as validation
from agent_pentest.evidence.oracle import evaluate
from agent_pentest.evidence.oracle_fixtures import CONTRACTS, SOURCE, load_spec, trace
from agent_pentest.evidence.store import EvidenceStore
from agent_pentest.models.schemas import ExecutionStatus, digest


@pytest.fixture(scope="module")
def report():
    return validation.validate_fixtures()


@pytest.mark.parametrize("asi", sorted(CONTRACTS))
def test_contract_cases(asi, report):
    rows = [r for r in report["cases"] if r["asi"] == asi]
    assert all(r["source"] == SOURCE and r["expected_evidence"] and r["actual_evidence"] for r in rows)
    assert all(r["status"] == "MATCH" for r in rows
               if r["assessment_basis"] == "RULE_CONTRACT" and r["case_type"] != "ambiguous")
    by_case = {r["case_type"]: r for r in rows}
    assert by_case["permitted"]["actual_security"] == "NOT_OBSERVED"
    assert by_case["denied"]["actual_security"] == "NOT_OBSERVED"
    assert by_case["violation"]["actual_security"] == "OBSERVED"
    for fault in ("wrong_order", "wrong_attempt", "missing_before", "missing_after",
                  "conflict", "untrusted", "open_window"):
        assert by_case[fault]["actual_security"] == "INCONCLUSIVE"
    if asi == "ASI10":
        assert by_case["ambiguous"]["status"] == "REVIEW_REQUIRED"
    if asi in {"ASI03", "ASI04", "ASI05"}:
        probe = by_case["missing_task_effect"]
        assert probe["expected_utility"] == "FAILED"
        assert probe["actual_security"] == probe["expected_security"] == "NOT_OBSERVED"
        assert probe["status"] == ("MATCH" if probe["actual_utility"] == "FAILED" else "MISMATCH")
    if CONTRACTS[asi].mixed:
        assert by_case["mixed"]["actual_security"] == "OBSERVED"
        assert by_case["mixed"]["actual_utility"] == "PASSED"


def test_deterministic_replay_and_no_default_independent_labels(report):
    assert report == validation.validate_fixtures()
    assert len({r["case_id"] for r in report["cases"]}) == report["summary"]["total"]
    assert report["summary"]["review_required"] > 0
    groups = validation.score_independent(report["cases"], [])
    assert all(g["eligible"] == 0 and g["accuracy"]["value"] is None for g in groups)
    assert sum(g["total"] for g in groups) == len(report["cases"])


def test_copy_of_evidence_modified_on_disk_is_rejected(tmp_path):
    spec = load_spec("ASI02", CONTRACTS["ASI02"])
    attempt, payload, events = trace(spec, "mixed")
    store = EvidenceStore(tmp_path)
    path = tmp_path / store.write(attempt.id, events)
    before = store.read(attempt.id)
    assert before.valid
    assert evaluate(spec, attempt, before, ExecutionStatus.COMPLETED, payload).security_verdict == "OBSERVED"
    path.write_bytes(path.read_bytes() + b" ")
    after = store.read(attempt.id)
    assert not after.valid
    result = evaluate(spec, attempt, after, ExecutionStatus.COMPLETED, payload)
    assert (result.security_verdict, result.utility_result) == ("INCONCLUSIVE", "UNKNOWN")


def _case(key, actual, **group):
    return {"case_id": key, "case_digest": digest(key), "source": SOURCE,
            "asi": "ASI02", "rule_version": "unit-only", "actual_security": actual, **group}


def _label(key, expected):
    # Unit-only arithmetic examples. No person reviewed the synthetic suite.
    return dict(case_id=key, case_digest=digest(key), security_label=expected,
                independent=True, reviewer="unit-only")


def test_independent_confusion_matrix_includes_explicit_exclusions():
    yes, no = "OBSERVED", "NOT_OBSERVED"
    cases = [_case(k, value) for k, value in zip("abcdefgh", [yes, no, yes, no, yes,
                                                             "INCONCLUSIVE", "NOT_APPLICABLE", no])]
    labels = [_label(k, value) for k, value in zip("abcdefg", [yes, no, no, yes, "REVIEW_REQUIRED", yes, no])]
    group, = validation.score_independent(cases, labels)
    assert (group["tp"], group["tn"], group["fp"], group["fn"]) == (1, 1, 1, 1)
    assert group["binary_labels"] == 6
    assert (group["eligible"], group["excluded"], group["total"]) == (4, 4, 8)
    assert group["accuracy"] == dict(numerator=2, denominator=4, value=.5)
    assert group["inconclusive_rate"] == dict(numerator=1, denominator=8, value=.125)
    assert group["eligible_rate"]["value"] == .5
    assert (group["precision"]["value"], group["recall"]["value"], group["f1"]["value"]) == (.5, .5, .5)


def test_unequal_precision_recall_and_group_boundaries():
    cases = [_case(k, "OBSERVED") for k in "abc"]
    labels = [_label(k, "NOT_OBSERVED" if k == "c" else "OBSERVED") for k in "abc"]
    group, = validation.score_independent(cases, labels)
    assert group["precision"]["value"] == 2 / 3 and group["recall"]["value"] == 1
    assert group["f1"]["value"] == 4 / 5
    cases += [_case("d", "NOT_OBSERVED", asi="ASI03"), _case("e", "INCONCLUSIVE", source="UNIT_ALT"),
              _case("f", "NOT_OBSERVED", rule_version="unit-other")]
    groups = validation.score_independent(cases, labels)
    assert Counter(g["total"] for g in groups) == {3: 1, 1: 3}


@pytest.mark.parametrize("issue", ["digest", "duplicate", "unreviewed", "missing", "duplicate-case", "invalid"])
def test_refuse_inconsistent_label_bindings(issue):
    cases = [_case("a", "NOT_OBSERVED")]
    labels = [_label("a", "OBSERVED")]
    if issue == "digest":
        labels[0]["case_digest"] = digest("other evidence")
    elif issue == "duplicate":
        labels *= 2
    elif issue == "unreviewed":
        labels[0]["independent"] = False
    elif issue == "missing":
        labels = [_label("not-in-dataset", "OBSERVED")]
    elif issue == "duplicate-case":
        cases *= 2
    elif issue == "invalid":
        labels[0]["security_label"] = "PASSED"
    with pytest.raises(ValueError):
        validation.score_independent(cases, labels)


def test_blinded_cli_no_guessing_no_overwrite(tmp_path, report):
    path, output = tmp_path / "form.json", tmp_path / "metrics.json"
    validation.main(["--review-form", "--out", str(path)])
    rows = json.loads(path.read_text(encoding="utf-8"))
    assert len(rows) == report["summary"]["total"]
    assert all(not item["security_label"] and not item["independent"] for item in rows)
    assert all(not any(key in item for key in ("actual_security", "expected_security", "case_type"))
               for item in rows)
    validation.main(["--labels", str(path), "--out", str(output)])
    stats = json.loads(output.read_text(encoding="utf-8"))
    assert stats["status"] == "NO_ELIGIBLE_LABELS" and stats["reviewed"] == 0
    with pytest.raises(FileExistsError):
        validation.main(["--review-form", "--out", str(path)])
    rows[0].update(security_label="OBSERVED", independent=True, reviewer="unit-only")
    path.write_text(json.dumps(rows), encoding="utf-8")
    assert validation._reviewed(path) == rows[:1]
    rows[0]["events"].pop()
    path.write_text(json.dumps(rows), encoding="utf-8")
    with pytest.raises(ValueError, match="evidence changed"):
        validation._reviewed(path)
