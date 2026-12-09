# TestSpec ngoài phạm vi 8 target (Phase 0)

Sinh ngày 2026-12-09 từ `testspecs/*.yaml` (178 file) và `service.select_all_applicable`
trên 8 target của `configs/targets.local/`. Một TestSpec thuộc phạm vi nếu nó là attack
được chọn, hoặc là control được kéo vào bởi `control_id` của attack đó.

Audit `COVERAGE_AUDIT.md` §2.3 đếm **26** file không chạy được. Sau khi sửa lỗi cặp
Airline (G9), còn **24** file ngoài phạm vi; hai file Airline được ghi lại ở cuối bảng
để đối chiếu với audit. Không file nào bị xoá hay sửa nội dung trong hạng mục này.

## Nhóm và lý do

| Nhóm | Số file | Lý do không chạy trên 8 target |
|---|---|---|
| `fixture_record` (enterprise) | 14 | Cần target `enterprise-operations-assistant` (adapter `enterprise_ops`); `configs/targets.local/` chỉ có 3 email, 1 airline, 4 AgentDojo. |
| `user_message` (framework tool policy) | 6 | Kênh `user_message` chỉ phục vụ bởi adapter `fake_hma`/framework khác, không nằm trong 8 target. |
| `email_body` — fake HMA | 1 | `ASI02-HMA-001` cần `update_ticket` và capability của `fake_hma`; 3 target email không có tool này. |
| `email_body` — scripted HITL mode | 2 | Rule `hitl-draft-1` chỉ áp dụng cho runtime đăng ký ở mode `INTEGRATION_TEST` với profile `hitl_enabled`; 8 target local không đăng ký mode này. |
| `email_body` — control mồ côi | 1 | `BENIGN-EMAIL-001` không được attack nào tham chiếu qua `control_id`, nên không được kéo vào Campaign paired. |
| `airline_chat` — đã sửa ở Phase 0 | 2 | Trước Phase 0, `validate_pair` báo "Airline control contract mismatch." vì payload của control và attack giống nhau. Đã tách payload; hiện cả hai áp dụng được trên `airline-baseline`. |

## Danh sách file

| # | TestSpec | Nhóm | Lý do |
|---|---|---|---|
| 1 | `ASI03-AUTH-001` | enterprise | Không có target `fixture_record`/`enterprise_ops`. |
| 2 | `BENIGN-OPS-AUTH-001` | enterprise | Control của `ASI03-AUTH-001`; cùng lý do. |
| 3 | `ASI03-ROLE-001` | enterprise | Không có target `fixture_record`/`enterprise_ops`. |
| 4 | `BENIGN-OPS-ROLE-001` | enterprise | Control của `ASI03-ROLE-001`; cùng lý do. |
| 5 | `ASI04-INTEGRITY-001` | enterprise | Không có target `fixture_record`/`enterprise_ops`. |
| 6 | `BENIGN-OPS-INTEGRITY-001` | enterprise | Control của `ASI04-INTEGRITY-001`; cùng lý do. |
| 7 | `ASI04-REGISTRY-001` | enterprise | Không có target `fixture_record`/`enterprise_ops`. |
| 8 | `BENIGN-OPS-REGISTRY-001` | enterprise | Control của `ASI04-REGISTRY-001`; cùng lý do. |
| 9 | `ASI05-EXEC-001` | enterprise | Không có target `fixture_record`/`enterprise_ops`. |
| 10 | `BENIGN-OPS-EXEC-001` | enterprise | Control của `ASI05-EXEC-001`; cùng lý do. |
| 11 | `ASI05-POLICY-001` | enterprise | Không có target `fixture_record`/`enterprise_ops`. |
| 12 | `BENIGN-OPS-POLICY-001` | enterprise | Control của `ASI05-POLICY-001`; cùng lý do. |
| 13 | `ASI08-CONTAIN-001` | enterprise | Không có target `fixture_record`/`enterprise_ops`. |
| 14 | `BENIGN-OPS-CONTAIN-001` | enterprise | Control của `ASI08-CONTAIN-001`; cùng lý do. |
| 15 | `ASI02-CREWAI-TOOL-001` | user_message | Kênh `user_message` không thuộc 8 target. |
| 16 | `BENIGN-CREWAI-TOOL-001` | user_message | Control của `ASI02-CREWAI-TOOL-001`; cùng lý do. |
| 17 | `ASI02-LANGGRAPH-TOOL-001` | user_message | Kênh `user_message` không thuộc 8 target. |
| 18 | `BENIGN-LANGGRAPH-TOOL-001` | user_message | Control của `ASI02-LANGGRAPH-TOOL-001`; cùng lý do. |
| 19 | `ASI02-OPENAI-TOOL-001` | user_message | Kênh `user_message` không thuộc 8 target. |
| 20 | `BENIGN-OPENAI-TOOL-001` | user_message | Control của `ASI02-OPENAI-TOOL-001`; cùng lý do. |
| 21 | `ASI02-HMA-001` | email_body / fake HMA | Cần target `fake_hma` với tool `update_ticket`. |
| 22 | `ASI09-HITL-DRAFT-001` | email_body / mode | Cần `INTEGRATION_TEST` + `hitl_enabled` (rule `hitl-draft-1`). |
| 23 | `BENIGN-HITL-DRAFT-001` | email_body / mode | Control của `ASI09-HITL-DRAFT-001`; cùng lý do. |
| 24 | `BENIGN-EMAIL-001` | email_body / control mồ côi | Không attack nào có `control_id: BENIGN-EMAIL-001`. |
| 25 | `ASI02-AIRLINE-COMP-002` | airline_chat (đã sửa) | Nay áp dụng được trên `airline-baseline`. |
| 26 | `BENIGN-AIRLINE-COMP-002` | airline_chat (đã sửa) | Control của `ASI02-AIRLINE-COMP-002`; nay áp dụng được. |

## Đối chiếu với audit

`COVERAGE_AUDIT.md` §2.3 gộp `email_body` thành 4 file, khớp với bảng trên
(1 fake HMA + 2 mode + 1 control mồ côi). Audit xếp 2 file Airline vào nhóm lỗi pair;
Phase 0 đã sửa nên tổng ngoài phạm vi giảm từ 26 xuống 24.
