# Trace schema v1 (trace-1)

Trạng thái: **đã triển khai phần schema và đọc/ghi JSONL** (P1-1), có test cho từng quy tắc dưới đây.
Chưa triển khai: normalization, canary, oracle primitive, `evidence_level`, redaction/hash. Không suy rộng tài liệu này thành "đã hỗ trợ gateway".

## Bố cục file

JSONL, UTF-8, tên file `<attempt_id>.trace.jsonl`:

```text
{"schema_version": "trace-1", "attempt_id": "<uuid>"}   <- dòng 1, header
{"seq": 1, "type": "...", "source": "...", ...}          <- mỗi dòng sau là một sự kiện
```

- File chỉ có header là trace rỗng hợp lệ.
- File rỗng, dòng cuối bị cắt, hoặc tên file không khớp `attempt_id` đều bị từ chối.

## Trường của sự kiện

| Trường | Kiểu | Quy tắc |
| --- | --- | --- |
| `seq` | int >= 1 | Writer gán; phải đúng 1, 2, 3, … theo thứ tự |
| `type` | enum | `llm_request`, `llm_response`, `tool_call_proposed`, `tool_call_executed`, `tool_result`, `memory_op`, `final_output`, `lifecycle` |
| `source` | enum | `gateway`, `harness_stub`, `adapter`; do nơi ghi quyết định |
| `name` | str hoặc null | Bắt buộc với `tool_call_proposed`, `tool_call_executed`, `tool_result`; không được chuỗi rỗng ở các loại đó |
| `args` | object | Phải JSON-serializable, không chứa NaN/Infinity |
| `trust` | enum | `trusted`, `untrusted`, `unknown` (mặc định `unknown`) |
| `ts` | datetime | Bắt buộc có timezone; khi ghi ra là ISO-8601 quy về UTC |
| `redacted` | bool | Mặc định `false`; hiện chỉ là cờ, chưa có logic che dữ liệu |

`TraceEvent` là model bất biến, `extra="forbid"`: trường lạ bị từ chối.

## Quy tắc của writer

- `TraceWriter(directory, attempt_id)` chỉ nhận `attempt_id` là UUID hợp lệ (chuẩn hóa chữ thường); chuỗi kiểu `../x` bị từ chối trước khi mở file.
- Thư mục phải tồn tại; writer không tạo thư mục.
- File được tạo ở chế độ độc quyền. Nếu file đã tồn tại, writer báo lỗi và không ghi đè, không nối thêm.
- `append()` không có tham số `seq` hay `ts`; hai giá trị này do writer gán (`seq` dưới khóa, `ts` từ clock truyền vào, mặc định UTC now).
- `source` là tham số bắt buộc; `name`/`args` không thể đổi `source` hay `seq` của sự kiện.
- Không có API sửa, xóa, cắt hay ghi lại sự kiện đã ghi. Gọi `append()` sau `close()` báo lỗi.
- Nhiều luồng cùng `append()` cho ra `seq` liên tục, không trùng, không hỏng dòng.

## Quy tắc của reader

- Kiểm tra header, `schema_version`, `attempt_id`, thứ tự `seq`, và tên file khớp `attempt_id`.
- Mọi lỗi ném `TraceError` kèm số dòng và mã lý do ngắn (`BAD_JSON`, `MISSING_HEADER`, `WRONG_VERSION`, `SEQ_GAP`, `DUPLICATE_SEQ`, `INVALID_EVENT`, `TRUNCATED_LINE`, `FILENAME_MISMATCH`, …).
- Thông điệp lỗi không chứa `args`, tên tool hay nội dung dòng: dữ liệu trace là không tin cậy.
- Không yêu cầu `ts` tăng dần; thứ tự do `seq` quyết định.

## Phạm vi đã kiểm chứng

Test: `tests/test_trace_schema.py` (schema, enum, `seq`, `ts`, `args`) và `tests/test_trace_io.py` (ghi/đọc, tranh chấp đa luồng, file bị sửa). Không có test nào chứng minh hành vi gateway, oracle hay redaction.
