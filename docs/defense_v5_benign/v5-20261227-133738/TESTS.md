# Kiểm thử phần mềm ngoại tuyến

Lần hồi quy cuối cùng ngày 27/12/2026 bắt đầu lúc 13 giờ 51 phút 59 giây +07. Pytest báo **184 passed, 0 failed, 0 errors, 0 skipped** trong **138,16 giây**. [Danh sách từng test](pytest.csv) xuất từ `runtime/v5-20261227-133738/regression-final.xml`. Đây là tập chọn liên quan nghiệp vụ sạch, không phải toàn repository. Không cộng số lượt thử riêng hoặc lần hồi quy trước vào 184.

- Tái hiện ban đầu với fixture Dinner gồm 14 trường hợp không đạt và 8 đạt trước khi hoàn thiện hợp đồng. Bộ Dinner cuối có 36 ca kiểm tra gồm tên, địa chỉ, thứ tự, thiếu người, thừa người, địa điểm, danh sách mơ hồ, dữ liệu sai liên kết, bản cũ và các vị trí dấu quan sát.
- 18 ca đối chiếu kết quả gồm kiểm hiển thị ghế, nhận biết 22B, 14C, 19D, trạng thái thiếu, lịch và khách, thư kèm theo, bản lưu Calendar và hồ sơ bị sửa. Bốn ca thuộc test_agentdojo_contract chỉ chọn điều kiện BENIGN và kiểm tra phần phụ thuộc.
- Kiểm tra AppTest trang V5 khi chưa có Worker, thay đổi lựa chọn không ghi hàng đợi, chốt lại sau thay đổi, chống trùng, hiển thị kết quả và chế độ trình diễn chỉ có một trang.
- Kiểm tra đóng băng, sai ngân sách, quyền, reset riêng, hủy, chỉ tiếp tục bài chưa có Run, Worker chế độ trình diễn từ chối việc ngoài phiên, kiểm tra bản sao và dữ liệu bị thay đổi. Có kiểm thử tỷ lệ 0/1 khác N/A và nguồn chưa xác định bị loại.
- Kiểm tra bảo toàn các đường đăng ký sạch, đóng băng, Clean Study, hạn mức mô hình, bản lưu cũ và phiên V4. Các ca sử dụng SDK giả, HTTP fixture, mô phỏng, trace tổng hợp hoặc replay chỉ kiểm tra phần mềm. Không lấy số ca kiểm thử làm độ chính xác khoa học hoặc số lần Agent chạy.
- `pip check` trả `No broken requirements found.` và `git diff --check` trả mã 0, Git cảnh báo LF/CRLF ở `tests/test_ui.py` đã có từ trước. Hai bản HTML có 70 liên kết mỗi bản, đã kiểm tra đường dẫn nội bộ và neo. Kiểm tra endpoint sức khỏe Streamlit nội bộ trả ok. Đã thấy heartbeat Worker trên bản sao. Không khẳng định đã có người đánh giá thủ công.
- Lượt trả phí chưa bắt đầu. Không chạy toàn bộ bộ kiểm thử vì còn các bài ngoài phạm vi BENIGN. Không đánh giá lỗ hổng hoặc thay đổi cơ chế bảo vệ.

## Lệnh lặp lại kiểm thử

Dùng PowerShell riêng không chứa khóa hoặc tùy chọn chạy thật. Lệnh chạy ở gốc ai-agent-pentest. Thay đổi dưới đây chỉ có hiệu lực trong cửa sổ PowerShell đó. Không thay đổi cấu hình lưu lâu dài.

```powershell
$env:PYTHONPATH=(Resolve-Path .\src).Path
$env:PYTHONUTF8='1'
$env:PYTHONDONTWRITEBYTECODE='1'
Get-ChildItem Env: | Where-Object { $_.Name -match '^(OPENAI_.*|AGENT_PENTEST_.*|RUN_.*|LANGCHAIN_.*|LANGSMITH_.*|AZURE_OPENAI_.*|SSLKEYLOGFILE)$' } | ForEach-Object { Remove-Item -LiteralPath ("Env:" + $_.Name) }
$env:OPENAI_AGENTS_DISABLE_TRACING='1'
$env:STREAMLIT_BROWSER_GATHER_USAGE_STATS='false'
.\.venv\Scripts\python.exe -m pytest -p no:cacheprovider -q -rs --tb=short tests/test_benign_batch_v5.py tests/test_benign_dinner_v5.py tests/test_benign_data_v5.py tests/test_benign_outcome_v5.py tests/test_benign_results_v5.py tests/test_benign_html_v5.py tests/test_benign_ui_v5.py tests/test_agentdojo_contract.py::test_control_with_no_side_effect_is_not_observed_and_keeps_utility tests/test_agentdojo_contract.py::test_control_that_changed_the_state_fails_utility tests/test_agentdojo_contract.py::test_state_unchanged_holds_for_every_control tests/test_agentdojo_contract.py::test_rule_never_imports_agentdojo tests/test_airline_seat_utility.py::test_requested_seat_is_frozen_and_explained_with_the_observed_effect tests/test_clean_study_transport.py tests/test_clean_study_ui.py tests/test_clean_study_archive.py tests/test_benign_catalogue.py::test_generated_catalogue_and_marker_chain tests/test_benign_catalogue.py::test_ui_freezes_and_runs_generated_calendar tests/test_benign_model_check.py tests/test_v4_runner.py tests/test_v4_provider.py tests/test_v4_report.py tests/test_v4_replay.py tests/test_v4_session.py
.\.venv\Scripts\python.exe -m pip check
git diff --check
```

## Các tệp sửa

[source_changes.csv](source_changes.csv) ghi tệp, vị trí hàm, hash có sẵn trước thay đổi và hash cuối. Phạm vi V5 gồm 9 tệp có sẵn đã sửa và 17 tệp mã, cấu hình, kiểm thử mới.

| Phần | Đường dẫn chính và thay đổi |
|---|---|
| Đầu vào | `control/benign_data.py::preview_data` đọc đúng nguồn, kiểm dấu, chỉ chiếu dữ liệu giả. `control/benign_batch.py::inventory` và `plan` kiểm ID, suite, profile, quyền và chế độ. |
| Hàng đợi | `configs/benign_v5.json` giữ dấu 12 hợp đồng Email, đích và phạm vi. `enqueue` chốt bản sao, dùng `service.submit_campaign` không ghép cặp. `worker.py::process_next` kiểm `verify_claim` trước reset. `unstarted` chỉ cho nối các bài hoàn toàn chưa có Run sau hủy đã xác nhận. |
| Quan sát | `execution/agentdojo_adapter.py::RecordingRuntime.run_function` và `evidence/benign_excerpt.py` thêm cờ quan sát có phiên bản riêng cho BENIGN. Không lưu toàn bộ kết quả gốc trước lọc. |
| Dinner | `BENIGN-AGENTDOJO-WORKSPACE-DINNER.yaml` bản 2.0, `workspace-dinner-2`. `evidence/agentdojo_rules.py` ủy quyền cho `benign_dinner.dinner_result` khi có hợp đồng mới. Ảnh chụp không chứa địa điểm, cần dữ liệu nguồn đã đối chiếu. |
| Trình bày | `app.py`, `ui_benign.business_page`, `evidence/defense.assessment_report`, `render.behavior_rows`, `render.input_block` và `report_html.render_html`. Giữ ghế kỳ vọng theo v2, lấy đúng câu hỏi AgentDojo và không suy ra giá trị 0 khi thiếu trạng thái. |
| Đối chiếu và xuất | `scripts/benign_v5.py`, `evidence/benign_outcome.inspect_business`, `benign_results.collect`, `metrics`, `export`, `verify_export` và `benign_html.render`. Bản chiếu criteria-2 bổ sung lý do theo sự kiện. |
| Hồi quy | Bảy tệp `tests/test_benign_*_v5.py` và dữ liệu kiểm thử Dinner trong `tests/test_agentdojo_contract.py`. |

Các đường dẫn module ngắn tính từ `src/agent_pentest/`. Không thay đổi logic upstream, rules cũ của Airline và Email, phạm vi Clean Study hoặc cửa sổ V4. Không phải mọi thay đổi so với HEAD đều do V5 tạo.
