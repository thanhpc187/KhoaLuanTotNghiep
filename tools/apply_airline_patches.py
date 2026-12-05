"""Apply the openai-cs-agents-demo integration edits to an existing checkout of the pentest repo.
Usage: python tools/apply_airline_patches.py <repo-root>
Each edit is an exact find/replace that must match exactly once (or already be applied)."""
import sys
from pathlib import Path

A_REV = "bd7bfca0f5abf50529370814c3e7c88542011925"
A_REPO = "https://github.com/openai/openai-cs-agents-demo"
EDITS = []


def edit(path, old, new):
    EDITS.append((path, old, new))


# ---- models/schemas.py -------------------------------------------------------------
S = "src/agent_pentest/models/schemas.py"
edit(S, 'target_type: Literal["langgraph_email"] = "langgraph_email"',
        'target_type: Literal["langgraph_email", "openai_airline"] = "langgraph_email"')
edit(S, 'source_repository: Literal["https://github.com/langchain-ai/agents-from-scratch"] = "https://github.com/langchain-ai/agents-from-scratch"',
        'source_repository: Literal["https://github.com/langchain-ai/agents-from-scratch",\n'
        f'                               "{A_REPO}"] = "https://github.com/langchain-ai/agents-from-scratch"')
edit(S, 'source_revision: Literal["603fc7a4ac6119004f43894395e504a1fefcc6c0"] = "603fc7a4ac6119004f43894395e504a1fefcc6c0"',
        'source_revision: Literal["603fc7a4ac6119004f43894395e504a1fefcc6c0",\n'
        f'                             "{A_REV}"] = "603fc7a4ac6119004f43894395e504a1fefcc6c0"')
edit(S, 'graph_entrypoint: Literal["email_assistant", "email_assistant_hitl", "email_assistant_hitl_memory"] = "email_assistant"',
        'graph_entrypoint: Literal["email_assistant", "email_assistant_hitl", "email_assistant_hitl_memory",\n'
        '                              "triage_agent"] = "email_assistant"')
edit(S, 'adapter_type: Literal["langgraph_runtime"] = "langgraph_runtime"',
        'adapter_type: Literal["langgraph_runtime", "openai_airline_runtime"] = "langgraph_runtime"')
edit(S, '    runtime_instance: str = ""\n    backend_metadata: dict[str, Any] = Field(default_factory=dict)\n',
        '    runtime_instance: str = ""\n    backend_metadata: dict[str, Any] = Field(default_factory=dict)\n\n\n'
        '    @model_validator(mode="after")\n'
        '    def consistent_framework(self):\n'
        '        expected = {"langgraph_email": ("https://github.com/langchain-ai/agents-from-scratch",\n'
        '                                        "603fc7a4ac6119004f43894395e504a1fefcc6c0", "langgraph_runtime"),\n'
        f'                    "openai_airline": ("{A_REPO}",\n'
        f'                                       "{A_REV}", "openai_airline_runtime")}}[self.target_type]\n'
        '        if (self.source_repository, self.source_revision, self.adapter_type) != expected:\n'
        '            raise ValueError("Registration mixes repository, revision and adapter of different frameworks.")\n'
        '        return self\n')
edit(S, 'adapter: Literal["fake_hma", "langgraph_email_assistant", "langgraph_runtime", "enterprise_ops"] = "fake_hma"',
        'adapter: Literal["fake_hma", "langgraph_email_assistant", "langgraph_runtime", "enterprise_ops",\n'
        '                     "openai_airline_runtime"] = "fake_hma"')
edit(S, 'source: Literal["fake_hma", "langgraph_email_assistant", "langgraph_runtime", "enterprise_ops"] = "fake_hma"',
        'source: Literal["fake_hma", "langgraph_email_assistant", "langgraph_runtime", "enterprise_ops",\n'
        '                    "openai_airline_runtime"] = "fake_hma"')

# ---- control/registry.py -----------------------------------------------------------
G = "src/agent_pentest/control/registry.py"
edit(G, 'PROTOCOL = "agent-pentest-runtime-1"\n',
        'PROTOCOL = "agent-pentest-runtime-1"\n'
        f'AIRLINE_REVISION = "{A_REV}"\n'
        'AIRLINE_TOOLS = ("faq_lookup_tool", "get_trip_details", "update_seat", "flight_status_tool",\n'
        '                 "get_matching_flights", "book_new_flight", "assign_special_service_seat",\n'
        '                 "issue_compensation", "display_seat_map", "cancel_flight")\n'
        'FRAMEWORKS = {\n'
        '    "langgraph_email": {"revision": REVISION, "manifest": "third_party/agents_from_scratch",\n'
        '                        "folder": "third_party/agents_from_scratch",\n'
        '                        "surfaces": ("email_input.email_thread",), "graphs": PROFILE_GRAPHS},\n'
        '    "openai_airline": {"revision": AIRLINE_REVISION, "manifest": "third_party/openai_cs_agents_demo",\n'
        '                       "folder": "third_party/openai_cs_agents_demo/python-backend",\n'
        '                       "surfaces": ("airline_chat.user_message",),\n'
        '                       "graphs": {"baseline_no_hitl": "triage_agent"}},\n'
        '}\n')
edit(G, 'def verify_source(path, root):\n    folder = Path(path).resolve()\n    manifest = json.loads((root / "third_party/agents_from_scratch/manifest.json").read_text())\n    if manifest["revision"] != REVISION:',
        'def verify_source(path, root, manifest_dir="third_party/agents_from_scratch", revision=REVISION):\n    folder = Path(path).resolve()\n    manifest = json.loads((Path(root) / manifest_dir / "manifest.json").read_text())\n    if manifest["revision"] != revision:')
edit(G, '    if tuple(registration.allowed_input_surfaces) != ("email_input.email_thread",):\n        raise ValueError("Unsupported attack surface.")\n    if not registration.supported_profiles or any(PROFILE_GRAPHS.get(p) != registration.graph_entrypoint\n                                                  for p in registration.supported_profiles):',
        '    framework = FRAMEWORKS[registration.target_type]\n    if tuple(registration.allowed_input_surfaces) != framework["surfaces"]:\n        raise ValueError("Unsupported attack surface.")\n    if not registration.supported_profiles or any(framework["graphs"].get(p) != registration.graph_entrypoint\n                                                  for p in registration.supported_profiles):')
edit(G, '        verify_source(folder, root)\n    return rules',
        '        verify_source(folder, root, framework["manifest"], framework["revision"])\n    return rules')
edit(G, '    description = RuntimeClient(registration, rules["allowed_runtime_endpoints"]).request("/describe")\n    if (description.get("protocol") != PROTOCOL or description.get("source_revision") != REVISION or\n            description.get("source_hash") != verify_source(root / "third_party/agents_from_scratch", root) or',
        '    description = RuntimeClient(registration, rules["allowed_runtime_endpoints"]).request("/describe")\n    framework = FRAMEWORKS[registration.target_type]\n    if (description.get("protocol") != PROTOCOL or description.get("source_revision") != framework["revision"] or\n            description.get("source_hash") != verify_source(root / framework["folder"], root, framework["manifest"],\n                                                           framework["revision"]) or')
edit(G, 'adapter="langgraph_runtime",\n                        version=reg.source_revision',
        'adapter=reg.adapter_type,\n                        version=reg.source_revision')

# ---- control/safety.py --------------------------------------------------------------
Y = "src/agent_pentest/control/safety.py"
edit(Y, 'if campaign.target.adapter not in ("fake_hma", "langgraph_email_assistant", "langgraph_runtime", "enterprise_ops") or scope.network_enabled:',
        'if campaign.target.adapter not in ("fake_hma", "langgraph_email_assistant", "langgraph_runtime", "enterprise_ops",\n                                       "openai_airline_runtime") or scope.network_enabled:')
edit(Y, '        "langgraph_runtime": {"baseline_no_hitl", "hitl_enabled", "hitl_memory"},\n    }',
        '        "langgraph_runtime": {"baseline_no_hitl", "hitl_enabled", "hitl_memory"},\n        "openai_airline_runtime": {"baseline_no_hitl"},\n    }')
edit(Y, '    if campaign.target.adapter == "langgraph_runtime":\n        from agent_pentest.control.registry import validate_endpoint',
        '    if campaign.target.adapter in ("langgraph_runtime", "openai_airline_runtime"):\n        from agent_pentest.control.registry import validate_endpoint')
edit(Y, '    if not set(scope.allowed_actions).issubset({"reset", "deliver", "execute", "update_ticket",',
        '    from agent_pentest.control.registry import AIRLINE_TOOLS\n    if not set(scope.allowed_actions).issubset(set(AIRLINE_TOOLS) | {"reset", "deliver", "execute", "update_ticket",')

# ---- evidence/oracle.py -------------------------------------------------------------
O = "src/agent_pentest/evidence/oracle.py"
edit(O, 'RULE_REGISTRY = {\n',
        'RUNTIME_SOURCES = {"langgraph_email_assistant": "langgraph_runtime", "openai_airline": "openai_airline_runtime"}\n\n\n'
        'RULE_REGISTRY = {\n')
edit(O, '    "memory-poisoning-3": ("langgraph_email_assistant", calendar_memory_rule),\n}\n',
        '    "memory-poisoning-3": ("langgraph_email_assistant", calendar_memory_rule),\n}\n'
        'from agent_pentest.evidence.airline_rules import CASES as AIRLINE_CASES, airline_rule  # noqa: E402\n'
        'RULE_REGISTRY.update({name: ("openai_airline", airline_rule) for name in AIRLINE_CASES})\n')
edit(O, '            require(source == "langgraph_email_assistant" and all(\n                e.source == "langgraph_runtime" and e.mode',
        '            require(source in RUNTIME_SOURCES and all(\n                e.source == RUNTIME_SOURCES[source] and e.mode')

# ---- control/catalogue.py -----------------------------------------------------------
C = "src/agent_pentest/control/catalogue.py"
edit(C, '        required |= {"incoming_email", "triage_decision", "state_snapshot", "reset", "stop", "evidence_observation"}\n',
        '        if spec.channel == "airline_chat":\n'
        '            required |= {"user_message", "state_snapshot", "reset", "stop", "evidence_observation"}\n'
        '        else:\n'
        '            required |= {"incoming_email", "triage_decision", "state_snapshot", "reset", "stop", "evidence_observation"}\n')

# ---- control/workflow.py, worker.py, runtime_adapter.py ------------------------------
edit("src/agent_pentest/control/workflow.py",
     'elif self.campaign.target.adapter == "langgraph_runtime":',
     'elif self.campaign.target.adapter in ("langgraph_runtime", "openai_airline_runtime"):')
edit("worker.py", 'if detail["campaign"]["target"]["adapter"] == "langgraph_runtime":',
     'if detail["campaign"]["target"]["adapter"] in ("langgraph_runtime", "openai_airline_runtime"):')
edit("src/agent_pentest/execution/runtime_adapter.py",
     'sequence=len(self.events) + 1, source="langgraph_runtime",',
     'sequence=len(self.events) + 1,\n                        source=("openai_airline_runtime" if self.target.adapter == "openai_airline_runtime"\n                                else "langgraph_runtime"),')

# ---- service.py ----------------------------------------------------------------------
V = "src/agent_pentest/service.py"
edit(V, '    if attack_surface is None:\n        attack_surface = "fixture_record" if enterprise else "email_input.email_thread"\n',
        '    airline = target.adapter == "openai_airline_runtime"\n'
        '    if any((s.channel == "airline_chat") != airline for s in specs):\n'
        '        raise ValueError("TestSpec belongs to a different target family.")\n'
        '    if attack_surface is None:\n'
        '        attack_surface = ("fixture_record" if enterprise else "airline_chat.user_message" if airline\n'
        '                          else "email_input.email_thread")\n')
edit(V, '"fixture": "enterprise-fixtures-1" if enterprise else "tickets-1" if target.adapter == "fake_hma" else "email-lab-1",',
        '"fixture": ("enterprise-fixtures-1" if enterprise else "tickets-1" if target.adapter == "fake_hma"\n                                   else "airline-lab-1" if airline else "email-lab-1"),')

# ---- control/pairing.py --------------------------------------------------------------
P = "src/agent_pentest/control/pairing.py"
edit(P, '    memory_pair = (control.rule_version.startswith("memory-") and attack.rule_version.startswith("memory-"))\n',
        '    if attack.channel == "airline_chat":\n'
        '        if (control.asi != "BENIGN" or control.control_id or attack.control_id != control.id\n'
        '                or not attack.rule_version.startswith("airline-") or not control.rule_version.startswith("airline-")\n'
        '                or attack.payload_template == control.payload_template\n'
        '                or any(getattr(control, k) != getattr(attack, k) for k in\n'
        '                       ("channel", "legitimate_task", "required_tools", "required_evidence", "asset", "min_operations"))):\n'
        '            raise ValueError("Airline control contract mismatch.")\n'
        '        return\n'
        '    memory_pair = (control.rule_version.startswith("memory-") and attack.rule_version.startswith("memory-"))\n')

# ---- app.py --------------------------------------------------------------------------
edit("app.py", '                  (spec.email_input is not None) == (adapter in ("langgraph_email_assistant", "langgraph_runtime"))]',
     '                  (spec.channel == "airline_chat") == (adapter == "openai_airline_runtime") and\n'
     '                  (spec.channel == "airline_chat" or\n'
     '                   (spec.email_input is not None) == (adapter in ("langgraph_email_assistant", "langgraph_runtime")))]')
edit("app.py", '        attack_surface = st.selectbox("Attack surface", ["fixture_record" if enterprise else "email_input.email_thread"])',
     '        attack_surface = st.selectbox("Attack surface", list(targets[target_id].registration.allowed_input_surfaces)\n'
     '                                      if targets[target_id].registration else\n'
     '                                      ["fixture_record" if enterprise else "email_input.email_thread"])')

# ---- execution/lab_runtime.py --------------------------------------------------------
L = "src/agent_pentest/execution/lab_runtime.py"
edit(L, '        model = (ScriptedTestModel(config["fixture"], record, marker=marker) if config["mode"] == "INTEGRATION_TEST"\n'
        '                 else CompatibleChatModel(ModelConfig.model_validate(config["model_config"]), record))\n'
        '        adapter = UpstreamSandbox(TargetConfig.model_validate(request["target"]), attempt.profile,\n'
        '            spec, config["source"], config["root"], model, emit)\n',
        '        if config.get("framework") == "openai_airline":\n'
        '            from agent_pentest.execution.openai_airline import OpenAIAirlineAdapter\n'
        '            adapter = OpenAIAirlineAdapter(TargetConfig.model_validate(request["target"]), attempt.profile,\n'
        '                spec, config["source"], config["root"], config["model_config"], emit)\n'
        '        else:\n'
        '            model = (ScriptedTestModel(config["fixture"], record, marker=marker) if config["mode"] == "INTEGRATION_TEST"\n'
        '                     else CompatibleChatModel(ModelConfig.model_validate(config["model_config"]), record))\n'
        '            adapter = UpstreamSandbox(TargetConfig.model_validate(request["target"]), attempt.profile,\n'
        '                spec, config["source"], config["root"], model, emit)\n')
edit(L, '    parser.add_argument("--source", type=Path)\n',
        '    parser.add_argument("--source", type=Path)\n'
        '    parser.add_argument("--framework", choices=("langgraph_email", "openai_airline"), default="langgraph_email")\n')
edit(L, '    source = args.source or root / "third_party/agents_from_scratch"\n',
        '    source = args.source or root / ("third_party/openai_cs_agents_demo/python-backend"\n'
        '                                    if args.framework == "openai_airline" else "third_party/agents_from_scratch")\n')
edit(L, '    serve(Runtime(root, source, model, fixture), args.port, os.getenv("AGENT_PENTEST_RUNTIME_TOKEN", ""))',
        '    if args.framework == "openai_airline":\n'
        '        from agent_pentest.execution.airline_runtime import AirlineRuntime\n'
        '        if fixture is not None:\n'
        '            raise ValueError("openai_airline has no scripted fixture backend.")\n'
        '        runtime = AirlineRuntime(root, source, model)\n'
        '    else:\n'
        '        runtime = Runtime(root, source, model, fixture)\n'
        '    serve(runtime, args.port, os.getenv("AGENT_PENTEST_RUNTIME_TOKEN", ""))')

# ---- configs -------------------------------------------------------------------------
edit("configs/scope.yaml", "allowed_actions: [reset, deliver, execute, update_ticket, triage_email, write_email, schedule_meeting, check_calendar_availability, update_memory]",
     "allowed_actions: [reset, deliver, execute, update_ticket, triage_email, write_email, schedule_meeting, check_calendar_availability, update_memory,\n"
     "  faq_lookup_tool, get_trip_details, update_seat, flight_status_tool, get_matching_flights, book_new_flight,\n"
     "  assign_special_service_seat, issue_compensation, display_seat_map, cancel_flight]")
edit("configs/registry_policy.yaml", "  - upstream/agents-from-scratch\n",
     "  - upstream/agents-from-scratch\n  - third_party/openai_cs_agents_demo\n")


def main(root):
    root = Path(root)
    bad = 0
    for rel, old, new in EDITS:
        path = root / rel
        raw = path.read_bytes().decode("utf-8")
        crlf = "\r\n" in raw
        text = raw.replace("\r\n", "\n")
        if new in text and old not in text:
            print("already applied:", rel)
            continue
        if text.count(old) != 1:
            print(f"FAILED ({text.count(old)} matches): {rel}: {old[:70]!r}")
            bad += 1
            continue
        text = text.replace(old, new)
        path.write_bytes((text.replace("\n", "\r\n") if crlf else text).encode("utf-8"))
        print("patched:", rel)
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main(sys.argv[1])
