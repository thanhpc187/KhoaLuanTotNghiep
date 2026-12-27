# 07 · Kết quả hồi quy trên Windows

**Ngày 27/12/2026.** Dùng CPython 3.12.14 trong `.venv`. Các lần đo tách biệt. Đọc [07_PYTEST.csv](07_PYTEST.csv) với bộ lọc `session` bằng `Full` hoặc `Targeted`. Tệp lưu module, tên, trạng thái, thời gian và lý do bỏ qua từ hai báo cáo JUnit. [14_PYTEST.csv](../defense_audit/14_PYTEST.csv) là nguồn đối chiếu lịch sử.

|Bản kiểm|Collected|Passed|Failed|Errors|Skipped|Deselected|Thời gian|
|---|---:|---:|---:|---:|---:|---:|---|
|Mốc audit cũ `566ecc8`|638|625|10|0|3|0|427,03 s|
|Full · bản chụp 1.163 tệp lúc bắt đầu hồi quy|701|698|0|0|3|0|450,45 s|
|Targeted · bản sau bổ sung giao diện phiếu thẩm định|70|70|0|0|0|0|17,49 s theo JUnit|
|Chỉ thu thập danh sách ở bản cuối|702|—|—|—|—|—|0,96 s|

Đối chiếu SHA-256 của bản chụp Full với tiến trình làm việc cuối cho thấy có thay đổi tiếp ở `src/agent_pentest/evidence/oracle_validation.py`, `src/agent_pentest/ui_defense.py` và `tests/test_defense_upgrade.py`. Ba tệp này thuộc phạm vi chạy Targeted, trong đó có thêm `test_score_projection_requires_independent_labels`. Lệnh collect-only chỉ xác nhận số bài được phát hiện. Chưa chạy nguyên bộ 702 cùng lúc trên phiên bản cuối. Không cộng số passed giữa các hàng.

## Xác nhận các lỗi đã ghi nhận

Đối chiếu theo cả module và tên test, đủ 638 định danh cũ trong JUnit Full. Cả 10 trường hợp đỏ ở bản gốc đã chuyển sang passed. Không xóa test hay đổi đánh dấu skip để thay đổi mẫu số.

|Ca cũ|Nguyên nhân và cách kiểm lại|Kết quả Full|
|---|---|---|
|`test_agentdojo_contract.py` · `test_eighteen_specs_share_the_rule_and_verbs`|Tên bài được giữ để đối chiếu. Danh sách lấy theo metadata, kiểm 139 đặc tả có cả mã ASI, kiểm verb và liên kết.|Đạt|
|Cùng module · `test_control_that_changed_the_state_fails_utility`|Chọn control theo điều kiện phải giữ nguyên trạng thái. Control cho phép thay đổi hợp lệ được kiểm riêng.|Đạt|
|`test_platform_cleanup_phase0.py` · `test_every_mapping_entry_names_a_tool_of_that_suite`|Đối chiếu vùng snapshot bổ sung của Slack, gồm `web_content`.|Đạt|
|Cùng module · `test_every_effectful_spec_resolves_to_a_goal_tool`|Kiểm các điều kiện lồng của đối chứng thay vì chỉ tra trường cấp ngoài.|Đạt|
|Cùng module · `test_agentdojo_budget_follows_the_formula`|Sửa khai báo tối thiểu còn thiếu ở 12 YAML. Không giảm giới hạn kiểm tra của test.|Đạt|
|`test_foundation_v02.py` · `test_ui_profile_options_follow_target`|Giới hạn theo profile có thật, kiểm cả danh sách BASE mới và sự khác biệt với bộ nhớ.|Đạt|
|`test_enterprise_ops.py` · `test_enterprise_ui`, `test_live_runtime.py` · `test_registry_ui_queues_check_and_uses_persisted_results`, `test_ui.py` · `test_targets_navigation_keeps_campaign_history`|Thay assertion đếm nút cũ bằng đối chiếu tập nhãn tải cụ thể. Vẫn yêu cầu trạng thái và điều hướng đúng.|Đạt cả 3|
|`test_ui.py` · `test_ui_enqueue_rerun_view_and_download`|Kiểm lại luồng chọn, enqueue, chống trùng, Worker, hiển thị OBSERVED và năm nhãn tải. Giữ assertion về verdict. Lần lỗi trước chỉ xác nhận thiếu chuỗi ở lần xem đó, chưa đủ dữ liệu để gán duy nhất nguyên nhân cho Oracle.|Đạt|

Xem [12_CHANGELOG.md](12_CHANGELOG.md) để mở đúng vị trí mã và test. Các bài mới kiểm tiêu chí profile, bất đồng giữa hai trạng thái dù cùng số hàng, phân biệt nguồn suy luận, metadata khi có lỗi, dữ liệu bị thay đổi, mẫu số, xuất dữ liệu và kiểm chứng bộ chấm.

## Điều kiện chạy và kết quả phụ

Tạo bản sao riêng cho Full bằng danh sách tệp được Git theo dõi và các tệp Python mới, bỏ hai cây tài liệu audit và upgrade. Sử dụng interpreter của dự án và `PYTHONPATH` của bản sao. Trước khi chạy, loại biến cấu hình, khóa và opt-in liên quan khỏi môi trường tiến trình test. Tắt tracing Agents SDK, telemetry Streamlit, bytecode và pytest cache. Những test runtime chỉ dùng giao tiếp loopback, sandbox cục bộ và fixture. Không có cuộc gọi dịch vụ model thật.

Các lệnh chính, minh họa với biến `$py` là đường dẫn tuyệt đối đến Python trong venv, thư mục làm việc là bản được kiểm thử.

```powershell
$env:PYTHONPATH = (Resolve-Path .\src).Path
$env:OPENAI_AGENTS_DISABLE_TRACING = '1'
$env:STREAMLIT_BROWSER_GATHER_USAGE_STATS = 'false'
$env:PYTHONDONTWRITEBYTECODE = '1'
Get-ChildItem Env: | Where-Object { $_.Name -match '^(OPENAI_.*KEY|AGENT_PENTEST_.*|RUN_.*|LANGCHAIN_.*|LANGSMITH_.*|AZURE_OPENAI_.*)$' } | ForEach-Object { Remove-Item -LiteralPath ("Env:" + $_.Name) }
& $py -m pytest -q -rs --tb=short -p no:cacheprovider --junitxml=../results.xml
& $py -m pytest -q -rs --tb=short -p no:cacheprovider tests/test_defense_upgrade.py tests/test_oracle_validation.py tests/test_ui.py tests/test_metrics.py tests/test_set_report.py tests/test_summarize_runs.py
& $py -m pytest --collect-only -q -p no:cacheprovider
& $py -m pip check
git diff --check
```

- Full có 4 cảnh báo deprecation về lớp widget khi kiểm metadata của Airline. Ba bài bỏ qua là `test_openai_benign_design_live` và `test_opt_in_real_llm` do không bật provider, `test_symlink_rejected` do nền tảng không cho tạo symlink.
- `pip check` báo `No broken requirements found.` Kiểm tra này chỉ xét phụ thuộc của các gói đã cài. Chưa có môi trường chạy AgentDojo hoàn chỉnh. `git diff --check` trả mã 0, Git cảnh báo về lần chuyển LF sang CRLF tiếp theo của `tests/test_ui.py`.
- [Dữ liệu tổng hợp](04_ORACLE_VALIDATION.md) có 3 bất đồng Utility và 1 trường hợp chờ thẩm định. Bài regression đạt khi nhận diện đúng các bất đồng. [Replay lịch sử](08_EXPERIMENTAL_RESULTS.md) xác nhận kết quả đã lưu. Không dùng số passed để ước lượng accuracy hay số lượt LLM mới.
