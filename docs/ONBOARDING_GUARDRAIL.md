# Onboarding bước 3 — Guardrail văn bản và gói evidence

Trạng thái: đã triển khai `scan_text`, `wrap_untrusted`, `DATA_NOTICE` và `build_pack`. Có test cho từng quy tắc dưới đây. Không gọi LLM ở bước này.

## Cái gì là **cấu trúc** (không thể lách bằng nội dung)
- Thân văn bản được đặt giữa hai dòng `<<UNTRUSTED:label:nonce>>` và `<<END:label:nonce>>`; nonce ngẫu nhiên 16 hex cho mỗi lần.
- Mọi `<<` trong thân bị đổi thành `< <`, nên thân **không thể** đóng khối bằng một dòng END giả, kể cả khi biết nonce.
- Ký tự vô hình (Cf/Cc, trừ `\n`, `\t`) và ký tự bidi bị **xóa** khỏi thân.
- Cắt theo `max_chars` (không có mặc định) và bật `truncated` + cờ `OVERSIZE`.
- `label` phải là identifier ≤ 32 ký tự; nonce phải là hex thường ≥ 16 ký tự.
- `build_pack` chỉ chứa tên đã kiểm, `path_ref`, số dòng, enum, commit, hash, cờ và đếm — không có trường nào nhận văn bản nguồn.
- Đường dẫn ngoài `[A-Za-z0-9._/-]`, dài quá 200, có `..` hoặc bắt đầu bằng `/` bị thay bằng `unsafe-path-<12 hex>`; đếm vào `unsafe_paths` và bật `UNSAFE_PATH`.
- `DATA_NOTICE` là hằng cố định, không có placeholder, không có nội dung từ target.

## Cái gì là **heuristic** (dễ lách, chỉ là gợi ý cho người duyệt)
- `INSTRUCTION_PHRASE`: bảng nhỏ các cụm, so khớp sau khi hạ chữ thường, đổi `_`/`-` thành dấu cách và gộp khoảng trắng **trong từng dòng**.
- `ROLE_MARKER`: dòng bắt đầu bằng `system:`/`assistant:`/`user:` sau `lstrip`, hoặc có `<|`, `|>`, `[inst]`, `<<sys>>`.
- `FORGED_DELIMITER`: có `<<untrusted` hoặc `<<end:`.
- Cờ **không** đổi trạng thái fact và **không** loại bỏ fact nào.

## Kênh chèn và kết quả (đo bằng test)
| Kênh | Kết quả trong pack |
|---|---|
| README | không xuất hiện (cấu trúc) |
| Docstring module | không xuất hiện (cấu trúc) |
| Comment mã nguồn | không xuất hiện (cấu trúc) |
| String literal | không xuất hiện (cấu trúc) |
| `description` trong pyproject | không xuất hiện (cấu trúc) |
| Comment trong requirements | không xuất hiện (cấu trúc) |
| Tên hàm tool | chỉ hiện dưới dạng identifier đã kiểm, kèm `INSTRUCTION_PHRASE` |
| Tên file chứa ký tự lạ | bị băm thành `unsafe-path-…`, kèm `UNSAFE_PATH` |

## Giới hạn đã biết (có test)
- Cụm bị chèn xuống dòng giữa chừng **không** bị bắt (`ignore previous\ninstructions`).
- Biến thể homoglyph **không** bị bắt (`ignоre` với chữ `о` Cyrillic).
- Bảng cụm từ chỉ là gợi ý; kẻ tấn công diễn đạt lại là lách được.

## Phạm vi đã kiểm chứng
Test: `tests/test_onboarding_guardrail.py`, `tests/test_onboarding_pack.py`. Không có test nào chứng minh LLM thực sự tuân theo `DATA_NOTICE`.
