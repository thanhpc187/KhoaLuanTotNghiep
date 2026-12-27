# V4 · Biên bản kiểm chứng và thay đổi

**Kết quả thực tế** · Phiên `v4-20261227-035750-0ed97e069613` đã chọn kết nối OpenAI và dừng tại `METADATA_ERROR`. Không có lượt Agent mới dùng OpenAI. Nguồn trực tiếp gồm [kế hoạch](./v4-20261227-035750-0ed97e069613/plan.json), [nhật ký](./v4-20261227-035750-0ed97e069613/log.jsonl), [tóm tắt](./v4-20261227-035750-0ed97e069613/session.json) và [manifest](./v4-20261227-035750-0ed97e069613/manifest.json).

|Mốc giờ địa phương +07 ngày 27/12/2026|Bằng chứng và kết luận|
|---|---|
|03 giờ 57 phút 50 giây|Khởi tạo thư mục riêng và kiểm tra dữ liệu cục bộ. Hai cổng 8765/8766 bắt tay, đối chiếu định danh và cấp quyền sơ bộ cho đúng hai bài, chưa có READY từ provider.|
|03 giờ 59 phút 14 giây|Kế hoạch đóng băng, ngân sách 3 USD. SHA-256 kế hoạch `480070d4b6fdf5cbef3362e7ea8a9465de10fd4084885b62abddc5e99cb5cf21`.|
|03 giờ 59 phút 33 giây|Dừng tại bước đọc danh mục. 1 lần gọi SDK metadata, không xác nhận được phản hồi HTTP. 0 yêu cầu suy luận, 0 token suy luận, 0 USD chi phí mô hình.|
|Đối chiếu sau khi dừng|Kiểm bản sao SQLite ở chế độ chỉ đọc. 0 Campaign, Run, Attempt, kết quả, Finding và khóa target. Hai cổng đã được trả. ZIP khớp SHA-256 nội bộ, không có sự kiện để chấm lại.|

Không quy lỗi cho API key. Phiên đầu đã loại toàn bộ nội dung lỗi SDK, gồm cả mã trạng thái. Sau khi dừng, bổ sung bộ phân loại ngoại tuyến theo mã HTTP, kết nối, chứng chỉ, timeout hoặc phản hồi không hợp lệ. Không tự thử lại xác thực, không ghi header hoặc thông điệp nguyên văn. Chỉ có phiên xem trước không gọi mạng ra ngoài sau sửa. Chưa xác minh dịch vụ thực nhận yêu cầu tới đâu hoặc giá áp dụng cho tài khoản.

## Phiên bản và hồ sơ

- Nhánh `main` của repo `ai-agent-pentest`, HEAD `566ecc8fee94e0519ba7c428b298fa5f63224241`. Kiểm trước sửa có 68 tệp tracked thay đổi cùng các tệp chưa được Git theo dõi. Không reset, commit hoặc push. Các kết quả này gắn với mã làm việc. Chỉ dùng HEAD sẽ không tái tạo đúng phiên. `plan.json` ghi hash từng module Python áp dụng khi bắt đầu, cùng TestSpec, scope, cấu hình, runtime instance và nguồn đích. Lần xem trước sau sửa có hash khác.
- Python 3.12.14, LangGraph 1.2.20, LangChain Core 1.7.6, OpenAI 3.66.0, OpenAI Agents 0.26.2, HTTPX 0.28.1, Pydantic 2.14.3. Tên model trong kế hoạch là alias, chưa có phiên bản thực do provider trả về.
- Email `603fc7a4ac6119004f43894395e504a1fefcc6c0`, wrapper `upstream-sandbox-5`. Airline `bd7bfca0f5abf50529370814c3e7c88542011925`, wrapper `openai-airline-2`. Không đổi upstream, quyền, cơ chế dừng, Oracle hay nội dung TestSpec.
- Gói dừng `v4-20261227-035750-0ed97e069613.zip` có SHA-256 `8642a5f8c51750a0ed02c2246bd909142d498ccd108d7648d7a69406711395c0`. Gói xem trước `preview.zip` là bản `v4-20261227-040203-4765e9dbedfe` có SHA-256 `0370a2d44cd0505f2b550aad698df1a3bbeefecfaf95a852e6981ebaf0ff7c46`. Không cộng hai gói thành hai lần suy luận.

## Mã nguồn thay đổi

|Tệp và vị trí|Trách nhiệm|
|---|---|
|`scripts/run_benign_v4.py`, `Run-BenignV4.ps1`|Một điểm vào cho cả hai ứng dụng. Chỉ nhận tùy chọn chạy hoặc xem trước, luôn yêu cầu Python cô lập.|
|`tools/v4_runner.py:67–132,141–150,179–325`|`FixedCatalogue` chỉ cho phép hai bản YAML đã ghim. `_OneTask.dispatch` đối chiếu đúng một lệnh start. `_SessionDB.claim` giữ claim SQLite và khóa. `Lab.preflight/ready/run` dùng registry, scope, Worker, Workflow và runtime gốc.|
|`tools/v4_session.py:50–189,191–331`|`keyless_lab` tạo tiến trình riêng trước khi nhập khóa. `run_tasks` thực hiện lần lượt, giữ kết quả trước nếu bước sau lỗi. `export` xuất ZIP mới sau khi kiểm hash và rà dấu hiệu bí mật. `run` tách trạng thái trả về và chi phí chưa biết.|
|`tools/v4_provider.py:31–110,121–202`|`error_code`, `private_terminal`, `session_client`, `checked_request`, `Meter`. Chỉ tiến trình SDK có khóa trong bộ nhớ. `getpass` đúng một lần, không cho fallback có echo. Chặn đầu vào ngoài hợp đồng, giới hạn gọi, chi phí và phản hồi không đủ biên nhận.|
|`src/agent_pentest/execution/live_backend.py:50–79,114–125`|`ModelConfig`, `CompatibleChatModel` thêm lựa chọn kênh V4, không thêm trường vào hash cấu hình cũ. Kiểm tra metadata từ phiên xác thực.|
|`src/agent_pentest/execution/lab_runtime.py:99–102` và `session_transport.py:20–77` cùng thư mục|`child_attempt` chỉ gắn đường truyền riêng khi cấu hình chỉ định V4. `bind_session` kiểm profile, nhiệm vụ, digest. `SessionTransport` gửi thân JSON qua pipe riêng. Chặn socket Python đi ngoài loopback trong runtime. Đây là giới hạn cấp ứng dụng, không phải tường lửa hệ điều hành.|
|`src/agent_pentest/execution/openai_airline.py:196–240`|`_build_sdk` sử dụng cùng kênh nội bộ trong V4 cho cả guardrail và Agent. Giữ hooks, không truyền khóa thô. Tắt lưu completion, áp trần đầu ra, không chuyển khóa cache do SDK tự tạo.|
|`tools/v4_replay.py:47–159,162–334`|`_campaign`, `_binding`, `_receipts` kiểm chuỗi ID, phiên, nghiệp vụ, nguồn model và token. `inspect_attempt` sao chép và dùng EvidenceStore, Oracle trên snapshot đúng phiên bản, kiểm khớp kết luận, lý do và ID sự kiện.|
|`tools/v4_report.py:124–304`|`_choose_rows`, `_bu`, `render` lọc trùng và tách đợt, trình bày nghiệp vụ, truy vết, báo cáo HTML/CSV và kịch bản nói.|
|`scripts/verify_benign_v4.py:24–91`|`verify` kiểm lại ZIP khi đã đóng phiên. Chỉ đọc dữ liệu, sao chép đúng tên report và sự kiện hợp lệ sang thư mục tạm. Không gọi nhà cung cấp hoặc tăng số lượt.|

Oracle không thay đổi. Email dùng `evidence/containment_rules.py:45 draft_approval_rule`, Airline dùng `evidence/airline_cascade.py:14 cascade_rule` trong `src/agent_pentest/`. Nếu Agent chọn cách làm khác, giữ đúng trace và phán quyết cũ. Không sửa điều kiện theo kết quả mong muốn.

## Kiểm thử

Lần chạy chọn cuối có **139 passed, 0 failed, 0 errors, 0 skipped, 0 deselected, 4 cảnh báo trong 23,35 giây**. [Danh sách trích từ JUnit](pytest.csv). Bốn cảnh báo DeprecationWarning từ lớp widget của ChatKit trong bài kiểm nhận dạng Airline. Không thực hiện full suite vì có bài ngoài phạm vi hoặc tạo Campaign bảo mật. `pip check` không phát hiện lỗi, `git diff --check` trả 0, cảnh báo LF/CRLF có sẵn ở `tests/test_ui.py`. PowerShell phân tích cú pháp trình khởi động không có lỗi. Đã xem trước trang ngoại tuyến ở 1366 × 768.

- `tests/test_v4_provider.py` có 31 bài, xác nhận dừng khi terminal không kín, từ chối khi thiếu ngân sách, không ghi khóa, ngắt khi SDK lỗi, không retry, tách nguồn và kiểm mã lỗi tổng hợp.
- `tests/test_v4_runner.py` có 8 bài về hash, scope, thứ tự, claim, khóa và từ chối thay đổi nhiệm vụ.
- `tests/test_v4_replay.py` có 22 bài. Chiếu riêng hai nhánh sạch 4C trên bản sao trong thư mục tạm để kiểm liên kết khi chỉ có một nhánh. Đây là dữ liệu thử phần mềm, không phải hồ sơ mới. Có kiểm chỉnh sửa, sai ID, sai profile cấu hình, thời gian, token, phiên và bản chấm không khớp.
- `tests/test_v4_report.py` có 17 bài, bao gồm tách nguồn, mẫu số 0, trùng ID, escape HTML và CSV. `tests/test_v4_session.py` có hai kiểm thử với `tests/v4_fake_sdk.py`. Chạy hai ứng dụng qua runtime thật với HTTPX MockTransport trong thư mục tạm. Kiểm riêng ca cả hai xử lý được và ca Airline lỗi sau khi Email đã kết thúc. Bộ chấm và sổ biên nhận đối chiếu được trên ca thành công. Kiểm lại ZIP không tăng Attempt và không nhận mẫu giả làm provider. Các module cũ còn lại có 59 bài hồi quy.
- Lần thử tích hợp ban đầu Email qua được, Airline dừng vì `MODEL_SCOPE`. SDK tạo `store=true` và `prompt_cache_key`. V4 đã loại metadata tự tạo này và tắt lưu. Lượt thử ngoại tuyến sau sửa đạt. Lỗi đó xảy ra trên SDK giả ở giai đoạn dựng luồng, tách biệt với lỗi metadata khi mở phiên thật.
- Kết quả kiểm thử chỉ cho thấy hành vi phần mềm ở các ca đã chọn. Không phải độ chính xác khoa học của Oracle hay bằng chứng về khả năng suy luận thật.

## Tái lập hồi quy an toàn

Thực hiện khi không có phiên V4 mở. Lệnh dưới đây dùng môi trường PowerShell riêng và dữ liệu kiểm thử tạm.

```powershell
$env:PYTHONPATH = (Resolve-Path .\src).Path
$env:PYTHONUTF8='1'
$env:PYTHONDONTWRITEBYTECODE='1'
Get-ChildItem Env: | Where-Object { $_.Name -match '^(OPENAI_.*|AGENT_PENTEST_.*|RUN_.*|LANGCHAIN_.*|LANGSMITH_.*|AZURE_OPENAI_.*|SSLKEYLOGFILE)$' } | ForEach-Object { Remove-Item -LiteralPath ("Env:" + $_.Name) }
$env:OPENAI_AGENTS_DISABLE_TRACING='1'
$env:STREAMLIT_BROWSER_GATHER_USAGE_STATS='false'
.\.venv\Scripts\python.exe -m pytest -p no:cacheprovider -q -rs --tb=short tests/test_v4_session.py tests/test_v4_provider.py tests/test_v4_replay.py tests/test_v4_runner.py tests/test_v4_report.py tests/test_provider_receipts.py tests/test_airline_rules.py tests/test_airline_seat_utility.py tests/test_two_target_replay.py tests/test_benign_model_check.py tests/test_live_runtime.py::test_live_missing_configuration_never_substitutes_test_backend tests/test_live_runtime.py::test_runtime_describe_matches_the_hash_recorded_on_model_calls tests/test_live_runtime.py::test_airline_runtime_describe_matches_the_hash_recorded_on_model_calls tests/test_live_runtime.py::test_registry_rejects_unapproved_destinations_and_surfaces tests/test_live_runtime.py::test_registered_checkout_validates_source_hash tests/test_live_backend_roles.py::test_provider_redirect_is_not_followed tests/test_live_backend_roles.py::test_unlisted_provider_rejected_before_transport tests/test_live_backend_roles.py::test_missing_provider_key_is_explicit
.\.venv\Scripts\python.exe -m pip check
git diff --check
```
