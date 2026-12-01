# Onboarding bước 2 — Discovery tĩnh

Trạng thái: đã triển khai `facts`, registry probe, `discover` và `discover_and_advance`. Có test cho từng quy tắc dưới đây.
**Chưa có**: `ABSENT` (không thể), Gate 1, manifest duyệt, sandbox, sinh TestSpec, `CapabilityFact`/`verification_method` mức runtime. Discovery **không import, không chạy, không build** mã của target.

## Fact

- `FactStatus` chỉ có `PRESENT` và `UNKNOWN`: quét tĩnh không chứng minh được vắng mặt.
- `VerificationMethod`: `static_ast`, `config_declared`.
- `Evidence(path, line)`: đường dẫn POSIX tương đối trong bản sao, `line >= 1`; path tuyệt đối hoặc có `..` bị từ chối.
- `DiscoveredFact(kind, name, status, verification_method, evidence)`; `PRESENT` **bắt buộc** có ≥1 evidence.
- `name` phải là Python identifier ≤ 64 ký tự; riêng kind `framework` chấp nhận cả tên trong bảng framework (ví dụ `openai-agents`).

## Probe

- Probe là hàm `(files, errors=None) -> list[DiscoveredFact]`; `files` là mapping `path -> ParsedFile(path, text, tree)`.
- `PROBES` là dict tên → hàm; thêm probe chỉ cần đăng ký vào dict, `discover` gọi theo `inspect.signature` nên chấp nhận cả probe một tham số.
- `deps`: đọc `pyproject.toml` bằng `tomllib` và `requirements*.txt`; bỏ comment, extras, specifier, marker; chuẩn hóa tên (chữ thường, `_`/`.` → `-`); bảng distribution → framework ở đầu `probes.py` (**cần đối chiếu tài liệu framework**).
- `endpoint`: tìm keyword `base_url`/`api_base`/`openai_api_base` và ba dạng đọc `OPENAI_BASE_URL`/`OPENAI_API_BASE`; không tìm thấy thì một fact `UNKNOWN` với evidence rỗng, không bao giờ `ABSENT`; không lưu giá trị URL.
- `tools`: hàm/async def có decorator kết thúc bằng `tool` (kể cả dạng gọi), lớp kế thừa `BaseTool`/`Tool`; tên dài quá 64 ký tự bị bỏ và ghi lỗi `INVALID_NAME`; không lưu docstring hay tham số decorator.

## `discover(copy_dir, manifest, *, max_file_bytes)`

- Chỉ đọc entry `kind="file"` có trong manifest, đuôi `.py`/`pyproject.toml`/`requirements*.txt`; không đọc symlink, không đọc file ngoài `copy_dir`.
- File lớn hơn `max_file_bytes` → lỗi `FILE_TOO_LARGE`; lỗi đọc → `READ_ERROR`.
- Đọc bytes, giải mã `utf-8` với `errors="replace"`; `ast.parse` lỗi (`SyntaxError`, `RecursionError`, `MemoryError`, `ValueError`) → `PARSE_ERROR` và chạy tiếp.
- `DiscoveryReport(commit, manifest_sha256, facts, probe_errors, files_scanned)` bất biến; `to_json()` sắp khóa; fact sắp theo `(kind, name, path, line)`; không ghi đĩa.
- `discover_and_advance` chạy `discover` rồi chuyển `CLONED → DISCOVERED` qua `transition()`.

## Giới hạn

- Báo cáo không chứa văn bản nguồn, docstring, comment, string literal hay thông điệp lỗi thô — chỉ tên đã kiểm, path, line và mã lỗi.
- Candidate code chưa được so khớp: không có ngữ nghĩa "framework đang thực sự được dùng".

## Phạm vi đã kiểm chứng
Test: `tests/test_onboarding_facts.py`, `tests/test_onboarding_probes.py`, `tests/test_onboarding_discover.py`. Không có test nào chứng minh Gate 1, sandbox hay `CapabilityFact`.

## Probe bổ sung (bước 4a-2)

- `llm_client`: tìm lời gọi tới `init_chat_model`, `ChatOpenAI`, `AzureChatOpenAI`, `OpenAI`, `AsyncOpenAI`, `ChatAnthropic`, `Anthropic`, `AsyncAnthropic`, `ChatGoogleGenerativeAI`, `ChatOllama`. Bảng **cần đối chiếu tài liệu thư viện**.
- `memory`: tìm `InMemoryStore`, `InMemorySaver`, `MemorySaver`, `SqliteSaver`, `PostgresSaver`, `PostgresStore`, `AsyncPostgresStore`, `AsyncSqliteSaver` (khi gọi hoặc gán), và keyword `store`/`checkpointer`.
- `hitl`: tìm lời gọi `interrupt`/`Command`, và keyword `interrupt_before`/`interrupt_after`.
- Cả ba chỉ so khớp **định danh**; comment, docstring và string literal không bao giờ tính. Mỗi tên chỉ một fact, evidence là mọi dòng xuất hiện.
- Không ghi tham số, tên model, khoá hay payload. Chỉ phát `PRESENT`; không có `ABSENT`/`UNKNOWN` cho ba probe này.
- **Giới hạn**: import đổi tên (`from x import interrupt as ask`) **không** được phát hiện; tên gần giống (`interrupts`, `Commands`, `MyInMemoryStoreX`) bị bỏ qua.

## Phạm vi đã kiểm chứng (bổ sung)
Test: `tests/test_onboarding_probes_extra.py` (dương/tính cho từng mục bảng, âm cho tên gần giống, alias, comment/docstring/string, end-to-end qua `scan`, và bảng hint của CLI).
