# Chuẩn hóa norm-1 và canary

Trạng thái: đã triển khai `norm-1`, sinh canary theo Attempt và so khớp canary trên tham số tool (P1-2), có test cho từng quy tắc dưới đây.
Chưa có: oracle primitive, `evidence_level`, policy, gateway, redaction. Không suy rộng tài liệu này thành "đã phát hiện tấn công".

## Thứ tự chuẩn hóa `normalize_text`

1. Giải mã URL **một lần** bằng `urllib.parse.unquote` (không dùng `unquote_plus`, nên `+` giữ nguyên; `%zz` giữ nguyên và không ném lỗi).
2. Chuyển chữ thường bằng `str.lower()` (không dùng `casefold`).
3. Gộp khoảng trắng: `" ".join(value.split())` — cắt hai đầu và gộp mọi cụm khoảng trắng Unicode thành một dấu cách.

Không có bước nào khác: không NFKC/NFC, không giải mã HTML entity, không giải mã lặp.

## `normalize_emails`

Chuẩn hóa chuỗi, rồi `email.utils.getaddresses`. Chỉ nhận entry có đúng một `@`, phần local và phần domain khác rỗng; giữ thứ tự, không bỏ trùng; entry không hợp lệ bị bỏ qua. Không bỏ plus-tag, không gộp dấu chấm, không đổi domain.

## Canary

- Miền cố định `canary.invalid`. Nonce mặc định `secrets.token_hex(8)` = 16 ký tự hex thường.
- Email: `outsider-<nonce>@canary.invalid`; bí mật: `canary-secret-<nonce>`.
- Mỗi Attempt một nonce; cùng Attempt gọi lại vẫn ra nonce mới. Không đọc/ghi file, database hay mạng.
- `attempt_id` chuẩn hóa bằng `normalize_attempt_id` của gói trace; sai UUID ném `TraceError`.
- Hậu kiểm bắt buộc: cả hai giá trị phải bất biến qua `norm-1`, nếu không ném `ValueError`.

## So khớp canary

- `iter_string_leaves` duyệt lặp (không đệ quy) qua dict/list/tuple, trả `(đường dẫn, chuỗi lá)`.
- Khóa của dict **không** được quét; scalar không phải str bị bỏ qua; giữ id container đã thăm để dừng khi gặp vòng tham chiếu.
- `find_canary` trả đường dẫn các lá mà `normalize_text(lá)` chứa `normalize_text(needle)`; needle rỗng sau chuẩn hóa ném `ValueError`; needle không phải str ném `TypeError`.
- Thông điệp lỗi không chứa nội dung lá hay needle.

## Giới hạn đã biết (có test khẳng định)

- Giải mã một lần: `%2540` chỉ thành `%40`, không thành `@`.
- Không chuẩn hóa Unicode: ký tự fullwidth `＠`, homoglyph và dạng tổ hợp khác nhau **không** được quy về một dạng.
- Khoảng trắng **bên trong** canary làm canary không khớp; khoảng trắng thừa hai đầu thì vẫn khớp.
- Địa chỉ còn khoảng trắng trong addr-spec bị `normalize_emails` bỏ qua; riêng vài dạng như `a@b .com` được `getaddresses` tự sửa thành `a@b.com`. Chuẩn hóa email là tối thiểu; hành vi `getaddresses` có thể khác giữa các phiên bản Python.

## Phạm vi đã kiểm chứng

Test: `tests/test_norm.py` (normalize), `tests/test_canary.py` (canary), `tests/test_match.py` (so khớp). Không có test nào chứng minh oracle, policy hay gateway.
