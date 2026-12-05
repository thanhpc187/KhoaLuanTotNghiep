from agent_pentest.control import sandbox_onboarding as so


def test_langgraph_json_declares_entry(tmp_path):
    (tmp_path / "src" / "e").mkdir(parents=True)
    (tmp_path / "src" / "e" / "g.py").write_text("a = w.compile()\nemail_assistant = w.compile()\n")
    (tmp_path / "langgraph.json").write_text('{"graphs": {"gmail": "./src/e/g.py:email_assistant"}}')
    card = {"framework": "langgraph", "name": "gmail", "file": "src/e/g.py"}
    assert so.entrypoint_for(card, tmp_path) == "src/e/g.py:email_assistant"


def test_langgraph_json_for_other_file_is_ignored(tmp_path):
    (tmp_path / "src" / "e").mkdir(parents=True)
    (tmp_path / "src" / "e" / "g.py").write_text("app = w.compile()\n")
    (tmp_path / "langgraph.json").write_text('{"graphs": {"x": "./src/e/other.py:zzz"}}')
    card = {"framework": "langgraph", "name": "x", "file": "src/e/g.py"}
    assert so.entrypoint_for(card, tmp_path) == "src/e/g.py:app"
