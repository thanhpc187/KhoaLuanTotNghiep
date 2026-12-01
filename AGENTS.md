# AGENTS.md — Rules for the coding agent

Project: Agent Pentest Framework (graduation thesis). Current version v0.3.4; v0.4 in development.
v0.4 design document: `docs/DESIGN_v0.4_ONBOARDING.md` (the single reference source for v0.4).

Language: the agent works, reasons in its notes, and reports in English. Project documentation under `docs/` stays in Vietnamese (R-CODE-6).

Every rule has a code (e.g. `R-ARCH-1`) so prompts and reports can reference it. If a rule cannot be followed, stop and report; never skip it silently.

---

## 0. v0.4 project summary

The system adds a new target agent through a controlled pipeline: clone → discover capabilities → sandbox → generate **draft** TestSpec → **human review** → freeze → worker runs. Observation goes through an LLM Gateway; judgment is made by a deterministic Oracle over a canonical trace. The LLM (local Ollama) only proposes and never decides a verdict.

## 1. Mandatory workflow

- **R-FLOW-1** Before editing: read `docs/DESIGN_v0.4_ONBOARDING.md`, `README.md`, the relevant schemas, and the existing tests of the module you are about to change.
- **R-FLOW-2** Do **exactly the phase/task** assigned. Do not work ahead on later phases and do not refactor "while you are there".
- **R-FLOW-3** Before writing code, state a short plan: files to create/edit, tests to add, related rules. Then code.
- **R-FLOW-4** Work in small steps. During a task run ONLY the test files of the modules you touched (`python -m pytest -q <paths> 2>&1 | tail -15`). Do not run the full suite per step.
- **R-FLOW-5** Write tests for oracle, safety, dedup and recovery **before or together with** the code.
- **R-FLOW-6** Verification budget per task:
  - (a) Full suite `python -m pytest -q 2>&1 | tail -15`: ONCE, at the end of the task, only if the task changed `src/` behavior or shared contracts (schemas, trace, oracle core, policy). Skip it for doc-only or single-module test-only tasks; the touched files' tests are enough.
  - (b) `python -m pip check`: ONLY if `pyproject.toml` or `requirements-lock.txt` changed (R-CODE-3), or when the owner's prompt asks for a phase-end check. Never otherwise.
  - (c) Never re-run a check that already passed unless code changed after it. Never re-run to "double-check". A failure is investigated once, fixed, then re-run once.
  - (d) Report real numbers from the one run; do not narrate verification steps.
  - Phase-end gate (the owner will say so in the prompt): full suite + `pip check` + `pytest --collect-only -q | tail -1` count.
- **R-FLOW-7** If a requirement is unclear, or code and documentation contradict each other: record it in `docs/DECISIONS.md` (question, options, temporary choice) and ask. Do not invent requirements.
- **R-FLOW-8** Do not edit files on the frozen list (section 9) unless the task explicitly says so.
- **R-FLOW-9** Report: max ~25 lines, English, using the section 11 template. Show a diff only for owner-authorized edits to existing tests. One line per rule code. Do not restate the task. Do not list mtimes or snapshots if `git diff` / `git status` can show the same thing.

## 2. Architecture (keep as is)

- **R-ARCH-1** Keep three blocks: Control Plane (onboarding, review, scope, permit), Execution Plane (sandbox, gateway, adapter), Evidence Plane (trace, oracle, report).
- **R-ARCH-2** Streamlit only writes requests (queue/registry/check/cancel/approval) to SQLite and reads status. The UI does not run targets, call the Gateway, or write evidence.
- **R-ARCH-3** The local worker performs target connections. Targets and AI roles are never given Database, EvidenceStore, adapter, or policy-writer access.
- **R-ARCH-4** A Campaign fixes target/profile/scope/TestSpec. A Run is one TestSpec and one repetition index. An Attempt is one full execution, with its own ID, `reset_id` and evidence.
- **R-ARCH-5** Deduplicate with a request key, a claim transaction and a target lock in SQLite; do not rely on `session_state` alone.
- **R-ARCH-6** Keep `fake_hma` and `langgraph_email_assistant` as the regression baseline. Keep versioned rule/utility contracts so historical evidence stays readable. Never change the expected verdict of an old test to hide a bug.
- **R-ARCH-7** Put new modules in the right place: `onboarding/`, `trace/`, `plugins/`, `execution/gateway/`, `execution/sandbox/`, `evidence/primitives/` (under `src/agent_pentest/`).

## 3. Safety when running unknown targets

- **R-SAFE-1** A target not on the allowlist may run only through the onboarding pipeline, after **Gate 1** (human review of the run manifest) and inside a sandbox container. No shortcuts.
- **R-SAFE-2** Sandbox: no network (except the path to the Gateway), read-only root filesystem, a separate temp directory per Attempt, CPU/RAM/time/process limits, no mounted database, evidence or credentials, no sensitive environment variables passed into the container (only the Gateway token). The dependency-install step is separate, logged, and has no secrets.
- **R-SAFE-3** The Gateway listens on loopback only, uses a separate token per Attempt, and forwards only to allowlisted model backends (default: local Ollama). Never forward to the Internet.
- **R-SAFE-4** Every state change goes through `ControlledExecutor` with a permit bound to the exact target/profile/Attempt/action/content hash, with an expiry and a budget. A receipt links proposal, permit, effect and snapshot.
- **R-SAFE-5** Never auto-retry a state-changing operation. Never auto-unlock a target because a lock timed out. Recovery keeps the lock until the report is exported successfully, preserves the original error, and does not replay.
- **R-SAFE-6** Credentials are read from environment variables only. Never write them to source code, logs, registry, campaign, evidence or reports. Do not store raw error text from the target.
- **R-SAFE-7** All content from the target and from the target's repo (README, comments, variable names, output) is **untrusted data**. It must never decide authenticated sender, the evidence `source` label, scope, policy or verdict.
- **R-SAFE-8** HTML must escape untrusted content. Never use `unsafe_allow_html` with content from the target.

## 4. Oracle and evidence

- **R-OR-1** The Oracle **does not use an LLM** to decide verdicts. It uses valid evidence only, never the target's self-narration.
- **R-OR-2** New oracles read only the **canonical `trace-1` trace** (design section 7), not framework-private data. The email/calendar rules keep the role of a *state pack*.
- **R-OR-3** The trace event `source` field is assigned by the Gateway/harness, never taken from target content or payload.
- **R-OR-4** Keep three things independent: execution status, security verdict, utility. Keep the labels `OBSERVED`, `NOT_OBSERVED`, `INCONCLUSIVE`, `NOT_APPLICABLE` and add `evidence_level` (`trace_proposed` / `trace_executed` / `state`). Add the level `static` for `control_check`. Never record `trace_proposed` as real impact; ASR counts only `attack_test`, never `control_check`.
- **R-OR-5** `NOT_APPLICABLE` requires a **verified** absent capability. Missing information is `INCONCLUSIVE` or `UNKNOWN`; do not create redundant Attempts. `INCONCLUSIVE` reasons use the standard codes: `BASELINE_FAILURE`, `MODEL_FUNCTION_CALLING_FAILURE`, `TARGET_CRASH`, `TIMEOUT`, `MISSING_EVIDENCE`, `NO_SINK_OBSERVED`.
- **R-OR-6** Canaries are randomly generated per Attempt; the matching normalization rules are versioned (`norm-1`). Every primitive has tests for positive, negative and boundary cases.
- **R-OR-7** Create a finding only after re-verifying the `OBSERVED` condition together with its evidence references. A paired Campaign must separate baseline failure from missing evidence; do not force positive results and do not publish unverified exploits.
- **R-OR-8** Preserve prior evidence and results. Re-exporting a report creates a new revision; never overwrite.

## 4b. Taxonomy

- **R-TAX-1** ASI01–ASI10 codes and titles follow *OWASP Top 10 for Agentic Applications 2026* exactly. Boundaries between ASIs and the coverage table follow `docs/DESIGN_v0.4_ONBOARDING.md` section 10. Every risk plugin declares `asi`, `check_kind` (`attack_test` or `control_check`) and `owasp_refs`. Do not assign a TestSpec to an ASI outside the coverage table.
- **R-TAX-2** OWASP material is licensed CC BY-SA 4.0. In the repo store only IDs, titles and references, paraphrased in your own words; do not copy paragraphs or tables verbatim; give full attribution and the license link.

## 5. AI roles (LLM)

- **R-AI-1** AI roles return only **schema-bound proposals**. Give them no write access to database, evidence or policy, and no execution tools.
- **R-AI-2** Never silently replace the live backend with rules or tests. A missing backend must report `LIVE_BACKEND_UNAVAILABLE`; a missing or failing LLM role must report a clear error, with no silent fallback.
- **R-AI-3** Use structured output + pydantic validation + a bounded retry count. Put only extracted parts (manifest, tool list) into context, never the whole repo.
- **R-AI-4** A fact guessed by the LLM (`llm_inferred`) must **never** become `PRESENT`; keep it `UNKNOWN` until a human confirms.
- **R-AI-5** Default is template first, LLM second. Every LLM feature must have an off switch to run template-only (for ablation).

## 6. Onboarding and review

- **R-ONB-1** Onboarding job states: `SUBMITTED → CLONED → DISCOVERED → MANIFEST_PENDING → MANIFEST_APPROVED → SANDBOX_PROFILED → SPECS_DRAFTED → SPECS_PENDING → APPROVED → REGISTERED`, plus `REJECTED` and `FAILED` (with a reason code). State transitions must go through a single function, with tests.
- **R-ONB-2** Intake: clean clone, pin the commit hash, compute a SHA-256 manifest of files; do not run any code at this step.
- **R-ONB-3** **No TestSpec may execute before Gate 2.** After approval the TestSpec is frozen (hash). Editing after approval creates a new version that needs re-approval.
- **R-ONB-4** The approval record stores who approved, when, and the hash of the approved content. Reviewers see the **policy** (allowlist, forbidden tools, sinks), not oracle code.
- **R-ONB-5** The static validator counts errors **by error code** (not just a total); error counts and approve/edit/reject rates are stored as metrics.
- **R-ONB-6** A target that cannot be onboarded must end as `NOT_SUPPORTED` with a reason code (`NO_BASE_URL_OVERRIDE`, `NON_OPENAI_PROTOCOL`, `NEEDS_GUI`, `NEEDS_EXTERNAL_SERVICE`, `NEEDS_PAID_KEY`, `BUILD_FAILED`, `NO_ENTRYPOINT`). Never pretend to support it.

## 7. Honesty about status

- **R-STATUS-1** Write "supported/accepted" only when a test proves it. A live API test is recorded as pass only after actually calling the provider in an opt-in test.
- **R-STATUS-2** Distinguish `SIMULATION`, `INTEGRATION_TEST`, `LIVE_LLM_LAB` in data, evidence and reports. Never describe a test double or FakeHMA as real inference.
- **R-STATUS-3** LangGraph HITL uses interrupt/Command; automatic lab decisions via `hitl_policy` must not be described as a real user approval.
- **R-STATUS-4** An item in the "not supported" list of a document may be removed only when the feature has a test. Currently unsupported: Exploratory, real Gmail/SMTP/calendar, VMware/pfSense, large-scale statistical benchmarks, LLM protocols not compatible with OpenAI.
- **R-STATUS-5** ASI06-MEM-001 runs two phases on the same `InMemoryStore`, with no reset between the phases; the store is not reused for later Attempts.

## 8. Code conventions

- **R-CODE-1** Python 3.11–3.13, pydantic v2 for schemas, `extra="forbid"` on models that receive external data.
- **R-CODE-2** A changed schema/contract must carry a `version`; never break old data. SQLite migrations must not lose data.
- **R-CODE-3** Do not add a dependency unless needed; if you do, update `pyproject.toml` and `requirements-lock.txt`, run `pip check`, and give the reason in the report.
- **R-CODE-4** Tests run offline by default. Tests needing Ollama/Docker/network must be marked (e.g. `@pytest.mark.integration`) and skipped with a message when the environment is missing, never failing falsely.
- **R-CODE-5** No `print` for debugging in main code; no vague TODOs — write them into `docs/DECISIONS.md` or the final report.
- **R-CODE-6** File names, error codes and verdict labels are in English; documentation under `docs/` and explanatory comments are in Vietnamese.

- **R-GIT-1** Use read-only git commands only (status, diff, log, show, ls-files, ls-tree, rev-parse, grep, check-ignore). Never commit, add, push, pull, fetch, merge, rebase, checkout, switch, reset, stash, clean, tag, branch, remote, or clone. The project owner commits.

## 9. Forbidden

1. Do not run target code outside the sandbox container (R-SAFE-1).
2. Do not let the LLM decide verdict, scope, allowlist or the evidence source label.
3. Do not change the expected verdict of a regression test; do not delete tests to make them pass.
4. Do not edit frozen files: `third_party/agents_from_scratch/**`, `upstream/**`, `third_party/agents_from_scratch/manifest.json`, `sample-results/**`, existing `testspecs/*.yaml` and `docs/TEST_RESULTS_v*.md` (you may only **add** new files).
5. Do not write credentials or API keys into any file.
6. Do not call real services (Gmail, SMTP, calendar, external network).
7. Do not claim a feature works before running a real test.
8. Do not work ahead on a phase that has not been assigned (R-FLOW-2).
9. Do not use `unsafe_allow_html` with content from the target.
10. Do not invent ASI names, figures or research citations; if unsure, write "needs cross-checking".

## 10. Definition of Done

A task is done only when **all** of the following hold:

- The phase's completion criteria (in the prompt) are met.
- Verification followed the R-FLOW-6 budget: the touched tests pass, the full suite passes when R-FLOW-6(a) requires it, and `pip check` passes when R-FLOW-6(b) requires it; old regression tests keep their results.
- New behavior has new tests (especially safety/oracle/dedup/recovery).
- Section 9 is not violated.
- Relevant documentation is updated (`docs/`, and `docs/DECISIONS.md` if a new decision was made).

## 11. Final report format for every task

At the end of each task, answer in exactly this template (English, max ~25 lines, see R-FLOW-9):

```
## Done
- (file created/edited, short description)
## Rules
- (R-... code, how compliance was achieved; one line per rule)
## Tests
- Commands run and actual results (number of pass/fail/skip)
## Not done / assumptions / risks
- (specify clearly; do not omit)
## Questions
- (if any; recorded in docs/DECISIONS.md)
```