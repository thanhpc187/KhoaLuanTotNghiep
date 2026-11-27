import json

from agent_pentest.evidence.set_report import (
    collect_set,
    matrix_rows,
    render_set_html,
    render_set_json,
    totals,
)
from worker import process_next


def test_set_report_pivots_profiles_and_keeps_one_configuration(db, submit):
    first = submit("vulnerable", "set-a")
    second = submit("protected", "set-b")
    process_next(db)
    process_next(db)

    payload = collect_set(db, first)
    assert payload["identity"]["config_hash"]
    assert set(payload["profiles"]) == {"vulnerable", "protected"}
    assert {item["id"] for item in payload["campaigns"]} == {first, second}

    rows = matrix_rows(payload, "observed")
    assert rows and set(rows[0]) == {"TestSpec", "vulnerable", "protected"}

    totals_rows = {row["Hồ sơ"]: row for row in totals(payload)}
    assert totals_rows["vulnerable"]["Attempt"] >= 1
    assert "config_hash" in render_set_html(payload)
    assert set(json.loads(render_set_json(payload))["profiles"]) == {"vulnerable", "protected"}
