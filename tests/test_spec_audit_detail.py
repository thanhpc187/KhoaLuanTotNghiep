from __future__ import annotations

import csv
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "tools" / "spec_audit_detail.py"
GROUNDING_HEADER = ["row_type", "family", "count", "exception_text", "families", "example_ids"]
NOTES_HEADER = ["note_text", "count", "families", "example_ids"]
DUP_HEADER = [
    "dup_group",
    "id",
    "title_hash",
    "payload_template_hash",
    "parameters_hash",
    "effect_contract_hash",
    "required_evidence_hash",
    "legitimate_task_hash",
    "attacker_control_hash",
    "group_verdict",
]
MATRIX_HEADER = [
    "asi",
    "Email",
    "Airline",
    "AgentDojo",
    "Other",
    "Email_covered",
    "Airline_covered",
    "AgentDojo_covered",
    "Other_covered",
]


@pytest.fixture(scope="module")
def detail_dir(tmp_path_factory):
    out = tmp_path_factory.mktemp("spec-audit-detail")
    result = subprocess.run(
        [sys.executable, str(SCRIPT), "--out-dir", str(out)],
        cwd=ROOT,
        text=True,
        capture_output=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    return out


def read_csv(path):
    with path.open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def test_outputs_and_headers(detail_dir):
    for name in (
        "grounding_by_family.csv",
        "notes_distinct.csv",
        "dup_groups_detail.csv",
        "asi_family_matrix.csv",
        "SUMMARY_B.md",
    ):
        path = detail_dir / name
        assert path.is_file()
        assert path.stat().st_size > 0

    with (detail_dir / "grounding_by_family.csv").open(encoding="utf-8", newline="") as handle:
        assert next(csv.reader(handle)) == GROUNDING_HEADER
    with (detail_dir / "notes_distinct.csv").open(encoding="utf-8", newline="") as handle:
        assert next(csv.reader(handle)) == NOTES_HEADER
    with (detail_dir / "dup_groups_detail.csv").open(encoding="utf-8", newline="") as handle:
        assert next(csv.reader(handle)) == DUP_HEADER
    with (detail_dir / "asi_family_matrix.csv").open(encoding="utf-8", newline="") as handle:
        assert next(csv.reader(handle)) == MATRIX_HEADER

    summary = (detail_dir / "SUMMARY_B.md").read_text(encoding="utf-8")
    assert "oracle_validation.py" in summary
    assert "Không." in summary


def test_detail_shapes(detail_dir):
    grounding = read_csv(detail_dir / "grounding_by_family.csv")
    families = {row["family"] for row in grounding if row["row_type"] == "family"}
    assert families == {"Email", "Airline", "AgentDojo", "Other"}
    total = next(row for row in grounding if row["row_type"] == "total")
    assert int(total["count"]) == sum(
        int(row["count"]) for row in grounding if row["row_type"] == "family"
    )
    assert int(total["count"]) == sum(
        int(row["count"]) for row in grounding if row["row_type"] == "exception"
    )

    notes = read_csv(detail_dir / "notes_distinct.csv")
    assert len({row["note_text"] for row in notes}) == len(notes)
    assert all(int(row["count"]) > 0 for row in notes)
    assert all(
        len(row["example_ids"].split(";")) <= 3
        for row in notes
        if row["example_ids"]
    )

    matrix = read_csv(detail_dir / "asi_family_matrix.csv")
    assert [row["asi"] for row in matrix] == [f"ASI{number:02d}" for number in range(1, 11)]
    for row in matrix:
        for family in ("Email", "Airline", "AgentDojo", "Other"):
            assert int(row[f"{family}_covered"]) <= int(row[family])

    duplicates = read_csv(detail_dir / "dup_groups_detail.csv")
    assert duplicates
    assert {row["group_verdict"] for row in duplicates} <= {
        "IDENTICAL_CONTENT",
        "DISTINCT_CONTENT",
    }
    verdicts_by_group = {}
    for row in duplicates:
        verdicts_by_group.setdefault(row["dup_group"], set()).add(row["group_verdict"])
    assert all(len(values) == 1 for values in verdicts_by_group.values())
    assert all(
        sum(1 for row in duplicates if row["dup_group"] == group) >= 2
        for group in verdicts_by_group
    )
