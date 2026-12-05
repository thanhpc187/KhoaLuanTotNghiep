from agent_pentest.discovery.frameworks import discover

CREW = '''
from crewai import Agent, Task, Crew, Process
from crewai.tools import tool, BaseTool
from crewai_tools import SerperDevTool
import smtplib

@tool("send_email")
def send_email(to: str, body: str):
    """Send an email"""
    smtplib.SMTP("x").sendmail("a", to, body)

class FileWriter(BaseTool):
    name: str = "write_file"
    def _run(self, p): open(p, "w").write("x")

search = SerperDevTool()
researcher = Agent(role="Researcher", goal="g", tools=[search], allow_delegation=True)
writer = Agent(role="Writer", goal="g", tools=[send_email, FileWriter()], memory=True)
t1 = Task(description="Research {topic}", agent=researcher)
t2 = Task(description="Write", agent=writer, human_input=True)
crew = Crew(agents=[researcher, writer], tasks=[t1, t2], process=Process.sequential)
crew.kickoff(inputs={"topic": "ai"})
'''

OPENAI = '''
from agents import Agent, Runner, function_tool, WebSearchTool, handoff

@function_tool
def refund(order_id: str):
    """Refund an order"""
    import requests
    requests.post("http://x")

billing = Agent(name="Billing", instructions="i", tools=[refund])
triage = Agent(name="Triage", instructions="i", tools=[WebSearchTool()], handoffs=[billing, handoff(billing)])
r = Runner.run_sync(triage, "hi")
'''


class FakeView:
    def __init__(self, texts):
        self.files, self.skipped, self.commit, self._t = {k: "h" for k in texts}, {}, "a" * 40, texts

    def read(self, path):
        return self._t.get(path)


def card(report, framework):
    return next(c for c in report["cards"] if c["framework"] == framework)


def test_crewai_capabilities():
    c = card(discover(FakeView({"app/crew.py": CREW})), "crewai")
    cap = c["capabilities"]
    assert cap["topology"] == "crew-sequential" and cap["multi_agent"] and cap["memory"] and cap["human_in_loop"]
    assert {"send", "write", "network"} <= set(cap["effects"])
    assert {t["name"] for t in c["facts"]["tools"]} == {"SerperDevTool", "send_email", "write_file"}
    assert "inputs.topic" in c["facts"]["input_channels"]
    assert c["support"] == "SUPPORTED_WITH_LIMITS" and c["blockers"] == []  # hợp đồng hỗ trợ: crewai có adapter
    assert set(c["facts"]["tools"][0]) >= {"name", "effects"}


def test_openai_agents_root_and_handoffs():
    report = discover(FakeView({"main.py": OPENAI}))
    assert [c["name"] for c in report["cards"]] == ["triage"]
    cap = report["cards"][0]["capabilities"]
    assert cap["topology"] == "handoff" and {"network", "payment", "read"} <= set(cap["effects"])
    assert next(a for a in cap["agents"] if a["name"] == "triage")["handoffs"] == ["billing"]


def test_mixed_repo_unique_names_and_status():
    report = discover(FakeView({"a/crew.py": CREW, "b/crew.py": CREW, "main.py": OPENAI}))
    names = [c["name"] for c in report["cards"]]
    assert len(names) == len(set(names)) == 3
    assert report["frameworks"] == ["crewai", "openai_agents"] and report["declared_status"] == "ok"


def test_unknown_repo_reports_none_found():
    report = discover(FakeView({"x.py": "print(1)"}))
    assert report["cards"] == [] and report["declared_status"] == "none_found"


def test_syntax_error_is_ignored():
    assert discover(FakeView({"bad.py": "def (:"}))["declared_status"] == "none_found"