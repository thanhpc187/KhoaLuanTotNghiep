from agent_pentest.control import reasons
from agent_pentest.ui import actions_prepare as prep


REQUIRED = {"ENTRY_NOT_FOUND", "ENTRY_UNSUPPORTED_FORM", "ENTRY_NEEDS_ARGS", "DEP_MISSING", "IMPORT_ERROR",
            "ENTRY_INVALID", "AGENT_BUILD_ERROR", "RUN_ERROR", "BOOT_ERROR", "UNKNOWN_ERROR", "TIMEOUT", "OOM",
            "NO_RESULT", "WIRE_BROKEN", "PAYLOAD_NOT_DELIVERED"}


def test_registry_has_required_codes_with_text_and_action():
    assert REQUIRED <= set(reasons.REASONS)
    for code, item in reasons.REASONS.items():
        assert item["text"] and item["action"] and "{" not in item["action"]
        assert reasons.reason(code)["code"] == code


def test_failure_text_uses_the_single_registry():
    assert prep.failure_text({"code": "DEP_MISSING", "missing_module": "PIL"}) == reasons.text("DEP_MISSING", module="PIL")
    assert prep.failure_text({"code": "NOPE"}) == reasons.text("UNKNOWN_ERROR")
    assert not hasattr(prep, "FAILURE_TEXT")
