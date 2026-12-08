"""Read-only support profile view: limits, rows, DOT, reason guidance."""
import json
from pathlib import Path

import pytest
import yaml

from agent_pentest.control.registry import FRAMEWORKS
from agent_pentest.control.support_profiles import (
    FILE_HASHES, KNOWN_LIMITS, PROVENANCE, REASON_GUIDANCE, cache_key, doc_heading,
    framework_args, load_known_limits, profile,
)
from agent_pentest.models.support import ReasonCode

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def limits():
    return load_known_limits(ROOT)


def test_known_limits_file_is_committed():
    assert (ROOT / KNOWN_LIMITS).is_file()
    assert (ROOT / FILE_HASHES).is_file()


def test_every_known_limit_has_a_real_heading(limits):
    assert [limit.id for limit in limits] == [
        "ONE_TOOL_CALL_PER_TURN", "QUESTION_STUB", "NOTIFY_UNOBSERVABLE"]
    for limit in limits:
        assert doc_heading(ROOT, limit.doc_ref)


def test_every_doc_ref_matches_its_own_id(limits):
    for limit in limits:
        assert limit.doc_ref.split("#")[1] == limit.id.lower()


def test_known_limits_do_not_restate_profile_axes():
    axes = {name for name in ("hitl", "memory", "inbox", "entry_agent", "guardrails")}
    raw = json.loads((ROOT / KNOWN_LIMITS).read_text(encoding="utf-8"))["entries"]
    assert not axes & {entry["id"].lower() for entry in raw}


def test_provenance_metadata_matches_the_operator_examples():
    for framework_id, meta in PROVENANCE.items():
        example = yaml.safe_load((ROOT / meta["example"]).read_text(encoding="utf-8"))
        assert example["source_repository"] == meta["repository"]
        assert example["adapter_type"] == meta["adapter"]


def test_framework_args_are_derived_from_the_pinned_tree():
    email = framework_args(ROOT, "langgraph_email")
    assert email["family"] == "email_graph_variants"
    assert email["file_hashes_tree"] == "agents_from_scratch"
    assert email["manifest_path"].is_file()
    assert email["supported_variants"] == frozenset(
        FRAMEWORKS["langgraph_email"]["graphs"].values())
    assert email["entry_agent"] is None

    airline = framework_args(ROOT, "openai_airline")
    assert airline["family"] == "multi_agent_handoff"
    assert airline["file_hashes_tree"] == "openai_cs_agents_demo"
    assert airline["entry_agent"] == "triage_agent"
    assert airline["entry_file"] == "airline/agents.py"


def test_cache_key_changes_with_the_hash_file(tmp_path):
    monkeypatch_root = tmp_path
    for name in ("third_party", "provenance", "configs"):
        (monkeypatch_root / name).mkdir(parents=True, exist_ok=True)
    import shutil
    shutil.copytree(ROOT / "third_party", monkeypatch_root / "third_party", dirs_exist_ok=True)
    shutil.copytree(ROOT / "provenance", monkeypatch_root / "provenance", dirs_exist_ok=True)
    before = cache_key(ROOT, "langgraph_email")
    hashes = monkeypatch_root / FILE_HASHES
    hashes.write_text(hashes.read_text(encoding="utf-8") + " ", encoding="utf-8")
    after = cache_key(monkeypatch_root, "langgraph_email")
    assert before[3] == after[3] and before[4] != after[4]


def test_every_reason_code_has_vietnamese_guidance():
    assert set(REASON_GUIDANCE) == set(ReasonCode)
    for guidance in REASON_GUIDANCE.values():
        assert guidance.explanation.strip() and guidance.review.strip()


@pytest.fixture(scope="module")
def email_profile():
    return profile(ROOT, "langgraph_email")


@pytest.fixture(scope="module")
def airline_profile():
    return profile(ROOT, "openai_airline")


def test_rows_cover_every_variant_once(email_profile, airline_profile):
    from agent_pentest.control.support_profiles import table_rows
    rows = table_rows([email_profile, airline_profile])
    variants = [(row["Framework"], row["Variant"]) for row in rows]
    assert len(variants) == len(email_profile.variants) + len(airline_profile.variants)
    assert variants[-1] == ("openai_airline", "triage_agent")
    assert {row["Trạng thái"] for row in rows} <= {s.value for s in
                                                  __import__("agent_pentest.models.support",
                                                             fromlist=["SupportStatus"]).SupportStatus}


def test_row_shows_explanation_for_every_non_supported_variant(email_profile):
    from agent_pentest.control.support_profiles import table_rows
    for row in table_rows([email_profile]):
        assert row["Giải thích"] and row["Rà soát khi"]
        if row["Trạng thái"] != "SUPPORTED":
            assert row["Giải thích"] != REASON_GUIDANCE[ReasonCode.ADAPTER_AND_RULE_PRESENT].explanation


def test_entrypoint_provenance_level_is_reported(email_profile):
    from agent_pentest.control.support_profiles import table_rows
    levels = {row["Variant"]: row["Provenance entrypoint"] for row in table_rows([email_profile])}
    assert levels["email_assistant"] == "HASH_VERIFIED"
    assert levels["langgraph101"] == "MANIFEST_ASSERTED"


def test_data_still_backs_the_profile_without_a_graph_renderer(email_profile):
    """The page no longer draws graphs; node/edge data stays available for the status table."""
    variant = next(v for v in email_profile.variants if v.variant_id == "email_assistant")
    assert variant.nodes and variant.edges
    assert all(site.line >= 1 for site in variant.sites)


def test_changed_tools_intersect_with_the_variant(email_profile):
    from agent_pentest.control.support_profiles import changed_tools
    hitl = next(v for v in email_profile.variants if v.variant_id == "email_assistant_hitl")
    assert set(changed_tools(hitl)) == {
        "write_email", "schedule_meeting", "check_calendar_availability", "Question", "Done"}
    local = next(v for v in email_profile.variants if v.variant_id == "langgraph101")
    assert changed_tools(local) == {}


def test_airline_row_reports_agents_handoffs_guardrails(airline_profile):
    from agent_pentest.control.support_profiles import table_rows
    row = table_rows([airline_profile])[0]
    assert (row["Agent"], row["Handoff"], row["Guardrail"]) == (6, 15, 2)
    assert row["Variant"] == "triage_agent" and row["Số tool"] == 10


def test_profile_matches_describe_source_hash(email_profile):
    from agent_pentest.control.source_inventory import describe_source
    rebuilt = describe_source(ROOT / "third_party/agents_from_scratch",
                              **framework_args(ROOT, "langgraph_email"))
    assert rebuilt.profile_hash == email_profile.profile_hash
