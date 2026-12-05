import os

from agent_pentest.discovery import static_scan as ss

PY = """import os, subprocess, pickle, yaml, importlib
from langchain import hub
def run(user, blob, name):
    eval(user)
    exec("print(1)")
    pickle.loads(blob)
    yaml.load(blob)
    yaml.load(blob, Loader=yaml.SafeLoader)
    os.system(user)
    os.system("echo ok")
    subprocess.run(["pip", "install", "left-pad"])
    subprocess.run(user, shell=True)
    importlib.import_module(name)
    importlib.import_module("json")
    prompt = hub.pull("someone/prompt")
    model = load(path, trust_remote_code=True)
    server = MCPServerStdio(params={"command": "npx", "args": ["-y", "some-mcp-server"]})
    pinned = MCPServerStdio(params={"command": "npx", "args": ["-y", "ok-server@1.2.3"]})
    card = "https://x/.well-known/agent.json"
"""
REQUIREMENTS = """# comment
requests==2.31.0
langchain>=0.2
-r other.txt
git+https://github.com/a/b.git
git+https://github.com/a/c.git@""" + "a" * 40 + """
flask
"""
PYPROJECT = """[project]
dependencies = ["crewai==0.1.0", "openai>=1", "pkg ; python_version>'3'"]
[tool.poetry.dependencies]
python = "^3.11"
foo = "^1.0"
bar = "1.2.3"
"""


def tree(tmp_path):
    (tmp_path / "app").mkdir()
    (tmp_path / "app" / "agent.py").write_text(PY)
    (tmp_path / "requirements.txt").write_text(REQUIREMENTS)
    (tmp_path / "pyproject.toml").write_text(PYPROJECT)
    (tmp_path / "bad.py").write_text("def (:\n")
    (tmp_path / "node_modules").mkdir()
    (tmp_path / "node_modules" / "x.py").write_text("eval(user)\n")
    return tmp_path


def test_python_findings_are_precise_and_literal_arguments_are_ignored(tmp_path):
    res = ss.scan(tree(tmp_path))
    py = [f for f in res["findings"] if f["file"] == "app/agent.py"]
    got = {(f["code"], f["line"]) for f in py}
    assert ("UNSAFE_EVAL", 4) in got and ("UNSAFE_EVAL", 5) not in got
    assert ("UNSAFE_DESERIALIZE", 6) in got and ("UNSAFE_YAML", 7) in got and ("UNSAFE_YAML", 8) not in got
    assert ("DYNAMIC_SHELL", 9) in got and ("DYNAMIC_SHELL", 12) in got and ("DYNAMIC_SHELL", 10) not in got
    assert ("RUNTIME_PACKAGE_INSTALL", 11) in got
    assert ("DYNAMIC_IMPORT", 13) in got and ("DYNAMIC_IMPORT", 14) not in got
    assert ("REMOTE_PROMPT_HUB", 15) in got and ("TRUST_REMOTE_CODE", 16) in got
    assert ("MCP_UNPINNED_PACKAGE", 17) in got and ("MCP_UNPINNED_PACKAGE", 18) not in got
    assert ("MCP_TOOL_SOURCE", 17) in got and ("MCP_TOOL_SOURCE", 18) in got and ("A2A_AGENT_CARD", 19) in got
    assert all(f["snippet"] for f in py)


def test_dependency_files_and_lockfile_and_skips(tmp_path):
    res = ss.scan(tree(tmp_path))
    req = sorted((f["code"], f["line"]) for f in res["findings"] if f["file"] == "requirements.txt")
    assert req == [("UNPINNED_DEPENDENCY", 3), ("UNPINNED_DEPENDENCY", 7), ("VCS_DEPENDENCY_UNPINNED", 5)]
    snippets = [f["snippet"] for f in res["findings"] if f["file"] == "pyproject.toml"]
    assert any("openai" in s for s in snippets) and any("foo" in s for s in snippets) and not any("crewai" in s or "bar" in s for s in snippets)
    assert any(f["code"] == "NO_LOCKFILE" for f in res["findings"])
    assert {"file": "bad.py", "reason": "không phân tích được cú pháp"} in res["skipped"]
    assert not any(f["file"].startswith("node_modules") for f in res["findings"])
    (tmp_path / "uv.lock").write_text("")
    assert not any(f["code"] == "NO_LOCKFILE" for f in ss.scan(tmp_path)["findings"])


def test_scan_is_deterministic_and_does_not_follow_symlinks(tmp_path):
    root = tree(tmp_path)
    outside = tmp_path.parent / (tmp_path.name + "-outside")
    outside.mkdir()
    (outside / "evil.py").write_text("eval(user)\n")
    os.symlink(outside / "evil.py", root / "link.py")
    first, second = ss.scan(root), ss.scan(root)
    assert first == second
    assert not any(f["file"] == "link.py" for f in first["findings"])
    assert {"file": "link.py", "reason": "liên kết tượng trưng, bỏ qua"} in first["skipped"]


def test_coverage_merge_never_creates_observed():
    rows = [{"asi": "ASI04", "status": "PENDING_STATIC", "reason": "x"}, {"asi": "ASI05", "status": "NOT_APPLICABLE", "reason": "y"},
            {"asi": "ASI01", "status": "GENERATED", "reason": ""}]
    merged = ss.apply_to_coverage(rows, {"counts": {"ASI04": 3, "ASI05": 2}})
    assert [r["status"] for r in merged] == ["STATIC_FINDINGS", "STATIC_FINDINGS", "GENERATED"]
    assert rows[0]["status"] == "PENDING_STATIC"
    clean = ss.apply_to_coverage(rows, {"counts": {}})
    assert clean[0]["status"] == "STATIC_CLEAN" and clean[1]["status"] == "NOT_APPLICABLE"
    assert all(r["status"] != "OBSERVED" for r in merged + clean)