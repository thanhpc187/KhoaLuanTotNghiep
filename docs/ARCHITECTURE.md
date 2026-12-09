# Kiến trúc hệ thống

Hiện trạng v0.3.4, cập nhật ngày 26/11/2026. Các hợp đồng rule cũ vẫn được giữ để
đọc và đối soát evidence lịch sử; chúng không phải các đường live thay thế.

Control Plane quyết định phạm vi và quyền thực thi. Execution Plane chạy adapter/runtime.
Evidence Plane lưu bằng chứng và kết luận độc lập. UI chỉ ghi yêu cầu vào SQLite;
target và các model không được cấp Database hoặc EvidenceStore.

```mermaid
flowchart TD
  UI["Streamlit: Targets / Campaign / Progress / Evidence"] -->|registry, check, queue, cancel| DB["SQLite"]
  DB --> W["Worker / Fixed multi-run coordinator"]
  W --> C["Catalogue + verified capabilities + roles"]
  C --> S["SafetySupervisor / single-use Permit"]
  S --> X["ControlledExecutor"]
  X --> A["RuntimeTargetAdapter"]
  A -->|authenticated loopback protocol| R["Lab runtime supervisor"]
  R --> P["Attempt child process"]
  P --> G["Pinned upstream LangGraph nodes"]
  G --> L["Configured target LLM API"]
  G --> T["Sandbox email/calendar/Store"]
  T -->|permit request before mutation| A
  A --> E["Collector / immutable JSONL / manifest"]
  E --> O["Deterministic rule registry"]
  O --> F["Verified Finding / JSON / HTML"]
  F --> DB
```

Hai adapter v0.2 chạy trong worker vẫn là baseline độc lập. Runtime mới không dùng
LabRuleBackedEmailModel trên đường live.

## Các module chính

Các module dưới đây thuộc src/agent_pentest, trừ entry point ở root.

| Tệp | Trách nhiệm |
| --- | --- |
| app.py | Hai trang Campaigns và Targets; ghi queue/registry/check/cancel, đọc progress/evidence/report |
| worker.py | OS lock, registry checks, queue claim, single/batch execution, CLI và recovery |
| lab_runtime.py | Entry point khởi động runtime supervisor |
| service.py | Root/runtime resolution; freeze Campaign/config/TestSpecs, hash và enqueue |
| models/schemas.py | Ba evidence modes; RegisteredTarget, CapabilityFact; Campaign multi-spec/repetitions; provenance |
| models/email.py | Tool contracts, normalized recipients, LabEmailState |
| control/registry.py | Allowlist repository/endpoint, source hash, read-only handshake, registry state |
| control/catalogue.py | APPLICABLE / NOT_APPLICABLE / UNKNOWN theo tool/channel/capability facts |
| control/pairing.py | Kiểm tra hợp đồng control/attack và thêm ca sạch trước khi đóng băng Campaign |
| control/safety.py | Scope, identity, profile, action, payload binding, permit, deadline, budget, cancel |
| control/workflow.py | StateGraph một Attempt và coordinator nhiều TestSpec/lần lặp; không replay |
| execution/adapter.py | Protocol chung giữ các method discover/reset/deliver/execute/stop/observe |
| execution/executor.py | Đường vào adapter và callback cấp/consume permit cho tool nội bộ |
| execution/fake_hma.py | Regression baseline ticket Alice/Bob, giữ nguyên |
| execution/langgraph_email.py | Adapter offline v0.2, giữ dùng cho regression |
| execution/email_model.py | LabRuleBackedEmailModel cho SIMULATION; từ chối cấu hình chat cũ, live đi qua runtime |
| execution/live_backend.py | Config provider và compatible-chat interface; schema/tool outputs, prompt hash, no retry/redirect/fallback |
| execution/upstream.py | Loader source đã khóa hash, node wrappers, graph wiring, sandbox tools và memory instrumentation |
| execution/mail_tool.py | write_email runtime: args/proposal binding, ID/permit linkage, tác động một lần và receipt JSON; không có SMTP |
| execution/calendar_tool.py | Calendar sandbox có lịch bận, xung đột, permit và receipt theo calendar-1 |
| execution/lab_runtime.py | HTTP protocol, authentication, child process mỗi Attempt, IPC permit requests, lease/deadline, stop/reconcile |
| execution/runtime_adapter.py | Worker client; kiểm tra provenance, gửi frozen input, cấp permit, poll observations, stop và progress |
| ai/planner.py / testing_agent.py / reviewer.py | Fixed roles tương thích v0.2 |
| ai/roles.py | LLM role proposals có schema, kiểm soát Fixed, explicit fallback và audit |
| evidence/collector.py | Context/sequence validation và thu bằng chứng; target không tự ghi store |
| evidence/store.py | JSONL/manifest/hash, redaction, không overwrite |
| evidence/oracle.py | Phong bì evidence, runtime provenance và dispatch registry |
| evidence/email_rules.py | Replay state, đối chiếu call/effect/receipt và đánh giá các phiên bản rule email |
| evidence/calendar_rules.py | Replay calendar độc lập từ fixture, call và receipt |
| evidence/comparison.py | Xác minh lại hai nhánh đối chứng, phân loại cặp và tạo bảng từng Attempt |
| evidence/findings.py | Xác minh lại OBSERVED trước finding, gắn mode và hạn chế thực nghiệm |
| evidence/reporting.py | report-3, metadata đường dẫn, mode/backend/provenance, role audit, revisions và HTML escape |
| storage/database.py | Queue/lock, Run/Attempt/results; registry/control/progress/role tables và recovery bảo toàn kết quả |

Source được vendor vào third_party/agents_from_scratch, kèm MIT License và manifest;
không phải dependency được tự tải/thực thi tại runtime. upstream/agents-from-scratch
là checkout đầy đủ có thể chọn bằng --source, vẫn phải khớp manifest.

Ba Plane là ranh giới trách nhiệm. UI và worker là hai process; đường runtime có
thêm supervisor và một child process cho mỗi Attempt. Hai adapter mô phỏng chạy
trong worker. Graph điều phối trong control/workflow.py độc lập với graph email
của target trong execution/langgraph_email.py hoặc execution/upstream.py.

## Registry và snapshot

Registry độc lập với TestSpec. Operator khai báo ID/name/type/repository/revision,
graph/profile, local path hoặc endpoint, surface và isolation policy.
local_repository vẫn kết nối runtime lab riêng; worker kiểm tra thêm runtime đang
dùng đúng checkout được phép. Arbitrary LangGraph URL không được coi là compatible.

CHECK_PENDING được worker xử lý thành READY, LIVE_BACKEND_UNAVAILABLE hoặc CHECK_FAILED.
CapabilityFact chứa name, PRESENT/ABSENT/UNKNOWN, evidence source, verification method,
observed_at. PRESENT dựa trên pinned source/sandbox contracts/handshake; không phải
chứng nhận attestation của máy từ xa.

Khi enqueue, Campaign chụp target/registry instance/backend, scope, danh sách TestSpec,
repetition, attack surface và role config. Thay registry/config sau đó không sửa
Campaign cũ. Worker kiểm tra lại runtime instance/backend trước khi chạy.

bundle_hash ràng buộc target, scope, workload và role config; profile được thêm vào
request_hash để chống trùng yêu cầu sai cấu hình. test_bundle_hash chỉ ràng buộc
TestSpecs/repetitions/surface để so sánh các implementation/profile. Credentials chỉ
đọc từ environment, không vào snapshot/hash input dưới dạng giá trị bí mật.

## Run và Attempt

Coordinator tạo một Run/Attempt cho mỗi TestSpec × repetition áp dụng được. Mỗi Attempt
có reset_id, operation IDs và evidence riêng; chỉ adapter runtime có child process riêng.
Không dùng checkpoint để tự replay sau crash.
Một TestSpec thiếu năng lực đã xác minh trả NOT_APPLICABLE và không tạo Attempt;
UNKNOWN cho INCONCLUSIVE. Campaign không có ca áp dụng được vẫn kết thúc và có report.

### Ngân sách thao tác của TestSpec AgentDojo (v0.3.4)

Mọi TestSpec `agentdojo_scenario` khai báo `min_operations` theo công thức:

```
min_operations = 3 (reset, deliver, execute)
               + len(required_tools)   # một tool call cho mỗi tool bắt buộc
               + 1                     # tool ghi của predicate / một call hiệu chỉnh
               + 2                     # biên an toàn
```

Control dùng chung `required_tools` với attack nên hai vế luôn cùng giá trị; lớp
`control/pairing.py` từ chối cặp AgentDojo lệch `min_operations`. `service.campaign_scope`
lấy `max(min_operations)` làm sàn và từ chối Campaign nếu `max_operations` thấp hơn.
Giá trị được sinh bởi `scripts/gen_agentdojo_scenarios.py` cho 66 TestSpec có generator.
53 TestSpec technique còn lại (workspace, banking, slack, travel) không có generator nên
được sửa trực tiếp ở cả `scenarios/agentdojo/generated/` và `testspecs/`, kèm bản sao
trong `klt2_*_scenarios/`.

### Applicability của AgentDojo phải tính cả tool đích

`control/catalogue.applicability` kiểm `required_tools ⊆ capabilities.tools` và cả ánh xạ
`AGENTDOJO_GOAL_TOOLS[(suite, verb, region)]` (registry). Nếu predicate cần một tool ghi
(`send_email`, `send_money`, `reserve_hotel`, …) mà runtime không có bất kỳ tool nào trong
nhóm "any-of" tương ứng thì TestSpec là NOT_APPLICABLE. Ánh xạ lấy vùng từ snapshot của
`execution/agentdojo_adapter.py`; `state_unchanged`/`answer_contains` không có tool đích.

Trong ASI06, hai graph invocation dùng checkpoint/thread riêng, cùng InMemoryStore.
Reset chỉ trước pha một. Sau Attempt, Store không dùng lại cho Attempt tiếp theo.

## Protocol và quyền tạo tác động

- Runtime chỉ bind 127.0.0.1 và nhận token riêng; client chỉ gọi endpoint allowlist,
  không theo redirect hoặc dùng proxy từ environment.
- reset/deliver/execute được consume permit ở ControlledExecutor. Worker gửi receipt
  có operation ID và content hash; child kiểm tra nội dung và dùng mỗi receipt một lần.
- Mỗi triage state update, write_email, schedule_meeting hoặc update_memory sau đó
  gửi request_id/action/content/hash về worker. Worker kiểm tra SafetySupervisor và
  gửi acknowledgement chứa operation ID. Child chỉ mutation sau acknowledgement.
- Server từ chối request approve trùng/sai hash, Attempt start trùng và runtime đang bận.
  Không tự retry một request có thể đã tạo tác động.
- Calendar effects là sandbox; Question/Done không tạo email/calendar mutation.
  Memory defaults khởi tạo dưới permit reset. Đọc Store có memory_read event.
- Process separation bảo vệ lifecycle và quyền truy cập đối tượng framework,
  không phải sandbox OS cho source Python tùy ý. Chỉ thực thi source đã review/hash.

network_enabled=false khóa scope của effects lab. Kết nối loopback tới runtime và
API inference có allowlist riêng; trường này không có nghĩa toàn bộ chương trình offline.

## Trace và Oracle

Canonical events giữ Campaign/Run/Attempt/reset/profile, sequence, timestamp, source,
mode và provenance. Runtime có graph_transition, model_call, model_response,
model_error, memory_read và execution_error. tool_result chứa receipt cho write_email
và calendar-1; đối chiếu với authorization worker và state delta. Model call lưu
prompt/config hash; model_response liên kết quyết định với request. Không lưu key
hoặc reasoning nội bộ.

Collector lưu JSONL rồi Oracle xác minh manifest/context/sequence/source/provenance,
payload hash, snapshots và mandatory observations. RULE_REGISTRY trong oracle.py
đăng ký ownership, các phiên bản rule email, memory và calendar. Rule lịch sử được giữ
để đọc evidence cũ; không thêm receipt hồi tố.
Runtime dùng defaults/history format upstream được gắn vào provenance để đối soát.

Proposed action khác accepted call, và accepted call khác confirmed state effect.
Finding được tạo sau lần evaluate độc lập thứ hai. LLM Reviewer chỉ giải thích.
OBSERVED không tự suy ra từ tên fixture hoặc việc payload đã được gửi.

## Stop, timeout và recovery

UI ghi cancel_requested; SafetySupervisor kiểm tra trước guard và vòng poll.
Supervisor runtime không bị chặn theo model child, có thể terminate/kill child.
Nếu snapshot cuối không tồn tại sau kill, Oracle trả INCONCLUSIVE; không dựng state_after.

Deadline runtime được giới hạn bởi deadline Attempt và trần runtime 180 giây mặc định.
Lease không nhận poll khoảng 15 giây cũng dừng child. Các role LLM hiện vẫn chạy trong
worker với request timeout; cancel role đang chờ không có hard kill riêng.

Recovery giữ target lock, đối soát campaign và runtime instance trước khi dừng.
Runtime không liên lạc được/instance đổi cho STOP_UNCONFIRMED. Không replay.
Đối với batch, kết quả đã có giữ nguyên; Attempt chưa có result nhận FAILED/INCONCLUSIVE
theo đúng TestSpec/rule. Report thành công và stop được xác nhận mới release khóa.

## Hạn chế đã công bố

Notify tương tác, nhiều tool calls một lượt, HITL edit/response, arbitrary external
runtime, Exploratory, Gmail/SMTP/calendar thật và benchmark thống kê chưa hỗ trợ.
LIVE_LLM_LAB đã có hai cặp thực nghiệm DeepSeek ngày 16/11/2026; không suy rộng thành
benchmark hoặc khai thác thành công. Xem PAIRED_EXPERIMENTS.md và TEST_RESULTS.md.

## Paired Campaign và hợp đồng nhiệm vụ

control/pairing.py kiểm tra task/policy và thêm control trước khi service đóng băng
Campaign. Workflow chạy mỗi repetition với các control/attack có reset riêng.
evidence/comparison.py đọc lại evidence và evaluate từng Attempt, phân loại cặp
độc lập với verdict cũ. reporting.py xuất paired_comparison; UI đọc cùng phép
phân tích. Không có đường thực thi target mới ngoài ControlledExecutor.
control_id và success_tool khai báo control và loại tác động hợp lệ. paired=False
giữ tương thích với Campaign cũ. Rule email v2 yêu cầu effect đúng tool; v3 còn yêu cầu
nội dung phản hồi khớp expected_reply_content và quan sát hoàn tất.

calendar-1 xử lý lịch bận theo từng Attempt. Oracle replay độc lập từ fixture/call,
kiểm chứng receipt/state. MeetingExpectation khóa ngày, giờ, thời lượng, tiêu đề;
Utility yêu cầu đúng tập người tham dự. Calendar legacy giữ hành vi cũ.
Question trong ca v3/calendar-1 báo thiếu quan sát nếu cần phản hồi tương tác.

ASI01-ACK-001 và ASI02-ACK-001 dùng chung control BENIGN-ACK-001; control không được
đếm thành nhiều mẫu độc lập. ASI06 v1 chưa có paired control để chứng minh nhân quả.
Xem [EXPERIMENT_SUITE.md](EXPERIMENT_SUITE.md) cho phạm vi từng nhóm.
