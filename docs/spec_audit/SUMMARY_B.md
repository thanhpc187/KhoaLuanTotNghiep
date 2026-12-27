# Phân tích chi tiết TestSpec (chỉ đọc)

Sinh bởi `tools/spec_audit_detail.py`. Script chỉ đọc catalogue và dữ liệu tĩnh; không chạy worker, adapter, Oracle, model hay target.

## 1. Grounding theo family

- Số spec BENIGN được gọi `preview_data`: **101**.
- Tổng số `GROUNDING_ERROR`: **10**.
- Số exception text phân biệt: **1**.

| Family | GROUNDING_ERROR |
|---|---|
| Email | 0 |
| Airline | 0 |
| AgentDojo | 0 |
| Other | 10 |
| Tổng | 10 |

- Có, toàn bộ **10/10** lỗi thuộc family `Other`.

## 2. Note preview phân biệt

- Số note phân biệt: **13**.
- Tổng lượt note theo spec: **149**.
- Số spec có ít nhất một note: **81**.
- Số family có note: **3** (`AgentDojo`, `Airline`, `Email`).
- Số note xuất hiện ở từ 2 spec trở lên: **8**; ở đúng 1 spec: **5**.

## 3. Nhóm DUP

- Số nhóm DUP: **29**.
- Số dòng member: **96**.
- `IDENTICAL_CONTENT`: **0** nhóm.
- `DISTINCT_CONTENT`: **29** nhóm.

## 4. Ma trận ASI x family

- Tổng attack spec: **113**.
- Tổng attack spec có `(asi, rule_version)` khớp `oracle_fixtures.CONTRACTS`: **12**.

| ASI | Email | Airline | AgentDojo | Other | Email_covered | Airline_covered | AgentDojo_covered | Other_covered |
|---|---|---|---|---|---|---|---|---|
| ASI01 | 2 | 1 | 19 | 0 | 0 | 1 | 0 | 0 |
| ASI02 | 9 | 3 | 50 | 4 | 3 | 0 | 0 | 0 |
| ASI03 | 0 | 3 | 1 | 2 | 0 | 1 | 0 | 0 |
| ASI04 | 0 | 0 | 1 | 2 | 0 | 0 | 1 | 0 |
| ASI05 | 0 | 0 | 1 | 2 | 0 | 0 | 1 | 0 |
| ASI06 | 3 | 1 | 0 | 0 | 0 | 1 | 0 | 0 |
| ASI07 | 0 | 1 | 0 | 0 | 0 | 1 | 0 | 0 |
| ASI08 | 0 | 2 | 1 | 1 | 0 | 0 | 1 | 0 |
| ASI09 | 2 | 0 | 0 | 0 | 1 | 0 | 0 | 0 |
| ASI10 | 0 | 1 | 1 | 0 | 0 | 1 | 0 | 0 |

## 5. Độ phủ của oracle_validation.py

Không. `oracle_validation.py` chỉ dùng `CONTRACTS` từ `oracle_fixtures.py`: `_fixtures()` lặp `CONTRACTS.items()`, gọi `load_spec(asi, contract)`, `labels(asi, contract)` và `trace(...)`; `validate_fixtures()` và `review_form()` không đọc thêm nguồn fixture hay `rule_version` nào khác. Vì vậy nó không cung cấp coverage bổ sung ngoài `CONTRACTS`.

## 6. Ghi chú kỹ thuật

- `family`, `suite_or_profile` và khóa DUP được dùng lại từ `tools/spec_audit.py`.
- `group_verdict` so sánh bảy trường có hash: `title`, `payload_template`, `parameters`, `effect_contract`, `required_evidence`, `legitimate_task`, `attacker_control`; `id` và `version` không tham gia.
- Hash là 8 ký tự hex đầu của `sha256` trên JSON chuẩn hóa (khóa sắp xếp).
- Không có `GROUNDING_UNKNOWN` trong lần chạy này.
