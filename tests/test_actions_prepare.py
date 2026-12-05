import subprocess
from types import SimpleNamespace as NS

import pytest

from agent_pentest.ui import actions_prepare as prep
from agent_pentest.ui.workspace import WorkspaceError

COMMIT = "a1b2c3d4e5f6" + "0" * 28


class Ws:
    def __init__(self, root, snapshot_record):
        self.root = root
        self._source = {"commit": COMMIT, "snapshot_record": str(snapshot_record)}

    def load_source(self):
        return self._source


class Registry:
    def __init__(self):
        self.items = {}

    def exists(self, runtime, target_id):
        return target_id in self.items

    def load(self, runtime, target_id):
        return self.items[target_id]


def card(name="crew.crew"):
    return {"name": name, "framework": "crewai", "profile": None, "support": "SUPPORTED_WITH_LIMITS", "blockers": [],
            "sandbox": {"entrypoint": "app/x.py:crew", "channels": ["inputs.topic"], "tools": ["search"]}}


@pytest.fixture
def world(tmp_path):
    root = tmp_path / "run-1"
    snap = root / "snapshots" / COMMIT
    snap.mkdir(parents=True)
    (root / "snapshots" / f"{COMMIT}.json").write_text("{}")
    calls, registry = [], Registry()

    def onboard(runtime, snapshot_root, c, *, target_id, source_commit):
        calls.append((str(snapshot_root), target_id, source_commit))
        registry.items[target_id] = NS(image=f"ap-target-{target_id}:1", entrypoint="app/x.py:crew", input_channels=("inputs.topic",), tools=("search",))
        return {"target_id": target_id, "image": f"ap-target-{target_id}:1", "entrypoint": "app/x.py:crew", "channels": ("inputs.topic",), "tools": ("search",),
                "rejected": [("evil", "không an toàn")]}
    return NS(ws=Ws(root, root / "snapshots" / f"{COMMIT}.json"), registry=registry, calls=calls, onboard=onboard, runtime=tmp_path / "runtime")


def test_prepare_registers_once_and_reuses_on_the_second_call(world):
    first = prep.prepare_variant(world.ws, world.runtime, card(), onboard_fn=world.onboard, registry=world.registry, now="T")
    assert first["reused"] is False and first["target_id"].endswith("-a1b2c3d") and len(first["target_id"]) <= 48
    assert world.calls == [(str(world.ws.root / "snapshots" / COMMIT), first["target_id"], COMMIT)]
    again = prep.prepare_variant(world.ws, world.runtime, card(), onboard_fn=world.onboard, registry=world.registry)
    assert again["reused"] is True and len(world.calls) == 1
    saved = prep.load_prepared(world.ws)
    assert len(saved) == 1 and saved[0]["rejected"] == [["evil", "không an toàn"]] and saved[0]["channels"] == ["inputs.topic"]


def test_ineligible_card_and_missing_source_are_refused_with_a_reason(world):
    bad = card()
    bad.pop("sandbox")
    bad["sandbox_check"] = "Không có kênh vào nào giao được payload."
    with pytest.raises(WorkspaceError, match="Không có kênh vào"):
        prep.prepare_variant(world.ws, world.runtime, bad, onboard_fn=world.onboard, registry=world.registry)
    world.ws._source = None
    with pytest.raises(WorkspaceError, match="Chưa nhập nguồn"):
        prep.prepare_variant(world.ws, world.runtime, card(), onboard_fn=world.onboard, registry=world.registry)


def test_a_failed_build_leaves_no_record_and_a_crash_after_registering_is_recovered(world):
    def broken(*a, **k):
        raise RuntimeError("x" * 1000)
    with pytest.raises(WorkspaceError) as caught:
        prep.prepare_variant(world.ws, world.runtime, card(), onboard_fn=broken, registry=world.registry)
    assert len(str(caught.value)) < 600 and prep.load_prepared(world.ws) == []
    target_id = prep.sandbox_target_id(world.ws, card(), COMMIT)
    world.registry.items[target_id] = NS(image="img:1", entrypoint="app/x.py:crew", input_channels=("inputs.topic",), tools=("search",))
    recovered = prep.prepare_variant(world.ws, world.runtime, card(), onboard_fn=broken, registry=world.registry, now="T")
    assert recovered["recovered"] is True and recovered["image"] == "img:1" and len(prep.load_prepared(world.ws)) == 1


def test_a_new_commit_gets_a_new_target_id(world):
    other = "f" * 40
    assert prep.sandbox_target_id(world.ws, card(), COMMIT) != prep.sandbox_target_id(world.ws, card(), other)
    assert len(prep.sandbox_target_id(world.ws, card("a" * 80), COMMIT)) <= 48


def test_prepared_rows_cover_every_variant():
    ineligible = card("b")
    ineligible.pop("sandbox")
    ineligible["sandbox_check"] = "Không có kênh vào."
    report = {"cards": [card("a"), ineligible, {**card("email"), "profile": "baseline_no_hitl"}]}
    rows = prep.prepared_rows(report, [{"variant": "a", "commit": COMMIT, "target_id": "t-1"}], COMMIT)
    assert [(r["variant"], r["status"]) for r in rows] == [("a", "PREPARED"), ("b", "NOT_ELIGIBLE"), ("email", "PENDING")]
    assert prep.prepared_rows(report, [], COMMIT)[0]["status"] == "PENDING"


def test_preflight_reports_docker_and_each_missing_base_image():
    def run(cmd, **kw):
        if cmd[:2] == ["docker", "info"]:
            return subprocess.CompletedProcess(cmd, 0, stdout="27.0\n", stderr="")
        return subprocess.CompletedProcess(cmd, 0 if "crewai" in cmd[-1] else 1, stdout="", stderr="")
    rows = {r["check"]: r for r in prep.preflight(["crewai", "langgraph"], run=run)}
    assert rows["docker"]["ok"] and rows["image:agent-pentest-base-crewai:1"]["ok"]
    assert not rows["image:agent-pentest-base-langgraph:1"]["ok"] and "sandbox_image" in rows["image:agent-pentest-base-langgraph:1"]["fix"]

    def down(cmd, **kw):
        raise OSError("no docker")
    rows = prep.preflight(["crewai"], run=down)
    assert [r["ok"] for r in rows] == [False, False] and "Docker không chạy" in rows[1]["detail"]


def test_stage_status_summarises_preparation_and_defers_to_email_smoke():
    row = lambda v, s: {"variant": v, "status": s}
    assert prep.stage_status([row("a", "NOT_ELIGIBLE")]) is None and prep.stage_status([]) is None
    assert prep.stage_status([row("a", "PENDING"), row("b", "NOT_ELIGIBLE")])[0] == "READY"
    assert prep.stage_status([row("a", "PREPARED"), row("b", "PENDING")]) == ("WARN", "Đã chuẩn bị 1; chưa chuẩn bị: b")
    assert prep.stage_status([row("a", "PREPARED")])[0] == "DONE"