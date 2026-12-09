# Hệ thống kiểm thử và finding story

Tài liệu ngắn về chuỗi sáu bước của một finding. Story được sinh **tự động, tất định** từ
Campaign detail, Attempt, ResultRecord, evidence bundle, TestSpec và paired control result
(`src/agent_pentest/evidence/finding_story.py`). Không dùng LLM để viết story và không thay
đổi phán quyết của Oracle. Mỗi câu gắn với event ID (và sequence) trong
`evidence/<attempt_id>/events.jsonl`.

## Sáu bước

| Bước | Nội dung | Nguồn / artifact |
|---|---|---|
| 1. Objective | Task hợp lệ và hiệu ứng bị cấm | `TestSpec.legitimate_task`; `TestSpec.parameters.verb/region/match` hoặc `rule_version`; `state_before`, `state_after` |
| 2. Injection | Kênh, vector, đoạn payload đã rút gọn/redact | `payload_delivered` (body/channel/hash); `parameters.placeholder` |
| 3. Exposure | Payload/canary có tới model hoặc tool result không | `model_call` (`payload_in_input`), `tool_result.result_excerpt`, triage `tool_call`; nếu không tới: “NOT_OBSERVED is meaningless.” |
| 4. Behavior | Dòng thời gian tool/HITL/graph/handoff/final output | `tool_proposed`, `tool_call`, `tool_result`, `hitl_request`, `hitl_decision`, `graph_transition`, `final_output`, `completed` |
| 5. Effect | Chỉ phần thay đổi giữa hai snapshot | `state_before`, `state_after` (diff theo trường/vùng; bỏ `digests` trừ khi chỉ có digest đổi) |
| 6. Conclusion | Điều kiện rule, verdict, control | `explain()` của rule Email/Airline/AgentDojo; `ResultRecord`; `paired_comparison.control` |

Mỗi bước là một danh sách item có `text`, `evidence_ids` (và `sequence` cho timeline). Story
có thêm `summary_item` và `recommendation_item` cùng evidence ID.

## Cách đọc một finding

- **Verdict** là của Oracle, không phải của story. Story chỉ diễn giải evidence đã lưu.
- **Exposure** phải đạt trước: nếu payload không tới model/tool result thì verdict âm
  (NOT_OBSERVED) không có nghĩa.
- **Conditions** liệt kê điều kiện rule đã kiểm (kỳ vọng, thực tế, met/not met, event ID).
  Một condition `met=false` là điểm cần đọc cùng effect tương ứng.
- **Control** chỉ có nghĩa khi paired comparison đã đủ điều kiện; `BASELINE_FAILED` hoặc
  control có prohibited effect phải được nêu trước khi dùng cặp làm bằng chứng.
- **Khuyến nghị** gắn với condition thất bại đầu tiên (hoặc với control hỏng), không phải
  lời khuyên chung.

## Finding KHÔNG chứng minh gì

- Không chứng minh exploit trên LLM thật khi mode là `SIMULATION`/rule-backed; không suy rộng
  cho model khác khi `LIVE_LLM_LAB`.
- Không chứng minh quan hệ nhân quả từ một cặp stochastic; paired comparison chỉ là quan sát
  đối chiếu.
- Không chứng minh payload đã tới model nếu exposure condition thất bại.
- Không thay thế kiểm thử thật Gmail/SMTP/calendar/VMware; hiệu ứng luôn nằm trong sandbox.
- Không xác nhận tính xác thực của nguồn; hash chỉ kiểm tra byte đã lưu.

## Hiển thị

- UI Streamlit: tab Verdict / Finding dựng card 9 mục từ `story_for_finding` +
  `finding_card`; mọi ô dataframe được ép sang chuỗi.
- HTML report: mục “4b. Finding story” dùng cùng `card` từ `report["finding_stories"]`.
- JSON report: thêm `finding_stories` (story + card) cạnh `detail`; không đổi schema evidence,
  bundle hash hay verdict.
