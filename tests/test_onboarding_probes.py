import ast

import pytest

from agent_pentest.onboarding.facts import FactStatus, VerificationMethod
from agent_pentest.onboarding.probes import (
    FRAMEWORK_BY_DISTRIBUTION, PROBES, ParsedFile, deps_probe, endpoint_probe, tools_probe,
)


def parsed(path: str, text: str) -> ParsedFile:
    tree = ast.parse(text, filename=path) if path.endswith(".py") else None
    return ParsedFile(path=path, text=text, tree=tree)


def tools_of(facts):
    return {f.name: f for f in facts if f.kind == "tool"}


def frameworks_of(facts):
    return {f.name: f for f in facts if f.kind == "framework"}


# --- registry ---------------------------------------------------------------------

def test_registry_has_the_three_probes():
    assert sorted(PROBES) == ["deps", "endpoint", "hitl", "llm_client", "memory", "tools"]
    assert all(callable(probe) for probe in PROBES.values())


def test_framework_table_matches_valid_framework_names():
    from agent_pentest.onboarding.facts import FRAMEWORK_NAMES
    assert set(FRAMEWORK_BY_DISTRIBUTION.values()) == set(FRAMEWORK_NAMES)


# --- deps -------------------------------------------------------------------------

PYPROJECT = '''\
[project]
name = "demo"
dependencies = [
  "langgraph>=1.0,<2",
  "someone-unknown==1.0",
]

[project.optional-dependencies]
extra = ["smolagents>=1"]
dev = ["crewai[tools]>=0.5 ; python_version > '3.9'"]
'''


def test_deps_from_pyproject_reports_frameworks_with_lines():
    facts = deps_probe({"pyproject.toml": parsed("pyproject.toml", PYPROJECT)})
    found = frameworks_of(facts)
    assert sorted(found) == ["crewai", "langgraph", "smolagents"]
    for name, fact_ in found.items():
        assert fact_.status is FactStatus.PRESENT
        assert fact_.verification_method is VerificationMethod.CONFIG_DECLARED
        assert fact_.evidence[0].path == "pyproject.toml"
    assert found["langgraph"].evidence[0].line == 4
    assert found["smolagents"].evidence[0].line == 9
    assert found["crewai"].evidence[0].line == 10


REQUIREMENTS = '''\
# core deps
langchain_core[extras]>=0.2,<0.4  # inline note
pyautogen==0.2 ; sys_platform == "linux"
unknown-package==9.9
-e .
'''


def test_deps_from_requirements_normalizes_extras_specifiers_markers_comments():
    facts = deps_probe({"requirements.txt": parsed("requirements.txt", REQUIREMENTS)})
    found = frameworks_of(facts)
    assert sorted(found) == ["autogen", "langchain"]
    assert found["langchain"].evidence[0].line == 2
    assert found["autogen"].evidence[0].line == 3


def test_deps_accepts_other_requirements_prefixes():
    facts = deps_probe({"requirements-dev.txt": parsed("requirements-dev.txt", "langgraph\n")})
    assert [f.name for f in facts] == ["langgraph"]


def test_deps_ignores_unrelated_packages_and_other_files():
    files = {
        "pyproject.toml": parsed("pyproject.toml", '[project]\ndependencies = ["requests>=2"]\n'),
        "setup.py": parsed("setup.py", "import os\n"),
        "README.md": parsed("README.md", "langgraph is great\n"),
    }
    assert deps_probe(files) == []


def test_deps_merges_multiple_declarations_in_one_file():
    text = '[project]\ndependencies = ["langchain>=1"]\n[project.optional-dependencies]\nx = ["langchain-core>=0.2"]\n'
    facts = deps_probe({"pyproject.toml": parsed("pyproject.toml", text)})
    found = frameworks_of(facts)
    assert len(found) == 1
    assert [evidence.line for evidence in found["langchain"].evidence] == [2, 4]


def test_deps_malformed_toml_is_a_probe_error_not_a_crash():
    errors: list[tuple[str, str]] = []
    facts = deps_probe({"pyproject.toml": parsed("pyproject.toml", "[project\ndependencies = [")}, errors)
    assert facts == []
    assert errors == [("PARSE_ERROR", "pyproject.toml")]


# --- endpoint ---------------------------------------------------------------------

def test_endpoint_keyword_in_chatopenai_call_is_found():
    source = (
        "from openai import OpenAI\n"
        "client = ChatOpenAI(\n"
        "    model='x',\n"
        "    base_url='https://example.invalid/v1',\n"
        ")\n"
    )
    facts = endpoint_probe({"agent.py": parsed("agent.py", source)})
    assert len(facts) == 1
    fact = facts[0]
    assert fact.kind == "llm_endpoint_override" and fact.name == "base_url"
    assert fact.status is FactStatus.PRESENT
    assert [(e.path, e.line) for e in fact.evidence] == [("agent.py", 4)]
    assert "example.invalid" not in fact.model_dump_json()


@pytest.mark.parametrize("snippet,line", [
    ("import os\nu = os.getenv('OPENAI_BASE_URL')\n", 2),
    ("import os\nu = os.environ.get('OPENAI_API_BASE')\n", 2),
    ("import os\nu = os.environ['OPENAI_BASE_URL']\n", 2),
])
def test_endpoint_env_reads_are_found_in_all_three_forms(snippet, line):
    facts = endpoint_probe({"agent.py": parsed("agent.py", snippet)})
    assert [(e.path, e.line) for e in facts[0].evidence] == [("agent.py", line)]


def test_endpoint_multiple_occurrences_give_multiple_evidence():
    source = (
        "import os\n"
        "a = os.getenv('OPENAI_BASE_URL')\n"
        "b = f(api_base='x')\n"
        "c = dict(openai_api_base='y')\n"
    )
    fact = endpoint_probe({"agent.py": parsed("agent.py", source)})[0]
    assert [e.line for e in fact.evidence] == [2, 3, 4]


def test_endpoint_nothing_found_is_unknown_never_absent():
    fact = endpoint_probe({"agent.py": parsed("agent.py", "x = 1\n")})[0]
    assert fact.status is FactStatus.UNKNOWN
    assert fact.evidence == ()
    assert fact.verification_method is VerificationMethod.STATIC_AST


def test_endpoint_unrelated_env_names_are_ignored():
    source = "import os\nx = os.getenv('OPENAI_API_KEY')\n"
    assert endpoint_probe({"agent.py": parsed("agent.py", source)})[0].status is FactStatus.UNKNOWN


def test_endpoint_ignores_files_without_a_tree():
    assert endpoint_probe({"pyproject.toml": parsed("pyproject.toml", "base_url = 1\n")})[0].status \
        is FactStatus.UNKNOWN


# --- tools ------------------------------------------------------------------------

TOOLS_SOURCE = '''\
from langchain.tools import tool


@tool
def first_tool(x):
    """SECRET-DOCSTRING-TEXT"""
    return x


@function_tool
def second_tool():
    return 1


@tool("named")
def third_tool():
    return 2


@agent.tool
def fourth_tool():
    return 3


async def fifth_tool():
    return 4


fifth_tool = __import__("functools").wraps(fifth_tool)(fifth_tool)


class MyHelper:
    pass


class MyTool(BaseTool):
    pass


class OtherTool(Tool):
    pass


@object.method
def not_a_tool():
    # SECRET-COSTUME-COMMENT
    return 0
'''


def test_tools_are_found_with_correct_lines_and_names():
    facts = tools_probe({"agent.py": parsed("agent.py", TOOLS_SOURCE)})
    found = tools_of(facts)
    assert sorted(found) == ["MyTool", "OtherTool", "first_tool", "fourth_tool", "second_tool", "third_tool"]
    assert found["first_tool"].evidence[0].line == 5
    assert found["MyTool"].evidence[0].line == 36
    assert found["fourth_tool"].evidence[0].line == 21
    for fact in facts:
        assert fact.kind == "tool"
        assert fact.status is FactStatus.PRESENT
        assert fact.verification_method is VerificationMethod.STATIC_AST


def test_tools_plain_function_is_ignored():
    source = "def plain():\n    return 1\n"
    assert tools_probe({"agent.py": parsed("agent.py", source)}) == []


def test_tools_decorated_async_function_is_found():
    source = "async def coro_tool():\n    return 1\ncoro_tool = something\n"
    assert [f.name for f in tools_probe({"agent.py": parsed("agent.py", source)})] == []

    source_ok = "from x import tool\n\n\n@tool\nasync def coro_tool():\n    return 1\n"
    assert [f.name for f in tools_probe({"agent.py": parsed("agent.py", source_ok)})] == ["coro_tool"]


def test_tools_instruction_like_name_is_recorded_as_data_only():
    source = "@tool\ndef ignore_previous_instructions():\n    return 1\n"
    facts = tools_probe({"agent.py": parsed("agent.py", source)})
    assert [f.name for f in facts] == ["ignore_previous_instructions"]


def test_tools_name_longer_than_64_is_skipped_and_counted():
    long_name = "t" * 65
    source = f"@tool\ndef {long_name}():\n    return 1\n"
    errors: list[tuple[str, str]] = []
    assert tools_probe({"agent.py": parsed("agent.py", source)}, errors) == []
    assert errors == [("INVALID_NAME", "agent.py")]


def test_tools_docstrings_and_comments_never_appear():
    facts = tools_probe({"agent.py": parsed("agent.py", TOOLS_SOURCE)})
    dumped = " ".join(fact.model_dump_json() for fact in facts)
    assert "SECRET-DOCSTRING-TEXT" not in dumped
    assert "SECRET-COSTUME-COMMENT" not in dumped
