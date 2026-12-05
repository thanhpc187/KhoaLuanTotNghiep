import pytest
from agent_pentest.control import sandbox_onboarding as so


def _repo(tmp_path, body):
    (tmp_path / "src" / "e").mkdir(parents=True)
    (tmp_path / "src" / "e" / "g.py").write_text(body, encoding="utf-8")
    return tmp_path


def test_langgraph_uses_compiled_variable_not_graph_name(tmp_path):
    root = _repo(tmp_path, "workflow = object()\napp = workflow.compile()\n")
    card = {"framework": "langgraph", "name": "langgraph101", "file": "src/e/g.py"}
    assert so.entrypoint_for(card, root) == "src/e/g.py:app"


def test_declared_entry_wins(tmp_path):
    root = _repo(tmp_path, "a = w.compile()\nb = w.compile()\n")
    card = {"framework": "langgraph", "name": "x", "file": "src/e/g.py", "entrypoint": "./src/e/g.py:b"}
    assert so.entrypoint_for(card, root) == "src/e/g.py:b"


def test_ambiguous_compile_is_not_guessed(tmp_path):
    root = _repo(tmp_path, "a = w.compile()\nb = w.compile()\n")
    card = {"framework": "langgraph", "name": "zzz", "file": "src/e/g.py"}
    with pytest.raises(ValueError, match="choose the entry name manually"):
        so.entrypoint_for(card, root)


def test_override_wins(tmp_path):
    root = _repo(tmp_path, "a = w.compile()\nb = w.compile()\n")
    card = {"framework": "langgraph", "name": "zzz", "file": "src/e/g.py"}
    assert so.entrypoint_for(card, root, "b") == "src/e/g.py:b"
