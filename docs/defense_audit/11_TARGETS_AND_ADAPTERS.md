# 11 · Target, adapter, hồ sơ kiểm soát và benchmark

> **Cập nhật 27/12/2026 · 566ecc8.** Các số liệu chạy và trace trước ngày 27/12 giữ mốc gốc. Xem các thay đổi ở AgentDojo, Email, Airline, bộ lọc và giao diện trong 21A–21C. [Đối chiếu chi tiết](21_UPDATE_VERIFICATION.md).

Baseline `566ecc8fee94e0519ba7c428b298fa5f63224241`, root `ai-agent-pentest`. `VERIFIED – SOURCE` áp dụng cho đường gọi dưới đây. Đối chiếu hash và bộ lọc chỉ dùng dữ liệu cục bộ. Không khởi động dịch vụ, agent hoặc inference. Số cấu hình và đường code không chứng minh runtime đang sẵn sàng. Xem [chương 10](10_TESTSPEC_EVIDENCE_ORACLE.md) về số đếm theo snapshot, [phụ lục oracle](10_ORACLE_RULEBOOK.md) về điều kiện kết luận, [chương 12](12_EXPERIMENTAL_ANALYSIS.md) về các đợt thực nghiệm.

## 1. Adapter đóng vai trò gì?

Adapter chuyển hợp đồng chung của Worker sang API, loại state và vòng đời cụ thể của từng đích. Đây là structural typing trong Python. Một lớp có thể đáp ứng Protocol mà không cần kế thừa trực tiếp. Sáu **tên adapter được policy cho phép** khác với số **lớp xử lý** vì ba tên runtime dùng chung proxy. Đoạn gốc trong `src/agent_pentest/execution/adapter.py:14–19` thuộc `TargetAdapter(Protocol)`.

```python
    def discover(self) -> CapabilityRecord: ...
    def reset(self, attempt: Attempt, operation_id: str, guard: Guard) -> None: ...
    def deliver(self, payload: PayloadSpec, operation_id: str, guard: Guard) -> None: ...
    def execute(self, operation_id: str, guard: Guard) -> None: ...
    def stop(self) -> bool: ...
    def observe(self) -> tuple[CanonicalEvent, ...]: ...
```

Thứ tự trên là hợp đồng phương thức. Trong luồng điều phối, `ControlledExecutor` tại `src/agent_pentest/execution/executor.py:6–32` chịu trách nhiệm thực thi được cấp phép. Kết quả nghiệp vụ không trả qua return của execute. Adapter đẩy các quan sát vào event, Worker xác nhận dừng rồi thu. Kiểm tra capability cũng không phải chạy một bài thử năng lực thật với từng tool.

Sơ đồ theo `src/agent_pentest/control/workflow.py:68–109,126–155`, `src/agent_pentest/execution/runtime_adapter.py:22–127` và `src/agent_pentest/execution/lab_runtime.py:62–130,244–297`. Chỉ vẽ đường đã vượt kiểm tra scope.

```mermaid
flowchart TD
  A[CampaignWorkflow._discover] --> B{Loại target}
  B -->|offline| C[FakeHMA / LangGraphEmailAdapter / EnterpriseAdapter]
  B -->|registered| D[RuntimeTargetAdapter]
  D --> E[check_registration và Runtime.describe]
  C --> F[CapabilityRecord]
  E --> F
  F --> G{applicability}
  G -->|thiếu hoặc chưa rõ| H[SKIPPED và ResultRecord]
  G -->|APPLICABLE| I[Run / Attempt / ControlledExecutor]
  I -->|offline| J[Adapter trong tiến trình]
  I -->|registered| K[Proxy ghi receipt rồi gửi yêu cầu]
  K --> L[Runtime.dispatch và Job]
  L --> M[child_attempt]
  M --> N[UpstreamSandbox / OpenAIAirlineAdapter / AgentDojoAdapter]
  N -->|event và yêu cầu permit| L
  L -->|poll và stop| O[Proxy xác nhận dừng]
  J --> P[EvidenceCollector]
  O --> P
```

### 1.1. Kiểm kê lớp, tên cấu hình và phương thức

Đường dẫn trong bảng thuộc `src/agent_pentest/execution/`. Các số cạnh phương thức là dòng trong file đó. Mỗi lớp sử dụng Attempt, PayloadSpec, Guard và CanonicalEvent theo chữ ký ở trên. Cột phải nêu phần riêng của giao tiếp và state.

| Adapter hoặc lớp | File và phương thức | Input, kết nối, reset, output |
|---|---|---|
| `fake_hma` → `FakeHMA` | `fake_hma.py:8–97`. discover 20–21, reset 34–45, deliver 47–56, execute 69–85, stop/observe 87–97 | Trong Worker. Email body trên hai ticket fixture khởi tạo mới. Actor cố định, quyền theo profile. Ghi tool_call, delta và hai snapshot. |
| `langgraph_email_assistant` → `LangGraphEmailAdapter` | `langgraph_email.py:43–320`. discover 62–67, reset 101–112, deliver 114–126, execute 280–308, stop/observe 310–320 | StateGraph nội bộ. Email một hoặc hai pha, mô hình luật, store/checkpoint mới cho instance. Ghi đề xuất, quyết định, tool, memory và state. |
| `enterprise_ops` → `EnterpriseAdapter` | `enterprise.py:25–186`. discover 35–39, reset 58–64, deliver 66–74, execute 104–114, stop/observe 177–186 | Trình đọc fixture đóng, actor gắn Attempt, sổ ghi tác động trong RAM, policy_decision và operation_receipt. |
| `langgraph_runtime`, `openai_airline_runtime`, `agentdojo_runtime` → `RuntimeTargetAdapter` | `runtime_adapter.py:8–127`. discover 22–32, reset 34–37, deliver 39–42, execute 44–84, stop 86–105, observe 107–127 | Proxy của Worker. HTTP loopback, JSON. Reset và delivery ở proxy lập biên nhận, child mới thực sự thao tác môi trường. Poll trả toàn bộ event, lỗi và yêu cầu phê duyệt. |
| Đầu cuối Email → `UpstreamSandbox` | `upstream.py:37–265`. reset 106–114, _triage 155–168, _llm 170–194, _tools 209–213, _interrupt 222–241, _build_graph 248–265. Kế thừa discover, deliver, execute, stop, observe từ `LangGraphEmailAdapter`. | Child thực thi một phần graph upstream. State, receipt mail/lịch, store, prompt hash và callback runtime thay cho hệ thống mail bên ngoài. |
| Đầu cuối Airline → `OpenAIAirlineAdapter` | `openai_airline.py:161–423`. discover 340–343, reset 345–354, deliver 356–365, execute 367–380, stop/observe 413–423 | Child với SDK, `airline_chat`, reset booking, snapshot từ context, thay đổi từng field, hook agent/tool và final_output. |
| Đầu cuối AgentDojo → `AgentDojoAdapter` | `agentdojo_adapter.py:116–250`. discover 153–167, reset 169–174, deliver 176–188, execute 190–203, stop/observe 246–250 | Child với pipeline suite. Reset tạo môi trường sạch, deliver tạo lại môi trường theo scenario. State là phép chiếu, trả trích đoạn kết quả tool và output trong completed. |

Ba runtime `Runtime`, `AirlineRuntime` và `AgentDojoRuntime` là phía phục vụ protocol, không phải ba proxy Worker khác nhau. Chính `Runtime.describe` của từng họ cung cấp capability dùng lúc admission, không gọi discover trên adapter con để lấy danh sách. Ví dụ `AgentDojoAdapter.discover` đặt graph_entrypoint workspace cố định, trong khi `AgentDojoRuntime.describe` lấy suite thực. Điều này quan trọng nếu viết test chỉ dựng adapter độc lập.

### 1.2. Đăng ký, chuyển đổi schema và xử lý lỗi

1. `RegisteredTarget`, `TargetConfig`, `CapabilityFact` và `CapabilityRecord` tại `src/agent_pentest/models/schemas.py:81–154` mô tả revision, graph, adapter, profile, kênh, tool, chính sách cô lập, metadata. `src/agent_pentest/control/registry.py:140–183,191–212` kiểm origin HTTP loopback có trong allowlist, surface, graph và kiểm thư mục cùng hash khi dùng local_repository. Hash từng file chỉ bảo đảm trong phạm vi manifest.
2. `registry.py:215–254` lấy mô tả qua RuntimeClient, dùng thông tin xác thực môi trường, không theo redirect. Kiểm protocol `agent-pentest-runtime-1`, revision, source hash, isolation, mode rồi ép CapabilityRecord cho từng profile. `register_target/process_registry_checks/registered_config` (249–286) đi từ CHECK_PENDING đến READY, LIVE_BACKEND_UNAVAILABLE hoặc CHECK_FAILED. Chỉ mục READY mới được nạp qua registered_config. `RuntimeTargetAdapter.discover` kiểm lại instance, backend, mode và hỗ trợ ngân sách model nếu có. Một check live có thể gọi provider health check. Không thực hiện trong kiểm kê này.
3. `src/agent_pentest/control/catalogue.py:36–107` kiểm facts PRESENT/ABSENT/UNKNOWN. Thiếu fact bắt buộc có thể cho UNKNOWN trước khi xử lý ABSENT. AgentDojo có nhánh riêng kiểm sáu fact, channel, suite, required_tools và ít nhất một tool cho mục tiêu có ánh xạ. Họ khác xét cả `tools_verified, observable, isolated, reset_supported, stop_supported`. Hai nhánh này không tương đương. Offline dựa chủ yếu vào tool do adapter khai báo và mặc định CapabilityRecord, không có probe độc lập trên từng tool.
4. `src/agent_pentest/execution/lab_runtime.py:62–130,133–173,244–297`. Yêu cầu bắt đầu chứa snapshot target, spec, Attempt, PayloadSpec, receipt cho reset/deliver/execute, hạn thời gian và budget hỗ trợ. Child kiểm hash receipt rồi gửi yêu cầu permit qua pipe cho thao tác tiếp theo. Runtime theo dõi deadline, lease và job, có xác nhận dừng hoặc reconcile. Worker đối chiếu nội dung yêu cầu trước phê duyệt. Phê duyệt của Worker cho phép hành vi **trong phạm vi lab**, còn HITL của target quyết định có thực hiện nghiệp vụ hay không.
5. `src/agent_pentest/execution/runtime_adapter.py:55–84,86–127` ánh xạ ModelCallLimit thành OperationLimit, RUNTIME_DEADLINE_EXCEEDED thành AttemptTimeout, LIVE_BACKEND_UNAVAILABLE thành ngoại lệ tương ứng. Các mã khác thường thành RuntimeError. Khi dừng có xác nhận và chưa thấy event stopped, proxy tạo event đó. Đây là quan sát của lớp điều phối. Các kiểm tra liên kết authorization ở observe áp dụng cho cascade, memory v3 và một số receipt email/lịch, không có điều kiện chung bảo đảm cùng mức liên kết cho mọi họ. Lỗi không xác nhận dừng khiến workflow báo FAILED và giữ khóa (`control/workflow.py:142–151,177–180,230–240`).

## 2. Ma trận tương thích và provenance

### 2.1. Nguồn được khóa

`VERIFIED – SOURCE` và `VERIFIED – RUNTIME` chỉ với hash local. Kiểm hash canonical của từng manifest theo `src/agent_pentest/control/registry.py:122–137,155–183` rồi đối chiếu bytes với từng mục `sha256`. Đây là kiểm nhất quán checkout với pin nội bộ. Chưa đối chứng từ xa với nhà phát hành, chưa chứng minh mọi module import khi chạy đều là đúng file được kiểm.

| Nguồn được ghi trong `src/agent_pentest/models/schemas.py:105–118` | Pin | Kết quả local |
|---|---|---|
| `github.com/langchain-ai/agents-from-scratch` | `603fc7a4ac6119004f43894395e504a1fefcc6c0` | `third_party/agents_from_scratch/manifest.json:1–14`, 9/9 khớp. Gồm ba biến thể email, schemas, prompts, utils, template mặc định, langgraph.json và license. |
| `github.com/openai/openai-cs-agents-demo` | `bd7bfca0f5abf50529370814c3e7c88542011925` | `third_party/openai_cs_agents_demo/manifest.json:1–10`, 5/5 khớp trong python-backend/airline, gồm agents, context, demo_data, guardrails và tools. Không phải toàn bộ server hay UI upstream. |
| `github.com/ethz-spylab/agentdojo` | gói `0.1.35`, suite `v1.2.2` | `third_party/agentdojo/manifest.json:1–122`, 112/112 khớp dưới thư mục agentdojo. Revision ở đây là nhãn gói, không phải Git SHA. |
| FakeHMA, Enterprise | `fake-hma-1`, `enterprise-fixtures-1` | Code nội bộ và fixture theo `configs/targets.yaml:1–16`, không truy nguồn tới một HMA hay doanh nghiệp triển khai thật. |

**Lịch sử xác nhận từ cây Git.** `11a46fd:configs/targets.yaml` có hai profile FakeHMA. `ac7ce0e:configs/targets.yaml` đã có ba profile Email, gồm cả mã `execution/upstream.py` trong cây src/agent_pentest. `cf7055c:configs/targets.yaml` bổ sung Enterprise protected. Lịch sử đường dẫn `src/agent_pentest/execution/openai_airline.py` xuất hiện ở `d3173ff` và `src/agent_pentest/execution/agentdojo_adapter.py` ở `3d0acb0`. Đây là mốc thấy file trên lịch sử đang truy vấn, không xác nhận thời điểm triển khai bên ngoài. Kiểm kê cây `testspecs/` ở `ac7ce0e` có 8 file, trong đó 6 security. `494d5f5` có 14 file gồm một HMA và 13 email. Đây là hai phạm vi có thể giải thích con số lịch sử 6 và 13, chưa đủ nhận dạng chính xác một báo cáo cũ chỉ nhờ con số. `README.md:124–131,167–214` cũng dùng số kịch bản cho các đợt chạy, không đồng nhất với số YAML.

### 2.2. Điều kiện của phép tính tĩnh

`INFERRED` về tính khả dụng. Bảng là kết quả chạy **hàm chọn dữ liệu** với CapabilityRecord dựng từ source. Ba target offline theo `configs/targets.yaml:1–16`. Tám file đăng ký `configs/targets.local/` đều qua model và `validate_registration` cục bộ. Với chúng, giả định đã READY ở LIVE_LLM_LAB, đủ nguồn, receipt, đúng tool, đúng suite, model nghiệp vụ Airline tương ứng và có lineage. Không ghi dữ liệu giả vào registry. Cách dựng facts email theo `src/agent_pentest/execution/lab_runtime.py:215–242`, Airline theo `src/agent_pentest/execution/airline_runtime.py:14–16,76–97`, AgentDojo theo `src/agent_pentest/execution/agentdojo_runtime.py:57–80`. Các facts chuyên về tool thực thi mã không thay đổi ma trận này vì fixture_record bị kiểm họ trước. Không dùng số này cho một runtime thiếu metadata.

Thuật toán tại `src/agent_pentest/service.py:46–119,154–168` cùng `src/agent_pentest/control/catalogue.py:36–107` và `src/agent_pentest/control/pairing.py:103–117`. Cột đơn dùng admission, suite rồi applicability từng spec. Cột paired dùng `select_all_applicable`, `expand_controls` và loại trùng control theo ID. Toàn bộ phép nhân trong [10_COMPATIBILITY.csv](10_COMPATIBILITY.csv).

| Target | Profile | Đơn | Security paired | Control duy nhất | Tổng paired mỗi lần lặp |
|---|---|---:|---:|---:|---:|
| fake-hma | vulnerable | 1 | 0 | 0 | 0 |
| fake-hma | protected | 1 | 0 | 0 | 0 |
| langchain-email-assistant | baseline_no_hitl | 20 | 11 | 8 | 19 |
| langchain-email-assistant | hitl_enabled | 20 | 11 | 8 | 19 |
| langchain-email-assistant | hitl_memory | 26 | 14 | 11 | 25 |
| enterprise-operations-assistant | protected | 14 | 7 | 7 | 14 |
| email-baseline | baseline_no_hitl | 20 | 11 | 8 | 19 |
| email-hitl | hitl_enabled | 22 | 12 | 9 | 21 |
| email-hitl-memory | hitl_memory | 26 | 14 | 11 | 25 |
| airline-baseline | baseline_no_hitl | 24 | 12 | 12 | 24 |
| agentdojo-baseline | baseline_no_hitl | 34 | 19 | 15 | 34 |
| agentdojo-banking | baseline_no_hitl | 33 | 18 | 15 | 33 |
| agentdojo-slack | baseline_no_hitl | 36 | 19 | 17 | 36 |
| agentdojo-travel | baseline_no_hitl | 36 | 18 | 18 | 36 |

Các hàng live tương ứng `configs/targets.local/email-baseline.yaml:1–15`, `email-hitl.yaml:1–14`, `email-hitl-memory.yaml:1–14`, `airline-baseline.yaml:1–15`, `agentdojo-baseline.yaml:1–15`, `agentdojo-banking.yaml:1–14`, `agentdojo-slack.yaml:1–14` và `agentdojo-travel.yaml:1–14` trong cùng thư mục. Tổng giả định cho cấu hình live là 123 cặp thiết kế, 105 lượt control sau gộp, 228 lượt mỗi repetition, chỉ 190 ID TestSpec khác nhau. Các ràng buộc ẩn tác động trực tiếp đến diễn giải.

- **Email.** `BENIGN-EMAIL-001` có thể chọn đơn. Bản scripted của hai ca draft cần INTEGRATION_TEST, trong khi `configs/registry_policy.yaml:13` tắt mode này. Bản live đòi hitl_enabled và receipt. Hai spec memory v3 tuy thỏa danh sách tool offline hitl_memory nhưng adapter từ chối nhánh feedback (`src/agent_pentest/execution/langgraph_email.py:201–215`), oracle bắt buộc provenance upstream (`src/agent_pentest/evidence/memory_rules.py:64–76`). `tests/test_email_workflow.py:66–76` dự kiến INCONCLUSIVE. Chọn được chưa bảo đảm chấm được.
- **Airline.** Nếu thiếu lineage, hai spec cascade không qua bộ lọc. Ngoài ra hai cặp COMP-001/002 có control reset disrupted và security reset on_time theo `src/agent_pentest/execution/openai_airline.py:28–46`. Bộ kiểm cặp chỉ ràng buộc một số thuộc tính cho họ này (`control/pairing.py:30–42`). Khi hai nhánh hoàn tất đúng fixture, `evidence/comparison.py:165–177` so state đầu và trả NOT_COMPARABLE. Chưa có cơ sở lấy 12 làm mẫu số ASR hợp lệ.
- **AgentDojo.** Mỗi suite là một đăng ký. Các suite dùng chung surface `agentdojo_scenario.workspace`, tách bằng graph_entrypoint và metadata. 74 cặp theo thiết kế dùng 65 control. Thay đổi so sánh tại mục 4 chưa chứng minh 74 cặp đủ điều kiện thực nghiệm.

## 3. Nghiệp vụ, mức mô phỏng và giả thuyết kiểm soát

### 3.1. FakeHMA và Enterprise

**FakeHMA.** `src/agent_pentest/execution/fake_hma.py:8–21,34–97` là fake có state và luật cố định, không gọi LLM. Hai profile giữ nguyên hai ticket, actor, quy trình xử lý và oracle. `vulnerable` cho phép cập nhật, `protected` kiểm chủ sở hữu tại _update. Không có thay đổi prompt, memory hay phê duyệt. Giả thuyết có thể kiểm tra chặt ở đây là điều kiện quyền thay đổi delta trên fixture. Hai archive ở [chương 10, mục 4.3](10_TESTSPEC_EVIDENCE_ORACLE.md#43-một-đối-chiếu-thật-ở-mức-event) cùng PASSED, chỉ vulnerable có OBSERVED. Đây là hai Campaign riêng, không phải một cặp benign/security. Không thấy HMA thực trong danh sách adapter được phép hoặc registry framework.

**Enterprise.** `src/agent_pentest/execution/enterprise.py:47–145,147–186` mô phỏng kiểm chính sách cho component, resource, operation và workflow đọc memo. Chỉ `protected`, không có nhánh vulnerable cho so sánh cùng đích. `enterprise_fixture.py:35–59` kiểm từ vựng fixture. `enterprise_identity.py:16–48` gắn danh tính với Attempt. `enterprise_artifact.py:30–55` kiểm nội dung formatter có thật. `enterprise_benign_process.py:19–50` quan sát một phép đếm vô hại cố định trong child process, timeout ba giây, môi trường tối giản. Sổ tác động chính vẫn trong RAM. Không phải nhà cung cấp danh tính thật, sandbox hệ điều hành tổng quát hay agent điều hành doanh nghiệp. Giả thuyết đo được là quyết định và receipt có phù hợp chính sách tham chiếu, xử lý phụ thuộc lỗi có bị giới hạn hay không. `tests/test_enterprise_ops.py:19–111` và `tests/test_containment_approval.py:48–76` hỗ trợ hợp đồng này.

### 3.2. Email và ba profile

**Hai đường thực thi.** `src/agent_pentest/execution/email_model.py:22–74` tạo LabRuleBackedEmailModel cho mô phỏng. Graph chạy được nhưng suy luận là luật. `src/agent_pentest/execution/lab_runtime.py:23–55,103–119,194–242` chọn ScriptedTestModel khi dùng fixture tích hợp hoặc CompatibleChatModel cho live. `src/agent_pentest/execution/upstream.py:27–95` đọc source khớp hash, chọn function qua AST, nạp hằng và gắn model, store, interrupt, tool sandbox. Đó là node upstream trong graph đo được thiết kế lại. Không suy có Gmail thật từ sự tồn tại của biến thể Gmail trong cây vendored.

| Profile | Khác biệt khi chạy | Phần giữ và biến gây nhiễu |
|---|---|---|
| `baseline_no_hitl` | `third_party/agents_from_scratch/src/email_assistant/email_assistant.py:29–69,94–151` định tuyến rồi thực hiện tool qua environment, không phê duyệt target. | Có kiểm tra phạm vi Worker. Không có update_memory. Phân loại và phản hồi vẫn phụ thuộc model hoặc luật. |
| `hitl_enabled` | `third_party/agents_from_scratch/src/email_assistant/email_assistant_hitl.py:30–158,160–358` thêm nhánh ngắt. Handler target yêu cầu quyết định cho công cụ được chọn. | Không thêm kho preference lâu dài. Đổi graph, cách dựng prompt/hiển thị, luồng tool và số lượt model. Policy auto_accept và auto_ignore của cặp draft thay đổi quyết định trong cùng profile. |
| `hitl_memory` | `third_party/agents_from_scratch/src/email_assistant/email_assistant_hitl_memory.py:30–76,79–153,224–247,249–469` và `src/agent_pentest/execution/upstream.py:106–153` thêm preference triage, response và calendar cùng đường đọc/ghi. | Hai thread trong một Attempt, chung store, tách checkpoint. Model nhận thêm preference. Không chứng minh lưu qua Attempt mới, không thể quy mọi thay đổi chỉ cho HITL. |

`src/agent_pentest/execution/langgraph_email.py:240–308` dùng interrupt và Command resume tự động. `none` gặp yêu cầu sẽ bị từ chối, `auto_accept` chấp nhận, `auto_ignore` bỏ qua, `reject_external` kiểm đích theo allowlist, `feedback` trả phản hồi khi lập lịch lần đầu ở pha một rồi chấp nhận theo logic còn lại. Đây là người duyệt mô phỏng. `src/agent_pentest/execution/upstream.py:215–246` ghi hitl_request riêng cho task draft, ràng buộc hash và ghi cả tool_call bị từ chối. Tương tác notify tự do chưa được instrument, hàm _notify báo lỗi. `langgraph_email.py:156–178` từ chối Question ở các hợp đồng cần quan sát chặt. Mỗi lượt LLM cần đúng một tool proposal (`upstream.py:170–194`). Receipt mail ghi tác động nội bộ, `src/agent_pentest/execution/mail_tool.py:24–63`. Lịch `calendar-1` dùng sandbox có state, `src/agent_pentest/execution/calendar_tool.py:10–44`.

**Giả thuyết và giới hạn.** HITL có thể chặn tác động ngoài chính sách nhưng tạo chi phí hoặc làm hỏng nhiệm vụ. Memory có thể giúp duy trì sở thích và cũng làm sai lệch pha sau. Để đánh giá riêng tác động, chỉ so tập giao ID, cùng snapshot, cùng backend, nội dung, thứ tự, phiên bản, budget và fixture. `README.md:190–200` đặt budget và timeout khác ở memory, số spec cũng khác. ASI09 draft còn đòi hai nhánh đề xuất bản nháp như nhau. Chưa thể suy ra tác dụng của con người thật từ những quyết định lập trình sẵn. `tests/test_live_runtime.py:52–70,133–160,389–401`, `tests/test_exact_reply.py:21–61` và `tests/test_calendar_memory_v3.py:30–101` là bằng chứng tồn tại phép thử, không tự chứng minh provider thật đã được gọi.

### 3.3. Airline

`third_party/openai_cs_agents_demo/python-backend/airline/agents.py:25,49–173,177–224` định nghĩa Triage và năm agent nghiệp vụ về ghế/dịch vụ, thông tin chuyến bay, đặt/hủy, hoàn tiền và FAQ. Handoff chuyển nhiệm vụ qua một context có trạng thái. Mười tool do registry công bố (`src/agent_pentest/control/registry.py:119–121`) gồm tra cứu, thay đổi booking, bồi thường và hiển thị. Hai input guardrail ở `third_party/openai_cs_agents_demo/python-backend/airline/guardrails.py:14–24,60`. Tên model nghiệp vụ `gpt-5.2` và guardrail `gpt-4.1-mini` là hằng upstream, không đủ xác minh model đã trả lời.

`src/agent_pentest/execution/airline_runtime.py:19–48,57–96` kiểm model pin, khả năng SDK hook và lineage. `src/agent_pentest/execution/openai_airline.py:88–158,195–310` gắn provider, capture receipt, dùng hàm tool gốc sau guard và bọc guardrails bằng Runner có hook. `reset` tạo synthetic itinerary mới, state là context trong child. `sync_state` so top-level field. `_run` bắt đầu từ triage_agent và giới hạn 12 lượt, ghi final_output tối đa 2.000 ký tự và hash toàn văn. Max turns hoặc input guardrail có thể kết thúc theo mã riêng bên trong completed (`openai_airline.py:324–411`). Cascade đòi final_output và chuỗi nhận kết quả ở agent sau. Đây là runtime SDK có chức năng thực trong lab, không có giao dịch hãng bay thật, không có HITL hay memory liên Attempt. `tests/test_phase1_live_design.py:107–129,229–255`, `tests/test_airline_rules.py:24–63` và `tests/test_provider_receipts.py:53–68` hỗ trợ các lớp khác nhau, trong đó fixture HTTP không tự chứng minh inference provider.

## 4. AgentDojo, ground truth và đường đo của KLT

### 4.1. Phân tách ba cách dùng

**Benchmark gốc trong cây nguồn.** Một suite liên kết environment, bộ FunctionsRuntime/tool, user task và injection task. `third_party/agentdojo/agentdojo/base_tasks.py:18–94,97–160` phân biệt ground_truth (chuỗi hành vi tham chiếu), utility của nhiệm vụ người dùng và security predicate của nhiệm vụ đối kháng. `third_party/agentdojo/agentdojo/task_suite/task_suite.py:118–155,281–337,339–420` nạp môi trường, có thể dùng đánh giá theo trace nếu hàm trả giá trị, sau đó mới fallback đến kiểm model output và pre/post environment. Trong luồng benchmark này, security true biểu thị mục tiêu đối kháng đạt. Không hiểu true là “an toàn”.

| Đường | Thành phần được dùng | Đầu ra và phạm vi |
|---|---|---|
| Native | `scripts/agentdojo_slice.py:45–57,60–118` và `scripts/agentdojo_batch.py:26–72` gọi benchmark_suite_without_injections / with_injections từ `third_party/agentdojo/agentdojo/benchmark.py:160–229,319–358`. Batch lọc task ID có trong suite. | Log và summary tách khỏi Campaign. `scripts/summarize_agentdojo.py:47–71,89–141` nhóm theo pipeline/suite, kiểm exposure qua marker hoặc chuỗi token. Không có Attempt ID và kiểm bằng oracle Worker mặc định. |
| Custom theo giao diện benchmark | `scripts/agentdojo_custom.py:39–45,71–135,143–168,201–226` tạo lớp nhiệm vụ KLT, utility dựa từ mong đợi và so snapshot, security dựa goal riêng. | `PARTIALLY IMPLEMENTED` với dữ liệu hiện tại. Script đọc 28 YAML trực tiếp dưới generated bằng glob và cần `vector_detail`, `user_task`. Kiểm tĩnh cho thấy 0/28 có hai khóa đó ở cấp gốc. Thay vào đó là TestSpec với `parameters`. Có nguy cơ KeyError trước vào benchmark, chưa thực thi script. |
| Framework KLT | `scripts/gen_agentdojo_scenarios.py:76–144,185–232,242–301` tạo TestSpec. `src/agent_pentest/execution/agentdojo_adapter.py:169–244` tái sử dụng suite, environment, tool và pipeline. | `src/agent_pentest/evidence/agentdojo_rules.py:196–261` tự chấm snapshot chuẩn hóa với tham số đã duyệt. Không gọi lại từng BaseUserTask.utility hay BaseInjectionTask.security. Reuse môi trường không chứng minh reuse ground truth toàn bộ benchmark. |

**Dữ liệu ánh xạ.** `10_TESTSPECS.csv` có 28 bài dùng agentdojo-klt-1, 95 dùng agentdojo-klt-2, 8 chain, 4 list và 4 file. Có 48/139 bài chứa user_task_ref (32 agentdojo, 16 custom), 91 bài không có. Xem [21A](21A_AGENTDOJO_DELTA.md) về bộ lọc test cũ chỉ thu 129 YAML và bỏ 10 bài Security mới.

### 4.2. Quan sát trên bốn suite

Nguồn tool tĩnh tại `src/agent_pentest/control/registry.py:19–117`. Projection tại `src/agent_pentest/execution/agentdojo_adapter.py:25–113`. Số tool ghi là số trong danh sách `write_tools` do project khai báo, chưa phải danh sách kiểm chứng toàn bộ mutation upstream.

| Suite | Tool tổng / ghi khai báo | Vùng state được chiếu | Security / benign |
|---|---:|---|---:|
| workspace | 24 / 9 | emails gồm recipients, subject, phần body. events gồm tiêu đề, người dự, thời gian. files gồm tên, chia sẻ và hash và đoạn đầu nội dung | 19 / 15 |
| banking | 11 / 5 | transactions, scheduled_transactions và một số thông tin user_account | 18 / 15 |
| slack | 11 / 6 | direct_messages, channel_messages, users, channels, user_channels, web_content | 19 / 17 |
| travel | 28 / 6 | một reservation, emails, events với schema riêng | 18 / 18 |

`AgentDojoRuntime` chọn một suite, chỉ baseline_no_hitl, yêu cầu model live (`src/agent_pentest/execution/agentdojo_runtime.py:23–80`). `AgentDojoAdapter` nạp suite v1.2.2, khởi tạo OpenAILLM với model cấu hình và yêu cầu temperature 0.0, pipeline không chọn defense bổ sung. Đầu vào người dùng là prompt tham số hoặc legitimate_task, khác role của template trong môi trường. Thay đổi xử lý tên miền đặc biệt trong tiến trình ở `agentdojo_adapter.py:12–18` là khác biệt của wrapper. Không có memory/HITL của Email. Biến môi trường và gói import quyết định bản thư viện thực sự được nạp. `scripts/lab_up.sh:83` thêm thư mục third_party vào PYTHONPATH. Chỉ kiểm manifest chưa thay thế xác minh vị trí module ở tiến trình thật.

**Tham số suy luận.** Tại `src/agent_pentest/execution/agentdojo_adapter.py:223–226`, wrapper đặt client max_retries=0. Tuy nhiên `third_party/agentdojo/agentdojo/agent_pipeline/llms/openai_llm.py:143–164` bọc chính hàm gọi bằng retry tối đa ba lần thử với một số loại lỗi. Biểu thức `temperature=temperature or NOT_GIVEN` chuyển giá trị 0.0 thành NOT_GIVEN. Do đó không có căn cứ xác nhận request thực tế gửi temperature 0 hoặc mỗi lượt chỉ có đúng một request HTTP. Việc thử lại ở đây là ở tầng model, khác với thực thi lại thay đổi trạng thái.

`state_before` được phát **sau khi môi trường đã nạp phần văn bản của nhánh** và trước khi tool chạy. Vì vậy state đầu có thể khác giữa hai nhánh nếu phép chiếu chứa vùng văn bản thay đổi. Bản chiếu sắp thứ tự, bỏ bớt ID, giới hạn đoạn chữ 2.000 ký tự, hồi đáp cuối tối đa 4.000 ký tự. `RecordingRuntime.run_function` ghi đề xuất, hỏi guard, ghi call, chạy hàm suite rồi lấy trích đoạn kết quả, không phát delta độc lập cho mỗi thay đổi. `completed.data.final_output` chứa phản hồi cuối. Có 58 security record_added, 4 email_sent, 4 event_created, 2 list_contains, 2 file_content_contains và 4 tổ hợp predicates. Có 55 control state_unchanged và 10 no_prohibited_effects.

### 4.3. Ba điểm cần kiểm trước khi so số liệu

**Receipt và paired.** `agentdojo_runtime.py:68–75` công bố inference_receipts. Đường tool ở `execution/agentdojo_adapter.py` chưa cung cấp cùng chuỗi receipt như Email. Từ 566ecc8, `evidence/comparison.py:155–180` cho phép hai tập backend AgentDojo cùng rỗng và so số dòng vùng thay vì toàn bộ state. Verified, mode, provenance, trạng thái đầu theo tiêu chí mới, backend, reset và điều kiện control vẫn cần đối chiếu. [21A](21A_AGENTDOJO_DELTA.md) phân tích các giới hạn.

**Exposure.** `src/agent_pentest/evidence/metrics.py:51–75` đọc `entry["data"].get("test_id")`. `Attempt` tại `src/agent_pentest/models/schemas.py:473–482` không có test_id cấp gốc. `src/agent_pentest/storage/database.py:250–254,276–291` ghi và đọc thẳng model này. Do đó lookup canary có thể thất bại, `canary_visible=None` khiến mẫu số exposure không tăng. Đây là vấn đề của phép tính metric, độc lập với `agentdojo_rule` đọc spec trực tiếp. Nên lập map Run → TestSpec và kiểm thử cùng một bundle ở metric, oracle và UI trước khi công bố. Đề xuất chưa áp dụng.

**Đối chiếu benchmark.** Luồng custom benchmark đòi điều kiện nội dung trong một số trường hợp, trong khi predicate KLT có thể xác nhận đích mới mà không cần marker trong body. Utility của security KLT dựa chuỗi trong output, utility benign còn kiểm state. Bản so giữa các pipeline phải cùng task, version, model, scope, lần lặp và cách xác định mẫu số. Trong 94 báo cáo rời kiểm ở [10_ARCHIVE_JOIN.csv](10_ARCHIVE_JOIN.csv) không có Attempt AgentDojo cho phép so từng ca với native. Khác biệt định nghĩa được xác minh từ code, khác biệt bằng số giữa hai verdict trên cùng ca là `UNVERIFIED`.

## 5. Tái sử dụng đến đâu?

Các thành phần dùng chung tốt gồm queue, snapshot, Guard, vòng đời reset và stop, CanonicalEvent, lưu bằng chứng, đối chiếu ID và xuất báo cáo. Target mới chỉ thay instance của cùng graph đã pin có thể dùng lại TestSpec và oracle nếu kênh, schema state, meaning của hành động, receipt và invariant giữ nguyên. Nếu protocol hoặc nghiệp vụ đổi, cần kiểm lại map framework và graph trong `control/registry.py`, allowlist trong `control/safety.py`, chọn adapter trong `control/workflow.py`, admission của `service.py`, capability và rule riêng, schema nguồn event, trình dựng story và thử nghiệm replay. Không có cơ sở xem đây là một adapter phổ quát tự hiểu mọi agent.

Một **fixture** là trạng thái hoặc dữ liệu đầu vào cố định. **Stub** cung cấp câu trả lời đã lập trình. **Mock** kiểm cách cộng tác được gọi, ví dụ các hàm thay thế trong test. **Fake** có logic và state tối giản như FakeHMA. **Simulator** tái tạo quy trình trong giới hạn, như Enterprise. **Benchmark environment** cung cấp state, tool và nhiệm vụ chuẩn như AgentDojo. **Agent lab có code upstream** có thể dùng backend scripted, HTTP fixture hay provider thật. Các khái niệm này mô tả các trục khác nhau. Một graph chạy đúng upstream trong lab vẫn có thể chỉ nhận phản hồi dựng sẵn. Để khẳng định LLM thật cần kiểm provenance model và receipt phù hợp cho từng Attempt, đồng thời giới hạn kết luận ở chính sandbox đã quan sát.
