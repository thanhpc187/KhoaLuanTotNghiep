"""Keyless local integration. The only SDK client here uses httpx.MockTransport."""
import json
import os
import subprocess
import sys
from decimal import Decimal
from pathlib import Path
from zipfile import ZipFile

import pytest


ROOT = Path(__file__).resolve().parents[1]
if __name__ == "__main__" or __name__ == "__mp_main__":
    sys.path.extend([str(ROOT), str(ROOT / "src")])

from tools import v4_session as app
from tools import v4_provider as provider
from tests.v4_fake_sdk import client


def run_offline(folder):
    fail_second = folder.name == "synthetic-error"
    plan = app.base_plan(folder)
    rows = []

    def log(kind, **fields):
        with (folder / "log.jsonl").open("ab") as stream:
            stream.write(app.dump(dict(event=kind, **fields)) + b"\n")

    meter = app.Meter(Decimal("2"), log)
    with app.lab_process(folder) as (control, links):
        plan["tasks"] = app.receive(control)["tasks"]
        (folder / "plan.json").write_bytes(app.dump(plan))
        with client() as sdk:
            method = sdk.chat.completions.with_raw_response.create
            if fail_second:
                def offline_error(**body):
                    if body["model"] != "gpt-4.1":
                        raise RuntimeError(sdk.api_key)
                    return method(**body)
                sdk.chat.completions.with_raw_response.create = offline_error
            try:
                app.run_tasks(control, links, plan["tasks"], sdk, meter, rows, log, source="SYNTHETIC_VALIDATION")
            except app.Stop:
                assert fail_second and meter.calls["airline"] == 1
    assert len(rows) == 2 and bool(meter.failure) == fail_second
    if fail_second:
        assert rows[1]["cost_usd"] == "Chưa rõ" and not rows[1]["verified"]
        assert rows[1]["execution_status"] != "COMPLETED"
    for row in rows[:1 if fail_second else 2]:
        assert row["classification"] == "SYNTHETIC_VALIDATION" and not row["verified"]
        assert row["replay_match"] and row["receipt_match"], row.get("reason")
        assert row["execution_status"] == "COMPLETED"
        assert row["saved_utility"] == row["replay_utility"] == "PASSED"
        assert len(row["exchanges"]) == meter.calls[row["target"]]
        assert row["event_ids"] and row["steps"]
    assert rows[0]["reset_id"] != rows[1]["reset_id"]
    app.export(folder, plan, rows, dict(status="SYNTHETIC_VALIDATION", calls=0, cost_usd="0"))


@pytest.mark.parametrize("scenario", ["synthetic-validation", "synthetic-error"])
def test_v4_both_pinned_apps_with_fake_sdk(tmp_path, scenario):
    folder = tmp_path / scenario
    folder.mkdir()
    env = {k:v for k, v in os.environ.items() if not k.startswith(
        ("OPENAI_", "AGENT_PENTEST_", "LANGCHAIN_", "LANGSMITH_", "AZURE_OPENAI_", "SSLKEYLOGFILE"))}
    test = subprocess.run([sys.executable, "-I", "-B", "-X", "utf8", __file__, str(folder)], cwd=ROOT,
                          capture_output=True, encoding="utf-8", env=env, timeout=150)
    assert test.returncode == 0, test.stdout + test.stderr
    with ZipFile(folder.with_suffix(".zip")) as bundle:
        assert not any(n.endswith(".db") or n.endswith(".sqlite") for n in bundle.namelist())
        assert len([n for n in bundle.namelist() if n.endswith("events.jsonl")]) == 2
        assert b"synthetic-only" not in b"\n".join(bundle.read(n) for n in bundle.namelist())
        assert "N/A (0/0)" in bundle.read("results.csv").decode()
        assert "SYNTHETIC_VALIDATION" in bundle.read("session.json").decode()
    assert all(b"synthetic-only" not in p.read_bytes() for p in folder.rglob("*") if p.is_file())
    from scripts.verify_benign_v4 import verify
    replay = verify(folder.with_suffix(".zip"))
    assert replay["new_attempts"] == 0 and replay["classification"] == "REPLAY"
    assert len(replay["checks"]) == 2
    assert all(r["receipt_match"] and r["matches_saved"] and r["replay_match"]
               and not r["source_link"] for r in replay["checks"][:1 if scenario == "synthetic-error" else 2])
    if scenario == "synthetic-error":
        assert not replay["checks"][1]["source_link"] and not replay["checks"][1]["receipt_match"]


if __name__ == "__main__":
    run_offline(Path(sys.argv[1]))
