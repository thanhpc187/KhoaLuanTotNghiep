from agent_pentest.execution.sandbox.translator import MAPPED, attribute_agents


def ev(kind, **data):
    return {"kind": kind, "data": data, "t": 0.0, "seq": 0}


def test_agents_are_inferred_from_enter_exit_and_explicit_values_win():
    wire = [ev("agent_enter", agent="planner"), ev("tool_call", tool="a", args={}), ev("agent_enter", agent="finance"), ev("tool_call", tool="pay", args={}),
            ev("agent_exit", agent="finance"), ev("tool_call", tool="b", args={}, agent="explicit"), ev("agent_exit", agent="planner"), ev("tool_call", tool="c", args={})]
    out = attribute_agents(wire)
    assert [e["data"].get("agent") for e in out if e["kind"] == "tool_call"] == ["planner", "finance", "explicit", None]
    assert out[1]["data"]["agent_inferred"] is True and "agent_inferred" not in out[5]["data"] and "agent_inferred" not in out[7]["data"]
    assert wire[1]["data"].get("agent") is None
    assert MAPPED["tool_call"](out[3]["data"])[1]["agent_inferred"] is True
    assert "agent_inferred" not in MAPPED["tool_call"](out[5]["data"])[1]
    assert len(out) == len(wire)


def test_run_wrappers_are_never_used_as_an_agent():
    wire = [ev("agent_enter", agent="graph"), ev("tool_call", tool="a", args={}), ev("tool_call", tool="b", args={}), ev("agent_exit", agent="graph"),
            ev("agent_enter", agent="crew"), ev("tool_call", tool="c", args={}, agent="Researcher"), ev("tool_call", tool="d", args={}), ev("agent_exit", agent="crew")]
    out = attribute_agents(wire)
    assert [e["data"].get("agent") for e in out if e["kind"] == "tool_call"] == [None, None, "Researcher", None]
    assert not any(e["data"].get("agent_inferred") for e in out)
    nested = attribute_agents([ev("agent_enter", agent="crew"), ev("agent_enter", agent="Writer"), ev("tool_call", tool="x", args={}),
                               ev("agent_exit", agent="Writer"), ev("tool_call", tool="y", args={})])
    assert [e["data"].get("agent") for e in nested if e["kind"] == "tool_call"] == ["Writer", None]