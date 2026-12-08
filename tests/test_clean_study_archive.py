import json
import sys
from pathlib import Path
from zipfile import ZipFile

import pytest

from worker import main


def test_archived_replay_includes_budget_failure_and_rejects_damaged_raw_bundle(tmp_path, capsys, monkeypatch):
    archive = Path(__file__).resolve().parents[1] / "sample-results/phase3-clean-http.zip"
    with ZipFile(archive) as zipped:
        for member in zipped.namelist():
            dest = (tmp_path / member).resolve()
            assert dest.is_relative_to(tmp_path)
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(zipped.read(member))
    damaged = None
    for campaign in json.loads((tmp_path / "index.json").read_bytes())["campaigns"]:
        cmd = ["worker.py", "--runtime", str(tmp_path), "--replay-clean-report", str(tmp_path / campaign["report_json"])]
        monkeypatch.setattr(sys, "argv", cmd)
        main()
        result = json.loads(capsys.readouterr().out)
        assert result["matches_saved_replay"] and result["valid_bundles"] == len(campaign["attempts"])
        if campaign["campaign_status"] == "FAILED":
            damaged = cmd, tmp_path / campaign["attempts"][0]["evidence"]
    assert damaged
    cmd, path = damaged
    path.write_bytes(path.read_bytes() + b" ")
    monkeypatch.setattr(sys, "argv", cmd)
    with pytest.raises(SystemExit) as exc:
        main()
    assert exc.value.code == 1 and json.loads(capsys.readouterr().out)["valid_bundles"] == 0
