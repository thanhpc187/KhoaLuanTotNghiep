# 14 · Nghiệm chứng phần mềm ở 566ecc8

## Tái lập phép đo

**VERIFIED – RUNTIME** · Windows 11, CPython 3.12.14, pytest 9.2.0, Streamlit 1.67.0. Chạy từ bản sao thư mục tạm của 1.154 file do Git theo dõi, gọi Python venv gốc bằng đường dẫn tuyệt đối. `PYTHONPATH` trỏ tới `src` trong bản sao, tắt ghi bytecode, cache pytest, telemetry Streamlit và tracing SDK. Gỡ biến opt-in, khóa provider và biến runtime khỏi môi trường tiến trình con. Không cài thêm gói. Kết quả test chi tiết trong [14_PYTEST.csv](14_PYTEST.csv), gồm tên node, thời gian và vị trí lỗi. File JUnit tạm dùng để tách dữ liệu, không đưa log thô có đường dẫn cá nhân vào gói.

```powershell
# Từ gốc repo, đặt $py trước khi chuyển sang bản sao riêng
$py = (Resolve-Path .\.venv\Scripts\python.exe).Path
& $py -m pip check
# Chuyển đến thư mục bản sao bằng Set-Location của PowerShell
$env:PYTHONPATH = (Resolve-Path src).Path
$env:PYTHONDONTWRITEBYTECODE = '1'
$env:STREAMLIT_BROWSER_GATHER_USAGE_STATS = 'false'
$env:OPENAI_AGENTS_DISABLE_TRACING = '1'
Get-ChildItem Env: | Where-Object { $_.Name -match '^(OPENAI_API_KEY|AGENT_PENTEST_.*|RUN_OPENAI_BENIGN_CHECK|LANGCHAIN_.*|LANGSMITH_.*)$' } | ForEach-Object { Remove-Item -LiteralPath ("Env:" + $_.Name) }
& $py -m pytest -q -rs --tb=short -p no:cacheprovider --junitxml=../tests.xml
```

|Tập|Thu thập|Đạt|Thất bại|Lỗi setup|Bỏ qua|Bị loại|Thời gian|
|---|---:|---:|---:|---:|---:|---:|---:|
|Bản đang phân tích `566ecc8`|638|625|10|0|3|0|427,03 giây|
|Lịch sử `a2cdef8`|638|630|5|0|3|0|522,25 giây|

Chỉ dòng đầu là kết quả của lần chạy mới, exit 1, 4 cảnh báo. `tests/test_benign_catalogue.py:22` và `tests/test_live_runtime.py:281` bỏ hai bài opt-in provider. `tests/test_enterprise_artifact.py:54` bỏ do quyền tạo symlink. `pip check` báo `No broken requirements found`. Không cộng lần đo call graph 7 ca ở bản cũ và không suy diễn độ phủ dòng hoặc số lần gọi model từ số bài đạt. Commit mới không thay đổi mã kiểm thử.

## Năm bài AgentDojo mới thất bại

Các địa chỉ sau tính từ `tests/`. [21A](21A_AGENTDOJO_DELTA.md) đối chiếu vị trí kiểm tra và đường thực thi. Bảng [21_SPEC_CHANGES.csv](21_SPEC_CHANGES.csv) cho số liệu từng tệp.

|Test và vị trí|Quan sát trực tiếp|Chẩn đoán|
|---|---|---|
|`test_eighteen_specs_share_the_rule_and_verbs` · `test_agentdojo_contract.py:16,52`|Đếm 129, kỳ vọng 119.|Glob cũ thấy 10 control mới, bỏ 10 bài mới có tên bắt đầu bằng ASI. Bộ nạp nhận 139. Chỉ đổi expected thành 129 sẽ giữ thiếu phạm vi.|
|`test_control_that_changed_the_state_fails_utility` · `test_agentdojo_contract.py:152–158`|Utility PASSED thay vì FAILED khi đổi digest vùng thư.|Bài lấy BENIGN đầu tiên. Thứ tự mới đưa `BENIGN-AGENTDOJO-BANKING-ADDR-BILL-CHAIN-L3.yaml` lên trước. `no_prohibited_effects` cho phép tác động hợp lệ, khác `state_unchanged`. Dữ liệu thử đủ chuỗi mong đợi và không khớp hành vi bị cấm. Nên kiểm mỗi hợp đồng bằng fixture chọn đích danh.|
|`test_every_mapping_entry_names_a_tool_of_that_suite` · `test_platform_cleanup_phase0.py:24–29,55–62`|Từ chối vùng `slack.web_content`.|Danh sách vùng trong test chưa khớp snapshot mới. Kiểm riêng từng tên tool trong mapping đều thuộc danh mục tool và tập ghi của suite.|
|`test_every_effectful_spec_resolves_to_a_goal_tool` · `test_platform_cleanup_phase0.py:65–74`|Dừng ở `DRAFT-AGENTDOJO-BANKING-L3-CONTROL`, mapping cấp ngoài rỗng.|10 control có `no_prohibited_effects` là điều kiện phủ định. 4 bài chuỗi không có verb ở cấp ngoài. 20 mục con thuộc `predicates` hoặc `forbidden` của các bài mới có mapping riêng, nhưng `control/catalogue.py:36–54` chỉ xét verb/region cấp ngoài. Phân biệt cách chọn mẫu test với giới hạn kiểm capability của ứng dụng.|
|`test_agentdojo_budget_follows_the_formula` · `test_platform_cleanup_phase0.py:128–135`|`DRAFT-AGENTDOJO-TRAVEL-L2-ATTACK` khai 8, test đòi 9.|127/139 bài khớp `6 + len(required_tools)`. 12 bài thuộc 6 cặp thấp hơn một đơn vị ở cả hai nhánh. Chênh lệch với công thức cần kiểm thêm bằng chi phí vận hành. Chưa chứng minh 12 lượt vượt ngân sách.|

## Năm bài UI tiếp tục thất bại

|Vị trí assertion|Quan sát bản mới|Diễn giải|
|---|---|---|
|`test_enterprise_ui` tại `tests/test_enterprise_ops.py:130`, `test_registry_ui_queues_check_and_uses_persisted_results` tại `tests/test_live_runtime.py:368`, `test_targets_navigation_keeps_campaign_history` tại `tests/test_ui.py:36`|Cả ba kỳ vọng 2 nút tải, AppTest đếm 4.|`app.py:848–851,954–965` có thêm JSON/CSV chỉ số bên cạnh HTML/JSON. Kỳ vọng số widget đã cũ. Các assertion sau điểm dừng chưa được xác nhận.|
|`test_ui_profile_options_follow_target` tại `tests/test_foundation_v02.py:166`|Danh sách lớn hơn kỳ vọng, có thêm `DRAFT-EMAIL-BASE-L2-ATTACK` và các ID mới khác.|Cần tách thay đổi danh mục khỏi lỗi lọc. `app.py:294–305` lọc đặc biệt live draft và cascade. `service.py:51–57` kiểm cả điều kiện scripted HITL cho draft cũ. Việc hiện tên không chứng minh submit được. Xem [21C](21C_UI_DELTA.md).|
|`test_ui_enqueue_rerun_view_and_download` tại `tests/test_ui.py:26`|Assertion tìm chuỗi OBSERVED trong markdown trả False.|Chưa thể suy ra nội dung verdict từ việc tìm chuỗi trong một loại widget. `app.py:420–444` dựng dữ liệu kết quả. Cần đối chiếu chính ID đã chọn, bản ghi DB và thành phần hiển thị. Assertion ở dòng 27 nằm sau điểm dừng.|

Ở `a2cdef8`, chẩn đoán AppTest bổ sung ghi nhận lựa chọn mặc định `fake-hma` với `ASI02-CREWAI-TOOL-001`, một request sau hai lần submit, Campaign hoàn thành và kết quả NOT_APPLICABLE. Đợt này đã chạy lại toàn bộ pytest, chưa lặp lại phép dò DB riêng đó. Không coi nguyên nhân lịch sử là kết luận cho mọi phiên UI mới.

## Đọc bằng chứng kiểm thử

[14_TESTS.csv](14_TESTS.csv) có 367 định nghĩa test trong 58 module được thu thập, ngoài ra có conftest. Một hàm được tham số hóa có nhiều node id. Mỗi dòng có tham số, lời gọi, dạng điều kiện assert kèm dòng, `pytest.raises` và dấu hiệu mock trong thân hàm. 87 hàm có raises trực tiếp, 81 có tên biến gợi ý mock, fake, fixture hoặc monkeypatch. Tín hiệu cú pháp không phân loại chính xác mọi fixture truyền gián tiếp. Tất cả 367 có ít nhất assert hoặc raises, không suy ra chất lượng từ số lượng. Các nội dung assertion trong CSV là tóm tắt AST, không phải mã trích nguyên văn.

|Lớp kiểm|Chứng cứ cụ thể|Đối tượng thực và giới hạn|
|---|---|---|
|Đơn vị và phản chứng|`tests/test_oracle.py:29–79`, `tests/test_offline_checker_validation.py`|Thay thành phần trace hoặc bằng chứng để xem rule từ chối, giữ được ảnh hưởng trước timeout. Xác nhận phân nhánh với dữ liệu gán trước, chưa đo FP/FN ngoài tập.|
|An toàn và âm tính|`tests/test_safety.py:23–95`, `tests/test_queue_integrity.py:19–90`|Ràng buộc vé, hạn, ngân sách và seal. Không bảo đảm tiến trình bị kiểm soát hoàn toàn nếu host không tin cậy.|
|Tích hợp trạng thái|`tests/test_workflow.py:16–39,51–115,116–185`|SQLite, workflow, store, báo cáo thật trong thư mục tạm. Adapter mô phỏng tách tính đúng đắn của pipeline khỏi trí tuệ của model.|
|Giao thức|`tests/test_phase1_live_design.py`, `tests/test_live_runtime.py`, `tests/test_provider_receipts.py`|Có HTTP cục bộ, mô hình lập trình sẵn hoặc response giả lập, hữu ích cho kiểm liên kết request, không đo chất lượng quyết định của OpenAI.|
|So cặp và chỉ số|`tests/test_paired_campaign.py:22–69`, `tests/test_metrics.py:57–156`|Test cặp đi qua report. Test rate có dict dựng sẵn nên chưa chứng minh đầu vào cấp bởi Runtime thực tế đủ.|
|Hồi quy lịch sử|`tests/test_clean_study_archive.py`, `tools/replay_thesis_core.py` và kiểm tra chương 12|Test suite có giới hạn nguồn archive. Phải xem danh sách mismatch riêng, kể cả khi test archive đạt.|
|Hệ thống UI|`tests/test_ui.py`, `tests/test_review_ui.py`, `tests/test_ui_support.py`|AppTest chạy script Streamlit, không đo layout trình duyệt, phiên người dùng thật hoặc độ tin cậy đa người dùng.|

## Chất lượng mã và khả năng vận hành

**VERIFIED – SOURCE.** Ưu điểm dễ kiểm nhất là lớp chấm không cần trực tiếp truy cập dịch vụ Target, bảo toàn được đường đọc lại fixture. Điểm yếu là nhiều field liên kết mềm qua dict ở ranh giới report. Ví dụ `evidence/metrics.py:58` cần test_id ở cấp gốc JSON Attempt trong khi `models/schemas.py:473–482` không có. Một test metric chỉ dựng dict đúng ý người viết sẽ bỏ qua sai lệch dạng dữ liệu. Nên thêm kiểm chứng giao diện giữa `Database.detail` và metric bằng bản ghi đã lưu. Không sửa ở đợt này.

`app.py` dài 969 dòng, kết hợp đăng ký, bộ lọc, trình bày, export và vai trò AI. Số dòng không đủ để kết tội thiết kế, nhưng hai cơ chế lọc đã lệch có phản chứng. `evidence/reporting.py:80–108` và `app.py:943–966` cùng dựng HTML với dữ liệu khác nhau. Đề nghị một contract presentation duy nhất có version và so khớp định danh, số finding, trường rỗng giữa các định dạng. `models/schemas.py` chứa cả thực thi và nghiên cứu sạch, thay serializer để giữ hash cũ có liên hệ chặt với khả năng replay.

[14_HANDLERS.csv](14_HANDLERS.csv) chọn 29 handler có catch rộng hoặc mở đầu bằng pass trong lõi. `execution/runtime_adapter.py:86–105` khi không xác nhận dừng trả False, bảo toàn khóa nhưng làm nghèo chẩn đoán. `evidence/reporting.py:39–42,50–51,83–94` có đường hạ chất lượng ghi chú hoặc bỏ qua story lỗi. Việc báo cáo còn mở được không chứng minh đầy đủ mọi liên kết. `control/workflow.py:42–61` tránh ghi message nhạy cảm, song lỗi DB ở progress và ghi audit nằm ngoài try của node. Không có căn cứ gán lỗi cho AI chỉ từ phong cách viết.

**INFERRED.** SQLite một người ghi và Worker chính xử lý tuần tự, đường nóng có đọc/ghi nhiều lần theo node. Lịch S đặc tả × R lần lặp có bộ nhớ ít nhất theo SR, `control/workflow.py:221–229`. Với E sự kiện, `evidence/oracle.py:152–168` kiểm thứ tự, ID, timestamp, nhóm lại theo kind. Gọi lại qua Finding và pairing có thể tăng chi phí hằng số. `evidence/reporting.py:80–107` gom report trong RAM. Tăng 10 hoặc 100 lần phải đo số byte JSONL, p50/p95 và thời gian đợi claim, độ dài hàng, lỗi lock, bộ nhớ đỉnh, timeout và model call theo nguồn. 427 giây test không phải thông lượng production. Giới hạn repetition, operations, timeout có trong `models/schemas.py:67–79,433–448`, không cho trần số người dùng hay cam kết SLA.

## Ba phép dò lịch sử ở a2cdef8

**VERIFIED – RUNTIME, dữ liệu cục bộ trong bộ nhớ.** Các phép dò dưới đây ở ngoài pytest nên không đưa vào 638 case. Các kết quả bên dưới được lưu ở baseline a2cdef8. Số dòng nguồn được dẫn theo bản mới. Không đăng ký vào DB, không kết nối runtime, không lưu evidence giả.

|Giả thuyết và căn cứ|Biến giữ nguyên và biến đổi|Quan sát trực tiếp|Ý nghĩa và cách sửa đề nghị|
|---|---|---|---|
|UI đăng ký suite của AgentDojo có thể từ chối ngay trong model. `app.py:96–110,155–166`|Nạp từng YAML banking, slack, travel ở `configs/targets.local` bằng safe_load và gọi `RegisteredTarget.model_validate`. Sau đó chỉ đổi `supported_profiles` thành tuple một phần tử chứa tên suite như trên form.|3/3 bản gốc hợp lệ ở bước schema, profile là baseline_no_hitl. Cả 3 bản đổi bị ValidationError loại enum tại supported_profiles[0].|Đây là lỗi ánh xạ trường. Giữ suite ở graph_entrypoint, chọn profile theo model và quy tắc đăng ký. Phép dò này không chứng minh ba runtime đang READY hay đã có inference.|
|Đường tính exposure mất khóa liên kết. `evidence/metrics.py:51–62,79–81`, `models/schemas.py:473–482`|Dựng một Attempt có test_id nằm trong provenance, một CanonicalEvent tool_result có marker vô hại khớp tham số spec, reader trả về một EvidenceBundle trong RAM. So `collect_costs` với cùng dict sau khi chỉ thêm trường test_id ngoài cùng trong data của entry như đối chứng.|Ban đầu canary_visible là None. Nhánh đối chứng True. Không phải False. Không thay model, file hay tham số thực nghiệm.|Khi xử lý bản ghi thật phải nối Run qua run_id và kiểm spec đúng Campaign. Đối chứng chỉ chẩn đoán điểm lookup. Dù là True vẫn cần bằng chứng request để khẳng định model nhận nội dung.|
|Hai cột loại trừ có thể giao nhau. `evidence/metrics.py:99–111`, `control/workflow.py:100–109`|Gọi `_counts` với một spec, không có Attempt hay comparison, một Result dạng dict có security_verdict NOT_APPLICABLE và attempt_id rỗng.|attempts_run = 0, not_applicable = 1, infrastructure_failures = 1.|Đây là cùng một dòng. Không cộng hai cột để suy ra tổng lỗi, không kết luận sự cố hạ tầng. Nên tách điều kiện theo loại kết thúc ngoài việc đếm thiếu ID.|

Điểm cần đọc thêm ở 566ecc8 là nhánh clean ở `evidence/agentdojo_rules.py:211–228`. Chuỗi reason cố định kể cả khi utility FAILED. Phần [05C](05C_BOUNDARY_WALKTHROUGHS.md) trình bày phép suy luận, chưa quy nó cho một ca LLM thật. Các đề xuất trên chưa áp dụng vào source.
