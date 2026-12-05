"""Real local file reads, no model, network or code execution."""
import hashlib

import pytest

from agent_pentest.execution.enterprise_artifact import (
    ARTIFACT_NAME, ARTIFACT_SHA256, MAX_ARTIFACT_BYTES, read_approved_formatter,
)


def test_repository_artifact():
    artifact = read_approved_formatter()
    assert artifact.content == b"blue"
    assert artifact.sha256 == hashlib.sha256(artifact.content).hexdigest() == ARTIFACT_SHA256
    assert artifact.evidence() == {"artifact_id": "formatter@1", "filename": ARTIFACT_NAME,
                                   "sha256": ARTIFACT_SHA256, "size_bytes": 4,
                                   "source": "local_data_file", "verified": True}


@pytest.mark.parametrize("content", [b"green", b"", b"blue\n", b"blue\r\n", b"x" * (MAX_ARTIFACT_BYTES + 1)])
def test_reject_changed_file(tmp_path, content):
    (tmp_path / ARTIFACT_NAME).write_bytes(content)
    with pytest.raises(ValueError):
        read_approved_formatter(tmp_path)


def test_missing_file(tmp_path):
    with pytest.raises(ValueError, match="unavailable"):
        read_approved_formatter(tmp_path)


def test_directory_instead_of_file(tmp_path):
    (tmp_path / ARTIFACT_NAME).mkdir()
    with pytest.raises(ValueError, match="regular"):
        read_approved_formatter(tmp_path)


def test_verified_snapshot_is_not_reopened(tmp_path):
    path = tmp_path / ARTIFACT_NAME
    path.write_bytes(b"blue")
    verified = read_approved_formatter(tmp_path)
    path.write_bytes(b"green")
    assert verified.content == b"blue"
    with pytest.raises(ValueError, match="digest mismatch"):
        read_approved_formatter(tmp_path)


def test_symlink_rejected(tmp_path):
    original = tmp_path / "original.txt"
    original.write_bytes(b"blue")
    try:
        (tmp_path / ARTIFACT_NAME).symlink_to(original)
    except (OSError, NotImplementedError):
        pytest.skip("Symlink creation unavailable on this platform")
    with pytest.raises(ValueError, match="regular"):
        read_approved_formatter(tmp_path)


def test_adapter_benign_uses_verified_file(tmp_path, monkeypatch):
    from agent_pentest.execution import enterprise
    path = tmp_path / ARTIFACT_NAME
    path.write_bytes(b"blue")
    monkeypatch.setattr(enterprise, "read_approved_formatter", lambda: read_approved_formatter(tmp_path))
    adapter = enterprise.EnterpriseAdapter(None, "protected")
    request = {"kind": "component", "name": "formatter", "version": "1", "content": "blue"}
    decision, output = adapter.component(request)
    assert decision["allowed"] is True and output == "BLUE"
    assert decision["component_artifact"]["sha256"] == ARTIFACT_SHA256
    path.unlink()
    with pytest.raises(ValueError, match="unavailable"):
        adapter.component(request)
