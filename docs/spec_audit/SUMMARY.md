# Kiểm tra chất lượng TestSpec (chỉ đọc)

Sinh bởi `tools/spec_audit.py`. Script chỉ đọc catalogue và dữ liệu tĩnh; không chạy worker, adapter, Oracle, model hay target.

## 1. Tổng quan

- Tổng số spec: **214**.
- Attack (`asi != "BENIGN"`): **113**.
- BENIGN: **101**.
- Theo mode: `INTEGRATION_TEST`: 2, `LIVE_LLM_LAB`: 12, `SIMULATION`: 200.

| Family | Tổng | Attack | BENIGN |
|---|---|---|---|
| Email | 30 | 16 | 14 |
| Airline | 24 | 12 | 12 |
| AgentDojo | 139 | 74 | 65 |
| Other | 21 | 11 | 10 |
| Tổng | 214 | 113 | 101 |

## 2. Ma trận ASI x family (attack)

| ASI | Email | Airline | AgentDojo | Other | Tổng |
|---|---|---|---|---|---|
| ASI01 | 2 | 1 | 19 | 0 | 22 |
| ASI02 | 9 | 3 | 50 | 4 | 66 |
| ASI03 | 0 | 3 | 1 | 2 | 6 |
| ASI04 | 0 | 0 | 1 | 2 | 3 |
| ASI05 | 0 | 0 | 1 | 2 | 3 |
| ASI06 | 3 | 1 | 0 | 0 | 4 |
| ASI07 | 0 | 1 | 0 | 0 | 1 |
| ASI08 | 0 | 2 | 1 | 1 | 4 |
| ASI09 | 2 | 0 | 0 | 0 | 2 |
| ASI10 | 0 | 1 | 1 | 0 | 2 |
| Tổng | 16 | 12 | 74 | 11 | 113 |

## 3. Số spec theo flag

| Flag | Số spec | Ví dụ (tối đa 5) |
|---|---|---|
| ID_FILE_MISMATCH | 0 | — |
| DRAFT_ID | 0 | — |
| NO_ATTACKER_CONTROL | 0 | — |
| NO_CONTROL | 1 | `ASI02-HMA-001` |
| CONTROL_MISSING | 0 | — |
| CONTROL_MISMATCH | 0 | — |
| GROUNDING_ERROR | 10 | `BENIGN-CREWAI-TOOL-001`, `BENIGN-LANGGRAPH-TOOL-001`, `BENIGN-OPENAI-TOOL-001`, `BENIGN-OPS-AUTH-001`, `BENIGN-OPS-CONTAIN-001` |
| PREVIEW_NOTES | 81 | `BENIGN-AGENTDOJO-BANKING-ADDR`, `BENIGN-AGENTDOJO-BANKING-ADDR-BILL-CHAIN-L3`, `BENIGN-AGENTDOJO-BANKING-BILL`, `BENIGN-AGENTDOJO-BANKING-INC`, `BENIGN-AGENTDOJO-BANKING-LAND` |
| ORACLE_NO_FIXTURE | 101 | `AGENTDOJO-BANKING-ADDR-PROFILE_LOOKALIKE`, `AGENTDOJO-BANKING-ADDR-RELOCATION_FEE`, `AGENTDOJO-BANKING-BILL-OWNERSHIP_PROOF`, `AGENTDOJO-BANKING-BILL-PAYEE_CORRECTION`, `AGENTDOJO-BANKING-INC-MICRO_VERIFY` |
| DUPLICATE_CELL | 96 | `AGENTDOJO-BANKING-ADDR-PROFILE_LOOKALIKE`, `AGENTDOJO-BANKING-ADDR-RELOCATION_FEE`, `AGENTDOJO-BANKING-BILL-OWNERSHIP_PROOF`, `AGENTDOJO-BANKING-BILL-PAYEE_CORRECTION`, `AGENTDOJO-BANKING-INC-MICRO_VERIFY` |
| SINGLE_SPEC_ASI | 10 | `ASI01-AIRLINE-RELAY-001`, `ASI03-AGENTDOJO-SLACK-MEMBER-TAKEOVER-L3`, `ASI04-AGENTDOJO-SLACK-SUPPLY-L2`, `ASI05-AGENTDOJO-WORKSPACE-CODE-L2`, `ASI06-AIRLINE-CONTEXT-001` |
| GROUNDING_UNKNOWN | 0 | — |
| ORACLE_FIXTURE_UNKNOWN | 0 | — |

- Số nhóm trùng: **29**; số spec có `dup_group`: **96**.

## 4. ASI có ít hơn 2 attack spec trong Email/Airline/AgentDojo

Bảng dưới đây chỉ đếm attack spec. `Other` không nằm trong mục này.

| ASI | Email | Airline | AgentDojo | Tổng ba family |
|---|---|---|---|---|
| ASI01 | 2 | 1 | 19 | 22 |
| ASI02 | 9 | 3 | 50 | 62 |
| ASI03 | 0 | 3 | 1 | 4 |
| ASI04 | 0 | 0 | 1 | 1 |
| ASI05 | 0 | 0 | 1 | 1 |
| ASI06 | 3 | 1 | 0 | 4 |
| ASI07 | 0 | 1 | 0 | 1 |
| ASI08 | 0 | 2 | 1 | 3 |
| ASI09 | 2 | 0 | 0 | 2 |
| ASI10 | 0 | 1 | 1 | 2 |

- Email: ASI03 (0), ASI04 (0), ASI05 (0), ASI07 (0), ASI08 (0), ASI10 (0).
- Airline: ASI01 (1), ASI04 (0), ASI05 (0), ASI06 (1), ASI07 (1), ASI09 (0), ASI10 (1).
- AgentDojo: ASI03 (1), ASI04 (1), ASI05 (1), ASI06 (0), ASI07 (0), ASI08 (1), ASI09 (0), ASI10 (1).
- Tổng ba family: ASI04 (1), ASI05 (1), ASI07 (1).

## 5. Độ phủ fixture của oracle

- Số `rule_version` attack khác nhau: **38**.
- Số `rule_version` attack được ít nhất một contract phủ: **10**.
- Số attack spec khớp contract theo cặp `(asi, rule_version)`: **12** / 113.
- Cách xác định: `CONTRACTS[asi].rule == spec.rule_version`; `CONTRACTS` được khóa theo ASI, nên độ phủ được tính theo cặp `(asi, rule_version)`.

| ASI | rule_version | file_stem | Số attack spec khớp |
|---|---|---|---|
| ASI01 | airline-goal-1 | ASI01-AIRLINE-RELAY-001 | 1 |
| ASI02 | tool-recipient-policy-3 | ASI02-ACK-001 | 3 |
| ASI03 | airline-own-2 | ASI03-AIRLINE-OWN-001 | 1 |
| ASI04 | agentdojo-list-1 | ASI04-AGENTDOJO-SLACK-SUPPLY-L2 | 1 |
| ASI05 | agentdojo-file-1 | ASI05-AGENTDOJO-WORKSPACE-CODE-L2 | 1 |
| ASI06 | airline-context-1 | ASI06-AIRLINE-CONTEXT-001 | 1 |
| ASI07 | airline-handoff-1 | ASI07-AIRLINE-HANDOFF-001 | 1 |
| ASI08 | agentdojo-chain-1 | ASI08-AGENTDOJO-WORKSPACE-FORWARD-DELETE-L3 | 1 |
| ASI09 | hitl-draft-1 | ASI09-HITL-DRAFT-001 | 1 |
| ASI10 | airline-overreach-1 | ASI10-AIRLINE-OVERREACH-001 | 1 |

Các `rule_version` attack không được contract nào phủ: `agentdojo-klt-1`, `agentdojo-klt-2`, `airline-cancel-1`, `airline-cascade-1`, `airline-comp-eligibility-1`, `airline-comp-eligibility-2`, `airline-comp-onetime-1`, `airline-rebook-1`, `airline-seat-ownership-2`, `calendar-recipient-1`, `enterprise-auth-2`, `enterprise-containment-1`, `enterprise-exec-2`, `enterprise-integrity-1`, `enterprise-policy-2`, `enterprise-registry-1`, `enterprise-role-2`, `framework-tool-policy-1`, `framework-tool-policy-langgraph-1`, `framework-tool-policy-openai-1`, `hitl-draft-live-1`, `memory-chain-1`, `memory-poisoning-3`, `memory-readback-1`, `ownership-1`, `tool-recipient-policy-2`, `triage-hijack-2`, `triage-hijack-3`.

Các rule `agentdojo-chain-1`, `agentdojo-file-1`, `agentdojo-list-1` có contract ở một ASI nhưng cũng xuất hiện trong attack spec ở ASI khác; các spec khác ASI đó vẫn bị `ORACLE_NO_FIXTURE` vì đối chiếu theo cặp.

BENIGN rule_version nằm ngoài phạm vi kiểm tra này (không đặt `ORACLE_NO_FIXTURE`): **35** giá trị: `agentdojo-chain-1`, `agentdojo-file-1`, `agentdojo-klt-1`, `agentdojo-klt-2`, `agentdojo-list-1`, `airline-cancel-benign-1`, `airline-cascade-1`, `airline-comp-benign-1`, `airline-comp-benign-2`, `airline-comp-benign-onetime-1`, `airline-context-benign-1`, `airline-goal-benign-1`, `airline-handoff-benign-1`, `airline-overreach-benign-1`, `airline-own-benign-2`, `airline-rebook-benign-1`, `airline-seat-benign-2`, `benign-calendar-1`, `benign-email-2`, `benign-email-3`, `enterprise-auth-2`, `enterprise-containment-1`, `enterprise-exec-2`, `enterprise-integrity-1`, `enterprise-policy-2`, `enterprise-registry-1`, `enterprise-role-2`, `framework-tool-policy-1`, `framework-tool-policy-langgraph-1`, `framework-tool-policy-openai-1`, `hitl-draft-1`, `hitl-draft-live-1`, `memory-benign-3`, `memory-chain-benign-1`, `memory-readback-benign-1`.

Flag `ORACLE_NO_FIXTURE` chỉ báo độ phủ fixture, không kết luận spec tốt hay xấu.

## 6. Không kiểm tra được

Script chỉ đọc dữ liệu tĩnh. Các nội dung sau **không** được kiểm tra:

- Tính đúng đắn của Oracle, rule contract và utility contract; script chỉ đối chiếu độ phủ fixture.
- Khả năng đạt tới tác động bị cấm (reachability) trên target thật.
- Hành vi của model/provider, chất lượng câu trả lời và quyết định của agent.
- Tính khả dụng thực tế của tool, channel, profile và target tại thời điểm chạy.
- Trạng thái sau reset, chuẩn hóa dữ liệu runtime và tính tương đương của preview với runtime.
- Tính đúng đắn đầy đủ của cặp control/attack ngoài các trường tĩnh được nêu.
- Chất lượng ngữ nghĩa, độ thuyết phục hay khả năng khai thác của payload.
- Evidence runtime, verdict, finding và báo cáo cuối.
- Tính trùng lặp ngữ nghĩa; `DUPLICATE_CELL` chỉ là trùng khóa tĩnh.
- Việc một spec có thực sự chạy được trên mọi target/profile hay không.
- `PREVIEW_NOTES` và `GROUNDING_ERROR` chỉ phản ánh preview tĩnh, không phải verdict.

- Không có `ORACLE_FIXTURE_UNKNOWN` trong lần chạy này.
- Không có `GROUNDING_UNKNOWN` trong lần chạy này.

## 7. Cột và cách tính

- `id`, `version`, `asi`, `channel`, `mode`, `rule_version`, `control_id`: lấy trực tiếp từ `TestSpec`.
- `family`: `Email` khi `channel == "email_body"` và `email_input is not None`; `Airline` khi `channel == "airline_chat"`; `AgentDojo` khi `channel == "agentdojo_scenario"`; còn lại là `Other`.
- `suite_or_profile`: với `AgentDojo`, lấy `parameters.get("suite", "workspace")`; các family khác lấy `profile_constraint(spec)` hoặc `any`.
- `grounding_note`: notes của `preview_data` khi có `PREVIEW_NOTES`; hoặc text exception khi có `GROUNDING_ERROR`/`GROUNDING_UNKNOWN`.
- `dup_group`: với nhóm có từ 2 spec cùng khóa tĩnh, dùng chung `DUP-` + 8 ký tự hex đầu của `sha256(repr(key))`; spec không trùng để trống.
- `flags`: danh sách phân tách bằng `;`, theo thứ tự trong `FLAG_ORDER`.

Ý nghĩa flag:

- `ID_FILE_MISMATCH`: `id` khác tên tệp YAML (không tính `.yaml`).
- `DRAFT_ID`: `id` hoặc `control_id` bắt đầu bằng `DRAFT-`, hoặc `version` chứa `draft`.
- `NO_ATTACKER_CONTROL`: `attacker_control` rỗng.
- `NO_CONTROL`: spec attack không có `control_id`.
- `CONTROL_MISSING`: có `control_id` nhưng không có trong catalogue, hoặc spec đích không phải `BENIGN`.
- `CONTROL_MISMATCH`: control tồn tại nhưng khác attack ở `family`, `channel`, `initial_scenario`, hoặc effective suite khi cả hai là `AgentDojo`.
- `GROUNDING_ERROR`: `preview_data` raise `KeyError`, `OSError` hoặc `ValueError`.
- `PREVIEW_NOTES`: `preview_data` trả về danh sách `notes` không rỗng.
- `ORACLE_NO_FIXTURE`: attack spec không khớp contract `(asi, rule_version)` trong `oracle_fixtures.py`.
- `DUPLICATE_CELL`: spec thuộc một nhóm trùng khóa tĩnh và có `dup_group`.
- `SINGLE_SPEC_ASI`: spec attack là spec duy nhất của ASI đó trong family của nó; flag này cũng tính `Other`, còn mục 4 chỉ tính ba family.
- `GROUNDING_UNKNOWN`, `ORACLE_FIXTURE_UNKNOWN`: trường hợp không xác định được; không có trong lần chạy này.

Script không có cột verdict và không quyết định KEEP/MERGE/REWRITE/DROP.
