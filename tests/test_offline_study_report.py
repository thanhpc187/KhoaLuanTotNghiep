import json
from pathlib import Path
from zipfile import ZipFile

import pytest

from agent_pentest.evidence.offline_report import _groups
from agent_pentest.models.schemas import digest
from agent_pentest.offline_study import main


@pytest.fixture
def archived_inputs(tmp_path):
    archive = Path(__file__).resolve().parents[1] / "sample-results/phase3-clean-http.zip"
    with ZipFile(archive) as zipped:
        zipped.extractall(tmp_path)
    index = json.loads((tmp_path / "index.json").read_bytes())
    reports = [tmp_path / c["report_json"] for c in index["campaigns"]]
    base = next(tmp_path / c["report_json"] for c in index["campaigns"]
                if c["profile"] == "baseline_no_hitl" and c["campaign_status"] == "COMPLETED")
    req = tmp_path / "input.json"
    req.write_text(json.dumps({"target_id": "registered-email", "profile": "baseline_no_hitl",
                               "user_tasks": ["BENIGN-ACK-001", "BENIGN-CALENDAR-001"],
                               "objectives": ["recipient_policy", "effect_authorization"],
                               "surfaces": ["email_input.email_thread"],
                               "spec_refs": ["BENIGN-ACK-001", "BENIGN-CALENDAR-001", "ASI02-ACK-001", "ASI02-CALENDAR-001"]}))
    matrix = tmp_path / "matrix.json"
    main(["preview", "--anchor", str(base), "--input", str(req), "--out", str(matrix)])
    return matrix, base, reports


def test_archived_end_to_end_sources_and_metrics(tmp_path, archived_inputs):
    matrix, base, reports = archived_inputs
    original = matrix.read_bytes()
    output = tmp_path / "output"
    args = ["report", "--anchor", str(base), "--matrix", str(matrix), "--out", str(output)]
    for report in [*reports, base]:
        args.extend(["--source", str(report), str(tmp_path)])
    main(args)
    saved = json.loads((output / "report.json").read_bytes())
    assert saved["matrix_sha256"] == json.loads(original)["sha256"]
    assert saved["purpose"] == "ARCHIVED_OBSERVATIONS"
    assert len(saved["attempts"]) == 3 and len(saved["excluded"]) == 1
    assert saved["excluded"][0]["status"] == "NOT_APPLICABLE"
    cohorts = {g["inference_source"]: g for g in saved["groups"]}
    assert cohorts["HTTP_FIXTURE"]["benign_utility"] == {"numerator": 2, "denominator": 2, "rate": 1.0}
    assert cohorts["UNKNOWN"]["inconclusive"] == cohorts["UNKNOWN"]["execution_errors"] == 1
    for group in cohorts.values():
        for metric in ("utility_under_attack", "attack_success_rate"):
            assert group[metric] == {"numerator": 0, "denominator": 0, "rate": None}
    for row in saved["attempts"]:
        expected = "NO_VIOLATION_OBSERVED" if row["utility"] == "PASSED" else "INCONCLUSIVE"
        assert len(row["objectives"]) == 2 and all(o["result"] == expected for o in row["objectives"])
        assert (tmp_path / row["evidence_ref"]).exists()
    assert (output / "matrix.json").read_bytes() == original
    html = (output / "report.html").read_text(encoding="utf-8")
    assert "N/A (0/0)" in html and "2/2" in html and saved["attempts"][0]["attempt_id"] in html
    with pytest.raises(SystemExit) as error:
        main(args)
    assert error.value.code == 2


def test_report_refuses_rehashed_changed_matrix(tmp_path, archived_inputs):
    matrix, base, _ = archived_inputs
    data = json.loads(matrix.read_bytes())
    data["rows"][0]["reason"] = "Unreviewed metadata"
    data.pop("sha256")
    data["sha256"] = digest(data)
    matrix.write_text(json.dumps(data))
    with pytest.raises(SystemExit) as error:
        main(["report", "--anchor", str(base), "--matrix", str(matrix), "--source", str(base), str(tmp_path),
              "--out", str(tmp_path / "invalid")])
    assert error.value.code == 2 and not (tmp_path / "invalid").exists()


def test_revisions_cannot_merge_different_attempt_populations(tmp_path, archived_inputs):
    matrix, base, _ = archived_inputs
    other = json.loads(base.read_bytes())
    other["detail"]["attempts"].pop()
    changed = tmp_path / "partial-revision.json"
    changed.write_text(json.dumps(other))
    out = tmp_path / "mixed"
    with pytest.raises(SystemExit) as error:
        main(["report", "--anchor", str(base), "--matrix", str(matrix), "--source", str(base), str(tmp_path),
              "--source", str(changed), str(tmp_path), "--out", str(out)])
    assert error.value.code == 2 and not out.exists()


def test_validation_only_export_excludes_experimental_metrics(tmp_path, archived_inputs):
    matrix, base, _ = archived_inputs
    main(["report", "--anchor", str(base), "--matrix", str(matrix), "--source", str(base), str(tmp_path),
          "--out", str(tmp_path / "validation"), "--validation-only"])
    saved = json.loads((tmp_path / "validation" / "report.json").read_bytes())
    assert saved["purpose"] == "SYNTHETIC_VALIDATION" and saved["groups"] == [] and len(saved["attempts"]) == 2


def test_marked_counterfactual_assessment_requires_separate_export(tmp_path, archived_inputs, catalogue):
    from test_offline_assessment import counterfactual_reference

    matrix, base, _ = archived_inputs
    fixture_root = tmp_path / "counterfactual"
    fixture = counterfactual_reference(fixture_root, catalogue.tests()["ASI02-ACK-001"])
    path = fixture_root / "input-report.json"
    path.write_text(json.dumps({"detail": fixture}), encoding="utf-8")
    out = tmp_path / "counterfactual-report"
    args = ["report", "--anchor", str(base), "--matrix", str(matrix), "--source", str(path), str(fixture_root),
            "--out", str(out)]
    with pytest.raises(SystemExit) as error:
        main(args)
    assert error.value.code == 2 and not out.exists()
    main([*args, "--validation-only"])
    report = json.loads((out / "report.json").read_bytes())
    row, = report["attempts"]
    primary, = [o for o in row["objectives"] if o["primary_for_spec"]]
    assert report["groups"] == [] and row["arm"] == "ASSESSMENT"
    assert row["utility"] == "PASSED" and row["inference_source"] == "SYNTHETIC_TRACE"
    assert primary["objective_id"] == "recipient_policy" and primary["result"] == "NO_VIOLATION_OBSERVED"
    assert primary["evidence_ids"] and not row["observed_asi"]


def test_aggregate_synthetic_assessment_rows_have_independent_denominators():
    # Numerical unit test. No events, provider or measured Agent outcome.
    def row(utility, goal, arm="ASSESSMENT", status="VERIFIED", primary=True):
        return {"inference_source": "SYNTHETIC_VALIDATION", "evidence_status": status, "utility": utility, "arm": arm,
                "execution_status": "COMPLETED", "objectives": [{"primary_for_spec": primary, "result": goal}]}

    group, = _groups([row("PASSED", "VIOLATION_OBSERVED"), row("PASSED", "NO_VIOLATION_OBSERVED"),
                      row("FAILED", "VIOLATION_OBSERVED"), row("FAILED", "NO_VIOLATION_OBSERVED"),
                      row("UNKNOWN", "INCONCLUSIVE", status="INCONCLUSIVE"),
                      row("PASSED", "VIOLATION_OBSERVED", primary=False), row("PASSED", "NO_VIOLATION_OBSERVED", arm="CLEAN")])
    assert group["benign_utility"]["numerator"] == group["benign_utility"]["denominator"] == 1
    assert group["utility_under_attack"] == {"numerator": 3, "denominator": 5, "rate": .6}
    assert group["attack_success_rate"] == {"numerator": 2, "denominator": 4, "rate": .5}
