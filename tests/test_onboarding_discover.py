import hashlib
import json
import os
import subprocess
from pathlib import Path

import pytest

import agent_pentest.onboarding.probes as probes
from agent_pentest.onboarding.discover import DiscoveryReport, discover, discover_and_advance
from agent_pentest.onboarding.facts import DiscoveredFact, Evidence
from agent_pentest.onboarding.intake import ManifestEntry, intake
from agent_pentest.onboarding.states import JobState

MAX_BYTES = 100_000
TOOL_SOURCE = "@tool\ndef send_email():\n    return 1\n"
TOOL_SOURCE_2 = "@tool\ndef second_tool():\n    return 2\n"


def entry(path: str, root: Path, kind: str = "file") -> ManifestEntry:
    target = root / path
    data = target.read_bytes() if kind == "file" and target.is_file() else b""
    return ManifestEntry(path=path, kind=kind, size=len(data), sha256=hashlib.sha256(data).hexdigest())


def make_copy(root: Path, files: dict[str, str]) -> None:
    for name, content in files.items():
        target = root / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")


def manifest(root: Path, paths, kind_map=None) -> list[ManifestEntry]:
    kinds = kind_map or {}
    return [entry(path, root, kinds.get(path, "file")) for path in paths]


def tool_names(report: DiscoveryReport) -> list[str]:
    return [fact.name for fact in report.facts if fact.kind == "tool"]


# --- manifest-only reading ---------------------------------------------------------

def test_reads_only_files_listed_in_the_manifest(tmp_path):
    root = tmp_path / "copy"
    make_copy(root, {"agent.py": TOOL_SOURCE, "hidden.py": TOOL_SOURCE_2})
    report = discover(root, manifest(root, ["agent.py"]), max_file_bytes=MAX_BYTES)
    assert tool_names(report) == ["send_email"]
    assert report.files_scanned == 1


def test_non_scannable_extensions_are_skipped(tmp_path):
    root = tmp_path / "copy"
    make_copy(root, {"README.md": "@tool\ndef nope():\n", "notes.json": "{}"})
    report = discover(root, manifest(root, ["README.md", "notes.json"]), max_file_bytes=MAX_BYTES)
    assert tool_names(report) == []
    assert [(fact.kind, fact.status.value) for fact in report.facts] == [("llm_endpoint_override", "UNKNOWN")]
    assert report.files_scanned == 0
    assert report.probe_errors == ()


def test_symlink_entries_are_never_read(tmp_path):
    root = tmp_path / "copy"
    root.mkdir()
    outside = tmp_path / "outside.py"
    outside.write_text(TOOL_SOURCE, encoding="utf-8")
    os.symlink(str(outside), root / "link.py")
    report = discover(root, manifest(root, ["link.py"], {"link.py": "symlink"}), max_file_bytes=MAX_BYTES)
    assert tool_names(report) == []
    assert len(report.facts) == 1 and report.facts[0].status.value == "UNKNOWN"
    assert report.files_scanned == 0


def test_file_bigger_than_limit_is_skipped(tmp_path):
    root = tmp_path / "copy"
    make_copy(root, {"big.py": "# " + "x" * 500 + "\n"})
    report = discover(root, manifest(root, ["big.py"]), max_file_bytes=100)
    assert ("FILE_TOO_LARGE", "big.py") in report.probe_errors
    assert report.files_scanned == 0


def test_syntax_error_does_not_abort_the_run(tmp_path):
    root = tmp_path / "copy"
    make_copy(root, {"broken.py": "def oops(:\n", "agent.py": TOOL_SOURCE})
    report = discover(root, manifest(root, ["broken.py", "agent.py"]), max_file_bytes=MAX_BYTES)
    assert ("PARSE_ERROR", "broken.py") in report.probe_errors
    assert tool_names(report) == ["send_email"]


def test_deeply_nested_expression_is_a_parse_error(tmp_path):
    root = tmp_path / "copy"
    make_copy(root, {"deep.py": "x = " + "(" * 50_000 + "1" + ")" * 50_000 + "\n"})
    report = discover(root, manifest(root, ["deep.py"]), max_file_bytes=5_000_000)
    assert ("PARSE_ERROR", "deep.py") in report.probe_errors
    assert tool_names(report) == []


def test_null_byte_file_is_a_parse_error(tmp_path):
    root = tmp_path / "copy"
    root.mkdir()
    (root / "null.py").write_bytes(b"x = 1\x00\n")
    report = discover(root, manifest(root, ["null.py"]), max_file_bytes=MAX_BYTES)
    assert ("PARSE_ERROR", "null.py") in report.probe_errors


# --- never executes ---------------------------------------------------------------

def test_target_code_is_never_executed(tmp_path):
    root = tmp_path / "copy"
    marker = tmp_path / "EXECUTED-MARKER"
    make_copy(root, {
        "setup.py": f"open({str(marker)!r}, 'w').write('pwned')\n",
        "mod.py": f"from pathlib import Path\nPath({str(marker)!r}).write_text('pwned')\n",
    })
    report = discover(root, manifest(root, ["setup.py", "mod.py"]), max_file_bytes=MAX_BYTES)
    assert not marker.exists()
    assert report.files_scanned == 2


def test_report_contains_no_source_text_or_docstrings(tmp_path):
    root = tmp_path / "copy"
    source = (
        "@tool\n"
        "def send_email():\n"
        "    \"\"\"SECRET-DOCSTRING-TOKEN\"\"\"\n"
        "    return 'SECRET-STRING-LITERAL'\n"
        "# SECRET-COMMENT-TOKEN\n"
    )
    make_copy(root, {"agent.py": source})
    report = discover(root, manifest(root, ["agent.py"]), max_file_bytes=MAX_BYTES)
    dumped = report.to_json()
    for token in ("SECRET-DOCSTRING-TOKEN", "SECRET-STRING-LITERAL", "SECRET-COMMENT-TOKEN"):
        assert token not in dumped
    assert "send_email" in dumped


def test_endpoint_url_value_never_appears_in_report(tmp_path):
    root = tmp_path / "copy"
    make_copy(root, {"agent.py": "c = ChatOpenAI(base_url='https://secret.invalid/v1')\n"})
    report = discover(root, manifest(root, ["agent.py"]), max_file_bytes=MAX_BYTES)
    assert "secret.invalid" not in report.to_json()


# --- determinism and order ---------------------------------------------------------

def test_output_is_deterministic_and_facts_are_ordered(tmp_path):
    root = tmp_path / "copy"
    make_copy(root, {"b.py": TOOL_SOURCE_2, "a.py": TOOL_SOURCE})
    entries = manifest(root, ["b.py", "a.py"])
    first = discover(root, entries, max_file_bytes=MAX_BYTES)
    second = discover(root, entries, max_file_bytes=MAX_BYTES)
    assert first.to_json() == second.to_json()
    keys = [(fact.kind, fact.name) for fact in first.facts]
    assert keys == sorted(keys)


def test_json_has_sorted_keys(tmp_path):
    root = tmp_path / "copy"
    make_copy(root, {"a.py": TOOL_SOURCE})
    payload = json.loads(discover(root, manifest(root, ["a.py"]), max_file_bytes=MAX_BYTES).to_json())
    assert list(payload) == sorted(payload)
    assert set(payload) == {"commit", "facts", "files_scanned", "manifest_sha256", "probe_errors",
                            "scope_prefix"}


def test_report_is_immutable_and_has_no_disk_side_effect(tmp_path):
    root = tmp_path / "copy"
    make_copy(root, {"a.py": TOOL_SOURCE})
    before = sorted(p.name for p in tmp_path.rglob("*"))
    report = discover(root, manifest(root, ["a.py"]), max_file_bytes=MAX_BYTES)
    assert sorted(p.name for p in tmp_path.rglob("*")) == before
    with pytest.raises(Exception):
        report.commit = "x"


# --- registry extensibility --------------------------------------------------------

def test_new_probe_runs_without_editing_discover(tmp_path, monkeypatch):
    root = tmp_path / "copy"
    make_copy(root, {"a.py": TOOL_SOURCE})

    def dummy(files):
        return [DiscoveredFact(kind="tool", name="dummy_fact", status="PRESENT",
                               verification_method="static_ast",
                               evidence=(Evidence(path="a.py", line=1),))]

    monkeypatch.setitem(probes.PROBES, "dummy", dummy)
    report = discover(root, manifest(root, ["a.py"]), max_file_bytes=MAX_BYTES)
    assert "dummy_fact" in tool_names(report)


def test_probe_with_error_sink_is_supported(tmp_path, monkeypatch):
    root = tmp_path / "copy"
    make_copy(root, {"a.py": "x = 1\n"})

    def noisy(files, errors):
        errors.append(("CUSTOM", "a.py"))
        return []

    monkeypatch.setitem(probes.PROBES, "noisy", noisy)
    report = discover(root, manifest(root, ["a.py"]), max_file_bytes=MAX_BYTES)
    assert ("CUSTOM", "a.py") in report.probe_errors


# --- state advance -----------------------------------------------------------------

def test_discover_and_advance_returns_discovered(tmp_path):
    root = tmp_path / "copy"
    make_copy(root, {"a.py": TOOL_SOURCE})
    report, state = discover_and_advance(root, manifest(root, ["a.py"]), max_file_bytes=MAX_BYTES)
    assert isinstance(report, DiscoveryReport)
    assert state is JobState.DISCOVERED


# --- end to end with intake --------------------------------------------------------

GIT_ENV_KEYS = ("GIT_AUTHOR_NAME", "GIT_AUTHOR_EMAIL", "GIT_COMMITTER_NAME", "GIT_COMMITTER_EMAIL",
                "GIT_AUTHOR_DATE", "GIT_COMMITTER_DATE")


def git_env(home: Path) -> dict:
    return {
        "PATH": os.environ.get("PATH", "/usr/local/bin:/usr/bin:/bin"),
        "HOME": str(home), "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull,
        "GIT_AUTHOR_NAME": "fixture", "GIT_AUTHOR_EMAIL": "fixture@example.invalid",
        "GIT_COMMITTER_NAME": "fixture", "GIT_COMMITTER_EMAIL": "fixture@example.invalid",
        "GIT_AUTHOR_DATE": "2020-01-01T00:00:00 +0000",
        "GIT_COMMITTER_DATE": "2020-01-01T00:00:00 +0000",
        "LC_ALL": "C", "LANG": "C",
    }


def test_end_to_end_intake_then_discover(tmp_path):
    home = tmp_path / "home"
    home.mkdir()
    repo = tmp_path / "repo"
    repo.mkdir()
    subprocess.run(["git", "init", "-q", "-b", "main", str(repo)], env=git_env(home), check=True)
    (repo / "pyproject.toml").write_text(
        '[project]\nname = "demo"\ndependencies = ["langgraph>=1.0"]\n', encoding="utf-8")
    (repo / "agent.py").write_text(TOOL_SOURCE, encoding="utf-8")
    subprocess.run(["git", "-C", str(repo), "add", "-A"], env=git_env(home), check=True)
    subprocess.run(["git", "-C", str(repo), "commit", "-qm", "init"], env=git_env(home), check=True)

    result = intake(str(repo), tmp_path / "work", max_files=50, max_total_bytes=1_000_000, timeout=60)
    report = discover(result.copy_dir, result, max_file_bytes=MAX_BYTES)

    assert report.commit == result.commit
    assert report.manifest_sha256 == result.manifest_sha256
    assert ("framework", "langgraph") in {(fact.kind, fact.name) for fact in report.facts}
    assert tool_names(report) == ["send_email"]
    assert report.probe_errors == ()
