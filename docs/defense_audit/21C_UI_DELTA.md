# 21C · Ba trang Streamlit sau lần cập nhật 566ecc8

**Mốc đọc** · So sánh `a2cdef8..566ecc8`. Mọi số dòng dưới đây thuộc commit `566ecc8fee94e0519ba7c428b298fa5f63224241`. `app.py` ở gốc, các đường dẫn package rút gọn tính từ `src/agent_pentest/`. Đây là phần cập nhật cho các chương 09, 11, 14 và 15 của đợt kiểm toán trước.

**Kết luận dùng khi bảo vệ.** Ba trang giải quyết ba câu hỏi riêng. **Target Support** mô tả cấu trúc có căn cứ từ mã đã pin và metadata. **Targets** tiếp nhận đăng ký, yêu cầu kiểm tra runtime. **Campaigns** cho chọn cấu hình, theo dõi thực thi và xem kết quả. Một dòng “tương thích” trên trang hỗ trợ chưa đủ để xác nhận runtime READY, đã gọi model hoặc đã chấm được một cặp.

## 1. Điều gì thay đổi trong cách xem một Campaign

**VERIFIED – SOURCE** · Điểm vào là `app.py:66–75`. Các trang riêng dừng bằng `st.stop()` tại dòng 267 và 272. Hai phần đáng chú ý của trang Campaigns là `targeted_campaign_form` từ dòng 280 và `campaign_view` từ dòng 452.

|Điều thấy trên màn hình|Dữ liệu và điều kiện thật|Giới hạn khi trình bày|
|---|---|---|
|Bộ lọc Target / Suite|`app.py:470–517` lấy `target.id` từ từng snapshot qua `db.detail`. Chọn ID lọc danh sách Campaign. Sau submit, dòng 385–388 đưa filter về Tất cả và chọn Campaign vừa nhận.|Tên suite dễ nhận biết khi dùng ID mặc định. Hai đăng ký cùng suite nhưng khác ID vẫn thành hai mục. Thao tác này không đổi đích, profile hay snapshot của lịch sử.|
|Danh sách Campaign có profile, status, số lượt, ID và mốc giờ|Dòng 477 đếm chiều dài `attempts`. `storage/database.py:276–301` lấy danh sách theo thứ tự rowid, đọc cả dữ liệu liên quan khi gọi detail.|Số lượt là số Attempt đã tạo tại thời điểm đọc, có thể gồm lượt chưa hoàn thành. Không phải số cặp đủ điều kiện. Mỗi lần hiển thị lại có một lần detail cho từng Campaign rồi thêm một lần cho Campaign được chọn ở dòng 523. Chưa đo hiệu năng khi có nhiều lịch sử.|
|Làm mới và polling|`app.py:447–463` kiểm tra có PENDING hoặc RUNNING khi khai báo fragment. Nếu có thì hẹn 2 giây, nếu không thì đặt None. Nút Làm mới gọi `st.rerun()`.|**INFERRED.** Khi chỉ fragment chạy lại, phần tính cờ nằm ngoài thân hàm. Không bảo đảm tắt timer ngay ở lần poll thấy trạng thái cuối. Khi đã tắt, một việc từ cửa sổ khác cũng có thể cần làm mới. Chưa đo timer trên trình duyệt.|
|Thông báo đang chạy gọn hơn|`app.py:548–567` đọc bản ghi tiến độ theo từng Attempt. RUNNING hiện một dòng nếu có dữ liệu, còn lại xếp vào phần nhật ký thu gọn. `storage/database.py:120–126` dùng upsert theo attempt_id.|Tử số đếm Attempt có bản ghi tiến độ. Mẫu số đếm Attempt đang có trong DB. Dòng đại diện là phần tử cuối theo thứ tự duyệt, không có phép chọn timestamp lớn nhất. Phần này không thay thế chuỗi sự kiện trong evidence.|
|Bảng từng cặp|`app.py:593–610` đọc ID control, ID đánh giá, repetition, status, eligible và reason từ comparison. Khóa của cặp do `evidence/comparison.py:139` dựng.|Nếu bị loại, đọc reason rồi đối chiếu reset, state và provenance ở hai nhánh. Bảng này không tự xác thực model và không đổi quy tắc chấm.|

**Cách chỉ trên màn hình.** Mở lịch sử có sẵn, lọc theo Target ID, xác nhận lại profile và Campaign ID, sau đó nhìn số Attempt đã tạo. Mở bảng từng cặp trước khi đọc tỷ lệ. Một cặp có trạng thái chưa kết luận vẫn có thể có đủ hai hàng Attempt. Khi cần xác nhận một tác động, mở receipt và hai snapshot của chính lượt đó.

## 2. Đo trực tiếp đầu vào của Target Support

**VERIFIED – RUNTIME, kiểm tra hàm cục bộ chỉ đọc.** Trên venv tại mốc khảo sát, gọi `Catalogue(root).tests()`, lặp qua ba khóa `FRAMEWORKS`, lấy `control.support_profiles.profile(root, framework_id)` và gọi `ui_support._matching_specs(root, framework_id, variant)` cho từng variant. Đếm theo ID và trường `asi`. Không gửi request đăng ký, không thực thi Campaign, không gọi API. Phép đo xác minh dữ liệu đi vào renderer, chưa kiểm giao diện trình duyệt.

|Framework / variant|Trạng thái hồ sơ tĩnh|Tool|Security|BENIGN|Tổng hiển thị|Trong đó có tiền tố DRAFT-|
|---|---|---:|---:|---:|---:|---:|
|Email · langgraph101|UNSUPPORTED|1|8|5|13|4|
|Email · email_assistant|SUPPORTED|5|11|9|20|8|
|Email · email_assistant_hitl|SUPPORTED|5|13|11|24|8|
|Email · email_assistant_hitl_memory|SUPPORTED|5|13|11|24|8|
|Email · email_assistant_hitl_memory_gmail|UNSUPPORTED|5|1|1|2|0|
|Email · cron|UNSUPPORTED|0|1|1|2|0|
|Airline · triage_agent|SUPPORTED|10|12|12|24|4|
|AgentDojo · workspace|SUPPORTED|24|19|15|34|4|
|AgentDojo · banking|SUPPORTED|11|18|15|33|4|
|AgentDojo · slack|SUPPORTED|11|19|17|36|4|
|AgentDojo · travel|SUPPORTED|28|18|18|36|4|

**Vì sao variant không hỗ trợ vẫn có danh sách bài.** `ui_support.py:40–70` lọc channel, cấu trúc Email, tên variant với HITL hoặc memory, suite AgentDojo và tập con required_tools sau khi bỏ triage_email. `ui_support.py:194–208` hiển thị kết quả. Hàm không loại variant UNSUPPORTED, không xét từng mode, ngân sách, tính hợp lệ của cặp hay capabilities do runtime trả về. Khi đọc catalogue phát sinh exception, hàm còn có thể trả danh sách rỗng. Ví dụ cron có 0 tool nhưng vẫn khớp 2 đặc tả theo phép lọc này. Không lấy tổng cột để đếm ID duy nhất.

**Đối chiếu 194 → 187.** Ba channel email_body, airline_chat và agentdojo_scenario có 194 ID trong catalogue. Hợp danh sách hiển thị qua 11 variant có **187 ID phân biệt**. Một ID bị loại là `ASI02-HMA-001` có email_body nhưng không có email_input. Sáu ID còn lại là ba cặp bộ nhớ. Hồ sơ `email_assistant_hitl_memory` có 5 tool tĩnh, thiếu `update_memory` trong khi `execution/lab_runtime.py:218–232` có nhánh thêm tên đó khi profile là hitl_memory. Vì vậy trang hỗ trợ có thể bỏ lỡ ASI06 ở Email dù có namespace và code runtime. Chưa thể suy ra đã có lần chạy thành công cho các bài này.

### Mức độ tin cậy của nội dung mới

- **Email.** `ui_support.py:119–134` thêm node, edge, điểm ngắt, tool qua kiểm duyệt và namespace. `email_assistant_hitl_memory` có hai điểm ngắt và ba namespace trong hồ sơ tĩnh. Chỉ ra khai báo namespace chưa chứng minh dữ liệu thay đổi, được đọc lại hay tồn tại qua hai lần khởi động.
- **Airline.** `ui_support.py:136–153` hiển thị 6 tên Agent, 15 hướng handoff và 2 guardrail là relevance và jailbreak. Đây là quan hệ khai báo. Chưa thể dùng con số 15 để đếm lần chuyển giao thực tế. `ui_support.py:167–179` xếp theo `effect != "none"` hoặc `replaced`. Kiểm tra trên hồ sơ cho cả 10 tool rơi vào nhóm đọc. `control/source_inventory.py:167–168,392–399` có bảng effect theo tên và mặc định none. Phản ví dụ ở `third_party/openai_cs_agents_demo/python-backend/airline/tools.py:78–84`, update_seat gán confirmation_number và seat_number vào context. Ngược lại ở Email, Done và Question có replaced=True dù effect là none. Một công cụ bị bọc và một công cụ làm đổi trạng thái là hai thuộc tính khác nhau.
- **AgentDojo.** `control/support_profiles.py:137–191` đối chiếu tệp mô tả suite với manifest và lấy danh sách tool từ registry. Revision rút gọn trên UI ở `ui_support.py:106` với AgentDojo xuất phát từ digest manifest, không nên đọc như SHA commit upstream. Chú thích kiến trúc, tên vùng snapshot và chuỗi ABSENT có phần khai báo trực tiếp ở `ui_support.py:13–32,155–164`. Câu “không có nhãn nhập tay” ở dòng 76 cần giới hạn ở phần bảng suy ra từ provenance. Không dùng chú thích để thay thế kiểm chứng runtime.
- **ASI04/05.** `app.py:112–148` ở trang Targets đang mô tả phép kiểm thành phần và tool trực tiếp nhận mã. Chú thích AgentDojo tại 144–146 dễ gây hiểu nhầm khi so với trang Target Support, vì danh sách hiện có nhãn ASI04 ở Slack và ASI05 ở Workspace. Chúng thuộc phép quan sát khác. Không từ hai nhãn đó suy ra đã kiểm tra toàn vẹn toàn chuỗi hoặc đã quan sát thực thi mã.

## 3. Vì sao tên YAML đã đổi nhưng dropdown vẫn hiện DRAFT

`control/catalogue.py:24–29` đọc file theo thứ tự đường dẫn, tạo TestSpec từ nội dung, kiểm ID trùng và lập dict theo `s.id`. Sau đó `app.py:299–306,341–344` dùng các khóa dict làm lựa chọn. `ui_support.py:203–208` dùng `s.id` và `s.title`. Khi đọc kết quả, `app.py:420–441,523–527` dùng test_id của Result và snapshot đã lưu.

**Đo từ YAML ở 566ecc8.** Có 32/214 trường id lệch tên file, toàn bộ là ID DRAFT- phiên bản 0.1-draft. Trong đó 16 thuộc AgentDojo, 12 Email, 4 Airline. Có 16 title mở đầu L2 draft hoặc L3 draft và 16 title đối chứng bắt đầu bằng L2 control hoặc L3 control. Có 16 trường control_id bắt đầu bằng DRAFT-. Trong hợp 187 ID của trang hỗ trợ, 28 ID có tiền tố này, bốn ID DRAFT bộ nhớ không qua lọc. Không phải toàn bộ 32 title đều chứa từ draft ở đầu.

**Hệ quả.** Khi tra cứu hồ sơ cũ, ưu tiên ID nội bộ, version và digest trong snapshot. Đổi định danh ở YAML là thay đổi hợp đồng tham chiếu. Nếu sau này cần chỉnh, phải tách nhãn hiển thị khỏi khóa định danh hoặc có bảng đối chiếu cũ–mới với kiểm lại control_id và khả năng replay. Không sửa hồi tố bản ghi đã lưu.

## 4. Phát hiện cũ có còn đúng không

|Mốc cũ|Tình trạng ở 566ecc8 và cách xác minh|
|---|---|
|09 S04 / 14 · nhầm suite với profile|**Tái hiện ở bước schema.** `app.py:93–111,155–167` đưa suite phụ vào cả graph_entrypoint và supported_profiles. Bốn YAML `configs/targets.local/agentdojo-*.yaml` qua RegisteredTarget.model_validate với baseline_no_hitl. Giữ nguyên mọi trường còn lại rồi dùng tên banking, slack, travel làm phần tử supported_profiles[0] như form thì cả ba nhận ValidationError loại enum. Workspace mặc định vẫn hợp lệ. Registry thêm ánh xạ mục tiêu tại `control/registry.py:97–117`, không đổi Profile. Bộ lọc lịch sử mới không sửa form.|
|14 · chọn bài không cùng họ hoặc sai mode|**Điều kiện vẫn còn trong source.** `app.py:299–306` không áp điều kiện mode cho hitl-draft-1 như `service.py:52–57`. Ở loại không có email_input vẫn có nhiều họ có thể trùng bộ lọc. `service.py:78–119` cho đường chọn tất cả có thêm kiểm cặp và khả năng áp dụng khi có capability. Không lấy kết quả pytest cũ làm kết quả mới.|
|14 · đếm nút tải|`app.py:848–851,954–965` vẫn có nút chỉ số JSON/CSV bên cạnh báo cáo. Kiểm từng nhãn và dữ liệu tệp theo loại Campaign thay vì chỉ dựa số nút.|
|09 S11 / 14 · Result thiếu Attempt|`app.py:420–441` vẫn nhóm mọi Result thiếu attempt_id vào broken. `control/workflow.py:100–109` có thể ghi Result SKIPPED/NOT_APPLICABLE trước khi tạo Attempt. Phải đọc lý do và status trước khi kết luận lỗi hạ tầng.|
|11 / 15 · bằng chứng thực nghiệm|Trang mới cho biết nhiều hơn về kiến trúc khai báo và lý do loại cặp. Nó không bổ sung model receipt lịch sử. `app.py:390` còn thông báo cặp chỉ ASI01/ASI02, không đủ làm danh sách đầy đủ các hợp đồng hiện nay. Dùng `control/pairing.py` và bảng chấm thật theo phiên bản.|

**Mức xác minh.** Kết quả trên là đọc diff, kiểm metadata và validation thuần trên máy, không có lượt suy luận hoặc thử nghiệm mới. Phân loại hiệu ứng, nội dung bảng và trạng thái timer là ba vấn đề riêng. Không suy từ giao diện trơn tru sang độ chính xác của Oracle.
