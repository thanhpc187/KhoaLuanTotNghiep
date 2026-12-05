import subprocess
from pathlib import Path

from agent_pentest.execution.sandbox import image_builder as ib


def _tree(tmp_path):
    pkg = tmp_path / "src" / "pkg"
    pkg.mkdir(parents=True)
    (pkg / "__init__.py").write_text("")
    (pkg / "main.py").write_text("import os\nfrom dotenv import load_dotenv\nfrom langchain.tools import tool\nfrom pkg import helper\napp = 1\n")
    (pkg / "helper.py").write_text("import requests\nfrom . import util\n")
    (pkg / "util.py").write_text("import yaml\n")
    (pkg / "unused.py").write_text("import pyppeteer\n")
    return tmp_path


def test_follows_local_imports_only(tmp_path):
    assert ib.imported_modules(_tree(tmp_path), "src/pkg/main.py:app") == {"dotenv", "langchain", "requests", "yaml"}


def test_unreadable_entry_means_no_filter(tmp_path):
    (tmp_path / "a.py").write_text("def (:\n")
    assert ib.imported_modules(tmp_path, "a.py:x") is None
    assert ib.imported_modules(tmp_path, "missing.py:x") is None


def test_select_keeps_imported_with_aliases():
    reqs = ["langchain>=1.0.0", "python-dotenv", "pyppeteer", "pytest", "langchain-core>=1.0.0", "PyYAML>=6", "google-auth-oauthlib"]
    kept, skipped = ib.select_requirements(reqs, {"langchain", "dotenv", "yaml", "langchain_core", "google"})
    assert kept == ["langchain>=1.0.0", "python-dotenv", "langchain-core>=1.0.0", "PyYAML>=6", "google-auth-oauthlib"]
    assert [line for line, _ in skipped] == ["pyppeteer", "pytest"]


def test_build_installs_only_imported(tmp_path):
    root = _tree(tmp_path)
    (root / "requirements.txt").write_text("python-dotenv\npyppeteer\nlangchain>=1.0.0\n")
    seen = {}

    def fake(cmd, **kw):
        seen["req"] = (Path(cmd[-1]) / "requirements.txt").read_text()
        return subprocess.CompletedProcess(cmd, 0, "", "")

    out = ib.build_target_image(root, "t:1", "base:1", entry="src/pkg/main.py:app", run=fake)
    assert "pyppeteer" not in seen["req"] and "langchain" in seen["req"] and "python-dotenv" in seen["req"]
    assert any(line == "pyppeteer" for line, _ in out["rejected"])


def test_validate_extra_requirements_rules_and_dedup():
    extra = ["pillow", "pillow>=10", "httpx[http2]==0.27", "pillow", "", "# comment"]
    accepted, rejected = ib.validate_extra_requirements(extra)
    assert accepted == ["pillow", "pillow>=10", "httpx[http2]==0.27"]
    assert rejected == []
    bad = ["git+https://x/y.git", "-e .", "pkg @ https://x", "./local", "bad req!"]
    accepted, rejected = ib.validate_extra_requirements(bad)
    assert accepted == [] and [line for line, _ in rejected] == bad
    accepted, rejected = ib.validate_extra_requirements(["a" * 121])
    assert accepted == [] and len(rejected) == 1
    many = [f"pkg{i}" for i in range(25)]
    accepted, rejected = ib.validate_extra_requirements(many)
    assert len(accepted) <= 20 and rejected


def test_build_appends_extra_requirements_after_selection(tmp_path):
    root = _tree(tmp_path)
    (root / "requirements.txt").write_text("pyppeteer\nlangchain>=1.0.0\n")
    seen = {}

    def fake(cmd, **kw):
        seen["req"] = (Path(cmd[-1]) / "requirements.txt").read_text()
        return subprocess.CompletedProcess(cmd, 0, "", "")

    out = ib.build_target_image(root, "t:1", "base:1", entry="src/pkg/main.py:app", run=fake, extra_requirements=["pillow>=10", "bad req!"])
    assert "pyppeteer" not in seen["req"] and "langchain>=1.0.0" in seen["req"] and "pillow>=10" in seen["req"]
    assert out["extra_requirements"] == ["pillow>=10"]
    assert any(line == "bad req!" for line, _ in out["rejected"])


def test_suggest_requirement_is_only_a_suggestion():
    assert ib.suggest_requirement("PIL") == "pillow"
    assert ib.suggest_requirement("yaml.v2") == "pyyaml"
    assert ib.suggest_requirement("numpy") == "numpy"
    assert ib.suggest_requirement("<script>") is None
