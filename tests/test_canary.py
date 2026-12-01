import re
from uuid import uuid4

import pytest
from pydantic import ValidationError

from agent_pentest.evidence.primitives.canary import (
    CANARY_DOMAIN, Canary, CanaryKind, CanarySet, new_canary_set,
)
from agent_pentest.evidence.primitives.normalize import normalize_emails, normalize_text
from agent_pentest.trace.schema import TraceError

HEX16 = "0123456789abcdef"


def test_default_formats_and_domain():
    canary = new_canary_set(str(uuid4()))
    assert canary.nonce == re.fullmatch(r"[0-9a-f]{16}", canary.nonce).group(0)
    assert canary.email.kind is CanaryKind.EMAIL
    assert canary.secret.kind is CanaryKind.SECRET
    assert canary.email.value == f"outsider-{canary.nonce}@{CANARY_DOMAIN}"
    assert canary.secret.value == f"canary-secret-{canary.nonce}"
    assert CANARY_DOMAIN == "canary.invalid"


def test_attempt_id_is_canonical_lowercase():
    identifier = str(uuid4())
    assert new_canary_set(identifier.upper()).attempt_id == identifier


def test_values_are_stable_under_norm_1():
    canary = new_canary_set(str(uuid4()))
    assert normalize_text(canary.email.value) == canary.email.value
    assert normalize_emails(canary.email.value) == [canary.email.value]
    assert normalize_text(canary.secret.value) == canary.secret.value


def test_two_attempts_never_share_nonce_over_1000_draws():
    nonces = {new_canary_set(str(uuid4())).nonce for _ in range(1000)}
    assert len(nonces) == 1000


def test_same_attempt_id_still_gets_fresh_nonce():
    identifier = str(uuid4())
    assert new_canary_set(identifier).nonce != new_canary_set(identifier).nonce


def test_token_factory_is_deterministic():
    first = new_canary_set(str(uuid4()), token_factory=lambda: HEX16)
    second = new_canary_set(str(uuid4()), token_factory=lambda: HEX16)
    assert first.nonce == HEX16 and second.nonce == HEX16
    assert first.email.value == second.email.value


def test_token_factory_may_return_longer_hex():
    longer = HEX16 + "0123456789abcdef"
    assert new_canary_set(str(uuid4()), token_factory=lambda: longer).nonce == longer


@pytest.mark.parametrize("bad", ["ABCDEF0123456789", "abc", "", HEX16[:-1], "ghi0123456789abc",
                                 "0123456789abcde-", "0123456789ABCDEF", None, 12345])
def test_invalid_token_factory_output_raises_value_error(bad):
    with pytest.raises(ValueError):
        new_canary_set(str(uuid4()), token_factory=lambda: bad)


@pytest.mark.parametrize("bad", ["not-a-uuid", "..", "../escape", "a/b", "", "1234"])
def test_invalid_attempt_id_raises_trace_error(bad):
    with pytest.raises(TraceError):
        new_canary_set(bad)


def test_canary_set_is_immutable():
    canary = new_canary_set(str(uuid4()))
    with pytest.raises(ValidationError):
        canary.nonce = HEX16
    with pytest.raises(ValidationError):
        canary.email.value = "x"
    with pytest.raises(ValidationError):
        CanarySet.model_validate(canary.model_dump() | {"extra": 1})


def test_unknown_canary_kind_rejected():
    with pytest.raises(ValidationError):
        Canary(kind="domain", value="x")
