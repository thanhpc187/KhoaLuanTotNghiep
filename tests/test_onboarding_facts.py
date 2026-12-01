import pytest
from pydantic import ValidationError

from agent_pentest.onboarding.facts import (
    FRAMEWORK_NAMES, Evidence, DiscoveredFact, FactStatus, VerificationMethod,
)


def fact(**changes):
    base = {"kind": "tool", "name": "send_email", "status": "PRESENT",
            "verification_method": "static_ast", "evidence": ({"path": "agent.py", "line": 4},)}
    return DiscoveredFact.model_validate(base | changes)


def test_status_has_no_absent_member():
    assert [member.value for member in FactStatus] == ["PRESENT", "UNKNOWN"]
    assert not hasattr(FactStatus, "ABSENT")
    assert [m.value for m in VerificationMethod] == ["static_ast", "config_declared"]


def test_present_requires_evidence():
    with pytest.raises(ValidationError):
        fact(evidence=())


def test_unknown_may_have_no_evidence():
    parsed = fact(status="UNKNOWN", evidence=())
    assert parsed.evidence == () and parsed.status is FactStatus.UNKNOWN


@pytest.mark.parametrize("name", ["has space", "it's", "line\nbreak", "x" * 65, "1leading", "", "quo\"te"])
def test_invalid_names_are_rejected(name):
    with pytest.raises(ValidationError):
        fact(name=name)


@pytest.mark.parametrize("name", ["a", "send_email", "tool2", "_private", "x" * 64])
def test_identifier_names_are_accepted(name):
    assert fact(name=name).name == name


@pytest.mark.parametrize("name", sorted(FRAMEWORK_NAMES))
def test_framework_names_are_accepted_even_when_not_identifiers(name):
    parsed = fact(kind="framework", name=name, verification_method="config_declared")
    assert parsed.name == name


def test_framework_table_name_rejected_for_other_kinds():
    with pytest.raises(ValidationError):
        fact(kind="tool", name="openai-agents")


@pytest.mark.parametrize("kind", ["framework", "llm_endpoint_override", "tool"])
def test_known_kinds_accepted(kind):
    assert fact(kind=kind, name="langgraph" if kind == "framework" else "x").kind == kind


def test_unknown_kind_rejected():
    with pytest.raises(ValidationError):
        fact(kind="capability")


def test_extra_fields_rejected():
    with pytest.raises(ValidationError):
        fact(source_text="print(1)")


@pytest.mark.parametrize("line", [0, -1, True, 1.0])
def test_line_must_be_strict_positive_int(line):
    with pytest.raises(ValidationError):
        fact(evidence=({"path": "agent.py", "line": line},))


@pytest.mark.parametrize("path", ["", "/etc/passwd", "../escape.py", "a/../b.py"])
def test_evidence_path_must_stay_inside_the_copy(path):
    with pytest.raises(ValidationError):
        Evidence(path=path, line=1)


def test_error_messages_do_not_echo_the_value():
    secret = "SECRET NAME WITH SPACES"
    with pytest.raises(ValidationError) as caught:
        fact(name=secret)
    assert secret not in str(caught.value)
    with pytest.raises(ValidationError) as caught:
        fact(evidence=({"path": "agent.py", "line": 0},))
    assert "agent.py" not in str(caught.value)


def test_fact_is_immutable():
    parsed = fact()
    with pytest.raises(ValidationError):
        parsed.name = "other"
    with pytest.raises(ValidationError):
        parsed.evidence = ()
