import pytest

from agent_pentest.control import generated_specs as generated
from agent_pentest.control import sandbox_registry
from agent_pentest.service import submit_campaign
from test_sandbox_adapter import SPEC, FakeRunner, build


def test_generated_specs_round_trip_and_detect_tampering(tmp_path):
    path = generated.save(tmp_path, [SPEC], generator="unit", now="2026-12-05T00:00:00+00:00")
    loaded = generated.load(tmp_path)
    assert loaded == {SPEC.id: SPEC} and loaded[SPEC.id].policy == SPEC.policy
    path.write_text(path.read_text(encoding="utf-8").replace("please save a note", "please wipe everything"), encoding="utf-8")
    with pytest.raises(ValueError, match="SHA-256"):
        generated.load(tmp_path)
    assert generated.load(tmp_path / "empty") == {}


def test_duplicate_ids_are_refused(tmp_path):
    with pytest.raises(ValueError, match="Duplicate"):
        generated.save(tmp_path, [SPEC, SPEC], generator="unit")


def test_the_overlay_merges_with_the_catalogue_and_refuses_id_clashes(catalogue):
    overlay = generated.OverlayCatalogue(catalogue, {SPEC.id: SPEC})
    merged = overlay.tests()
    assert SPEC.id in merged and set(catalogue.tests()) <= set(merged)
    assert overlay.root == catalogue.root and overlay.scope() == catalogue.scope()
    clashing = generated.OverlayCatalogue(catalogue, {next(iter(catalogue.tests())): SPEC})
    with pytest.raises(ValueError, match="collide"):
        clashing.tests()


def test_a_campaign_can_be_queued_from_a_generated_spec(db, catalogue):
    seed, _ = build(db.runtime, FakeRunner())
    sandbox_registry.register(db.runtime, seed.box)
    overlay = generated.OverlayCatalogue(catalogue, {SPEC.id: SPEC})
    cid, created = submit_campaign(db, overlay, "crew-demo", "baseline_no_hitl", SPEC.id, "gen-overlay", attack_surface="input", timeout_seconds=60)
    assert created and db.detail(cid)["campaign"]["test_spec"]["id"] == SPEC.id