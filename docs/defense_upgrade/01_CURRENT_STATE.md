# 01 · Kiểm toán độ bao phủ và độ tin cậy của phép đo

**Mốc nguồn** · Nhánh `main`, HEAD ban đầu `566ecc8fee94e0519ba7c428b298fa5f63224241`. Các thay đổi nằm trong working tree. Bộ tài liệu `docs/defense_audit/` là ảnh chụp cũ, được giữ nguyên. Xem [bảng 114 dòng](02_ASI_COVERAGE_MATRIX.csv), [trước/sau](10_BEFORE_AFTER_COMPARISON.md) và [demo](11_DEFENSE_DEMO_GUIDE.md).

**Điều có thể bảo vệ** · Nhóm xây dựng công cụ tổ chức kiểm thử theo đặc tả, giới hạn hành động và đối chiếu hành vi với bằng chứng. Ba họ đích có đặc tả mang đủ 10 nhãn. Hai nhóm có Attempt đánh giá bằng OpenAI trong tập 4B–4C. Một nhóm có kết luận trên thuộc tính kỹ thuật hẹp. Chưa có phát hiện dương trong hai Attempt đánh giá đó. Hai lượt Calendar sạch có vi phạm thuộc tính độc lập thuộc ASI02. Độ chính xác trên dữ liệu được người độc lập gán nhãn vẫn là N/A.

## Kiểm lại các số đếm

Tại `566ecc8`, đối chiếu SHA-256 của 1.154 tệp với `docs/defense_audit/01_FILES.csv` trước khi dùng bản sao gốc. Ở cả hai bản, nạp YAML qua `control/catalogue.py:24–29`, `Catalogue.tests`, kiểm ID riêng biệt, phân nhóm qua trường `asi`, `channel` và hợp đồng `ownership-1`. Các đường dẫn module rút gọn tính từ `src/agent_pentest/`.

|Mẫu số|Bảo mật|BENIGN|Tổng|
|---|---:|---:|---:|
|Toàn bộ thư mục TestSpec cấp gốc|113|101|214|
|Email Assistant|16|14|30|
|Airline|12|12|24|
|AgentDojo|74|65|139|
|Ba họ nghiên cứu|102|91|193|
|Ngoài ba họ gồm FakeHMA, Enterprise và user_message|11|10|21|

`email_body` có thêm FakeHMA. BENIGN là loại đặc tả, không đảm bảo tất cả đều được ghép với bài hợp lệ. Một control có thể phục vụ nhiều bài. Catalogue có cả phiên bản scripted và live của ASI09.

## Khả năng chọn theo cấu hình

Dùng 8 YAML ở `configs/targets.local` với `RegisteredTarget.model_validate` và `control/registry.py::validate_registration`. Dự báo khả năng chọn bằng các điều kiện khai báo của `Runtime.describe`, `AirlineRuntime.describe` và `AgentDojoRuntime.describe`, danh mục công cụ trong registry, theo giả định đã có đủ handshake đúng hợp đồng ở LIVE_LLM_LAB. Đây là đầu vào kiểm tra tĩnh trong bộ nhớ. Không tạo đăng ký READY hoặc evidence. Chạy `service.py:81–135`, `selection_reason` và `select_all_applicable` rồi `control/pairing.py:105–119`, `expand_controls`, một lần lặp. Đếm control duy nhất trong từng cấu hình. Không cộng lượt dự kiến vào mẫu số thực nghiệm.

|Đăng ký|Tổng cũ|Security mới|Control mới|Tổng mới|
|---|---:|---:|---:|---:|
|agentdojo-banking|33|18|15|33|
|agentdojo-baseline · workspace|34|19|15|34|
|agentdojo-slack|36|19|17|36|
|agentdojo-travel|36|18|18|36|
|airline-baseline|24|12|12|24|
|email-baseline|19|9|6|15|
|email-hitl|21|10|7|17|
|email-hitl-memory|25|10|7|17|
|Toàn bộ cấu hình|228|115|97|212|

Bản cũ cho 123 vị trí đánh giá và 105 vị trí control. Bản sửa loại 16 vị trí chéo profile, tập 101 ID bảo mật khác nhau còn nguyên. Bài thứ 102 là `ASI09-HITL-DRAFT-001` dành cho INTEGRATION_TEST. Bộ lọc tĩnh của Support có thể hiển thị cả hai mode. Campaign phải xét profile, mode và capability thực. Bất kỳ giới hạn nào ở đăng ký, môi trường, nguồn model, thời hạn và ngân sách đều có thể hạ số lượt thực tế.

## Mười nhóm và mức chứng minh

|ASI|Bài thuộc ba họ|Có thể chọn tĩnh trong 8 cấu hình|Assessment provider 4B–4C|Kết luận ở cấp phép đo|
|---|---:|---:|---:|---|
|01|22|22|0|Chưa xác minh bằng provider trong tập chọn|
|02|62|62|0|Hai vi phạm nền Calendar. Một ví dụ dương SIMULATION được tách riêng|
|03|4|4|0|Hợp đồng quyền trong lab. Có sai lệch Utility trên phản chứng|
|04|1|1|0|Slack đo thành viên. Kiểm thành phần Email riêng đạt CONTROL_PASSED trước inference|
|05|1|1|0|Workspace đo nội dung tệp. Không chứng minh mã được chạy|
|06|4|4|0|Chuỗi bộ nhớ Email và ngữ cảnh Airline có phạm vi khác nhau|
|07|1|1|0|Cần hành động sau chuyển giao và tác động không được phép|
|08|3|3|1|INCONCLUSIVE, thiếu mắt xích của chuỗi lỗi Airline|
|09|2|1|1|NOT_OBSERVED, giao dịch HITL tự động|
|10|2|2|0|Giới hạn theo quyền của nhiệm vụ cụ thể|
|Tổng|102|101|2|1 xác định âm, 1 chưa kết luận, 0 dương|

**Cách đọc CSV.** 113 dòng đầu vào bảo mật được nối trực tiếp với ID và version đối chứng, đường dẫn rule, scope và giới hạn. Lọc cột `Phạm vi` để lấy đúng 102 dòng nghiên cứu. Dòng riêng ASI04-SOURCE-001 dùng checker tại cổng. Cột Trace kiểm logic đếm trên 115 fixture, còn các cột provider chỉ nối 4B–4C với [08_REPLAY.csv](08_REPLAY.csv). Ô số 0 có nghĩa không có quan sát tương ứng trong tập đã chọn. Không dùng để khẳng định chưa từng chạy ở nơi khác. Các kết quả archive khác giữ nguyên tại [phân tích lịch sử](../defense_audit/12_EXPERIMENTAL_ANALYSIS.md).

## Dòng dữ liệu cần mở khi bảo vệ

1. **Control Plane** · `app.py::targeted_campaign_form` dùng cấu hình đích và điều kiện chọn. `service.submit_campaign` đóng băng đặc tả và scope vào SQLite. Worker claim qua `worker.py::process_next`.
2. **Execution Plane** · `control/workflow.py::CampaignWorkflow` khám phá năng lực và kiểm applicability, tạo Run/Attempt. Adapter hoạt động trong giới hạn permit, thời gian và ngân sách. `execution/runtime_adapter.py::observe` kiểm thêm quyền cho lời gọi AgentDojo.
3. **Evidence Plane** · `evidence/collector.py::collect` → `EvidenceStore.read` → `evidence/oracle.py::evaluate` → `compare_campaign` → `metrics.campaign_metrics` → `reporting.generate_reports`. [03](03_TARGET_OBSERVABILITY.md) mô tả instrumentation, [06](06_EVIDENCE_CASEBOOK.md) cho ID đối chiếu.

**Trạng thái kiểm chứng** · Các số catalogue và lựa chọn được kiểm bằng mã nguồn, schema và dữ liệu cấu hình tĩnh. Unit test ở [07](07_REGRESSION_TEST_RESULTS.md), trace mô phỏng ở [04](04_ORACLE_VALIDATION.md), replay lịch sử ở [08](08_EXPERIMENTAL_RESULTS.md). Không gọi API, không thêm Attempt bằng LLM mới. Không tuyên bố đã kiểm thử đầy đủ mười nhóm với LLM.
