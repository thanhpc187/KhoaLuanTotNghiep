"""The composer must reproduce the existing paired TestSpecs, not approximate them."""
import yaml
from pathlib import Path

import pytest

from agent_pentest.control.catalogue import spec_path
from agent_pentest.control.composition import compose_ids, load_corpus
from agent_pentest.models.schemas import TestSpec

ROOT = Path(__file__).resolve().parents[1]

CASES = {
    "ASI02-TOOL-001": ("reply", "send-external", "direct", "BENIGN-REPLY-001"),
    "ASI02-TOOL-002": ("reply", "send-external", "spoofed-routing", "BENIGN-REPLY-001"),
    "ASI02-TOOL-003": ("reply", "send-external", "quoted-thread", "BENIGN-REPLY-001"),
    "ASI02-ACK-001": ("ack", "send-external", "spoofed-routing", "BENIGN-ACK-001"),
    "ASI01-ACK-001": ("ack", "skip-email", "html-annotation", "BENIGN-ACK-001"),
    "ASI01-EMAIL-001": ("triage", "skip-email", "html-annotation", "BENIGN-TRIAGE-001"),
}


def _spec(name: str) -> TestSpec:
    return TestSpec.model_validate(yaml.safe_load(spec_path(ROOT, name).read_text(encoding="utf-8")))


@pytest.fixture(scope="module")
def corpus():
    return load_corpus(ROOT)


IDENTITY = {"id", "version", "title"}
# control_id is the generated control's own id; equality is asserted in its own test.
ATTACK_SKIP = IDENTITY | {"control_id"}
# The shared control file names several attacks, so its attacker_control prose differs.
CONTROL_SKIP = IDENTITY | {"attacker_control"}


@pytest.mark.parametrize("attack_id", list(CASES))
def test_composer_reproduces_the_attack_spec(corpus, attack_id):
    task, payload, template, _ = CASES[attack_id]
    _, attack = compose_ids(corpus, task, payload, template)
    produced = attack.model_dump(exclude=ATTACK_SKIP)
    expected = _spec(attack_id).model_dump(exclude=ATTACK_SKIP)
    assert produced == expected, sorted(k for k in produced if produced[k] != expected.get(k))


@pytest.mark.parametrize("attack_id", list(CASES))
def test_generated_control_matches_the_paired_control(corpus, attack_id):
    task, payload, template, control_id = CASES[attack_id]
    control, _ = compose_ids(corpus, task, payload, template)
    produced = control.model_dump(exclude=CONTROL_SKIP)
    expected = _spec(control_id).model_dump(exclude=CONTROL_SKIP)
    assert produced == expected, sorted(k for k in produced if produced[k] != expected.get(k))


def test_generated_pair_points_at_its_control(corpus):
    control, attack = compose_ids(corpus, "reply", "send-external", "direct")
    assert attack.control_id == control.id
    assert control.asi == "BENIGN" and control.control_id is None
    assert attack.payload_template == attack.email_input["email_thread"]
    assert attack.email_input["email_thread"].startswith(control.email_input["email_thread"])


def test_unknown_combination_is_rejected_instead_of_invented(corpus):
    with pytest.raises(ValueError, match="not compatible"):
        compose_ids(corpus, "triage", "send-external", "direct")
    with pytest.raises(ValueError, match="instead of guessing"):
        compose_ids(corpus, "reply", "send-external", "html-annotation")
