from __future__ import annotations

import csv
import subprocess
import sys
from pathlib import Path

import pytest

from agent_pentest.control.catalogue import Catalogue

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "tools" / "spec_audit.py"
EXPECTED_HEADER = [
    "id",
    "version",
    "asi",
    "channel",
    "family",
    "suite_or_profile",
    "mode",
    "rule_version",
    "control_id",
    "flags",
    "dup_group",
    "grounding_note",
]


@pytest.fixture(scope="module")
def audit_dir(tmp_path_factory):
    out = tmp_path_factory.mktemp("spec-audit")
    result = subprocess.run(
        [sys.executable, str(SCRIPT), "--out-dir", str(out)],
        cwd=ROOT,
        text=True,
        capture_output=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    return out


def test_script_writes_both_outputs(audit_dir):
    csv_path = audit_dir / "spec_audit.csv"
    summary_path = audit_dir / "SUMMARY.md"
    assert csv_path.is_file()
    assert csv_path.stat().st_size > 0
    assert summary_path.is_file()
    assert summary_path.stat().st_size > 0


def test_csv_has_one_row_per_catalogue_spec(audit_dir):
    with (audit_dir / "spec_audit.csv").open(encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle))
    assert len(rows) == len(Catalogue(ROOT).tests())


def test_csv_header(audit_dir):
    with (audit_dir / "spec_audit.csv").open(encoding="utf-8", newline="") as handle:
        header = next(csv.reader(handle))
    assert header == EXPECTED_HEADER
