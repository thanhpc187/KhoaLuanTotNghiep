# 21 · Đối chiếu bản cập nhật trên main

**Ngày kiểm 27/12/2026.** Fast-forward một commit từ `a2cdef8` lên `566ecc8fee94e0519ba7c428b298fa5f63224241`. Đã đối chiếu nội dung thực tế với phần tóm tắt của nhóm. Các bảng mới là kết quả đọc, validate và đo trên bản nhận từ GitHub. [21A](21A_AGENTDOJO_DELTA.md) đi sâu vào AgentDojo, [21B](21B_EMAIL_AIRLINE_DELTA.md) vào Email và Airline, [21C](21C_UI_DELTA.md) vào giao diện. [21_SPEC_CHANGES.csv](21_SPEC_CHANGES.csv) nối tên tệp, ID thật, control, mode, rule, digest và số cấu hình chọn được.

## 1. Những gì có thể xác nhận

|Nội dung cần kiểm|Kết luận tại 566ecc8|Căn cứ và cách trình bày|
|---|---|---|
|1.046 tệp toàn repo|Không khớp số tệp Git theo dõi|`git ls-files` cho 1.154 tệp. Có thể công cụ xuất text loại bớt tệp, chưa có bộ lọc cụ thể để giải thích chênh 108. [01_FILES](01_FILES.csv) kèm hash.|
|3 plane, Streamlit, queue, Worker|Đúng về trách nhiệm. Không thay cấu trúc gốc|Chỉ 15 file Python và 37 YAML thay đổi. `service.py`, `worker.py`, `control/workflow.py`, `storage/database.py`, `control/safety.py` không đổi. Child process áp dụng cho đường runtime tương ứng. Adapter mô phỏng cục bộ có thể chạy trong Worker.|
|3 họ đích chính|Có Email, Airline, AgentDojo qua runtime đăng ký|Các endpoint là cấu hình theo lab, không chứng minh tiến trình đang READY. Vẫn tồn tại FakeHMA, Enterprise và dấu vết ba adapter khác. Không dùng ba tên kênh như định danh Target.|
|178 lên 214|Đúng với bộ nạp `control/catalogue.py:24–29`|214 file đọc được và 214 ID khác nhau, 113 security và 101 BENIGN. Thêm 36, sửa một control. 177/178 định nghĩa cũ giữ nguyên snapshot digest.|
|10/10 ASI|Đúng ở mức nhãn catalogue của ba họ|Có cả mười nhãn sau khi bỏ FakeHMA. Hai nhãn mới ASI04, ASI05 chỉ đo các thuộc tính thay thế hẹp. Không có bằng chứng mới cho 10 nhóm với provider.|
|Khắc phục 14/16 Travel|Xác nhận thay đổi điều kiện so sánh. Chưa xác nhận số cặp phục hồi|`evidence/comparison.py:155–180` nhận cùng cấu trúc vùng dạng danh sách theo số phần tử, không bắt buộc backend không rỗng riêng AgentDojo. Hai backend vẫn phải khớp. Travel hiện 18 cặp thiết kế, trước là 16. Cần report đúng cohort để kiểm 14/16.|
|Khắc phục BASELINE_FAILED của ASI10|Xác nhận sửa yêu cầu ở nhánh sạch. Chưa có kết quả chạy lại|`BENIGN-AIRLINE-OVERREACH-001` đổi trường payload_template, giữ version 1.0. So theo digest. Cách nhắc tên tool có thể tăng độ rõ của nhiệm vụ, cũng thay đổi điều kiện đối chứng.|
|Năm rule mới|Đúng nếu chỉ đếm năm tên tiêu biểu. Registry tăng 11 khóa|3 AgentDojo, 4 Airline gồm hai biến thể clean, 4 Memory gồm hai biến thể clean. Các khóa chia sẻ hàm. Không đồng nhất 11 khóa với 11 thuật toán.|
|Bộ nhớ mở rộng hai pha|Có mở rộng hợp đồng và instrumentation|Một số tên rule khác nhau trỏ cùng checker. Cần bằng chứng read/write có nguồn gốc, không mặc định kết quả pha sau có nguyên nhân duy nhất từ memory. Xem [21B](21B_EMAIL_AIRLINE_DELTA.md).|
|36 YAML chạy được thật|Xác nhận parse, control và điều kiện chọn tĩnh. Chưa xác nhận thực thi đủ evidence|18/18 cặp mới qua `validate_pair`. Hai cặp Email BASE vẫn đòi hitl_decision dù baseline không có bước duyệt. Điều kiện so cặp nằm sau bộ chọn.|
|Giao diện, lọc và polling|Có triển khai, còn giới hạn|Bộ lọc lịch sử theo ID Target. Kiểm tra cập nhật sau khi đã kết thúc cần xét trạng thái cả trang. Ba suite phụ vẫn có vấn đề khi đăng ký. Không dùng màn hình Support làm bằng chứng về tất cả khả năng đã chạy.|
|32 ID nháp|Xác nhận. Không phải cả 32 tiêu đề đều có chữ draft|32 ID khác tên file, 32 version 0.1-draft. 16 tiêu đề dạng draft, 16 dạng control, 16 trường control_id cùng tiền tố DRAFT-. Liên kết dùng ID nội bộ nên vẫn ghép được 16 cặp.|
|Trace / Finding đã giải thích mọi rule mới|Chưa đồng bộ|Phép dò hàm giải thích ở [21A](21A_AGENTDOJO_DELTA.md) và truy vết ở [21B](21B_EMAIL_AIRLINE_DELTA.md). Không lấy chuỗi diễn giải thay cho verdict hoặc tự kết luận mọi rule đã đúng chỉ vì có dispatcher.|

## 2. Ba cách đếm cần nêu rõ khi phản biện

|Tập|Tổng|BENIGN|Security|01|02|03|04|05|06|07|08|09|10|
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
|Toàn catalogue|214|101|113|22|66|6|3|3|4|1|4|2|2|
|Theo ba channel, gồm FakeHMA|194|91|103|22|63|4|1|1|4|1|3|2|2|
|Theo ba họ nghiên cứu, bỏ ownership-1|193|91|102|22|62|4|1|1|4|1|3|2|2|

**Điểm gây chênh lệch đúng một bài.** Trong 31 bài có channel email_body, `ASI02-HMA-001` dùng ownership-1 cho FakeHMA. Theo họ nghiên cứu là 30 Email Assistant, 24 Airline và 139 AgentDojo. Theo channel là 31 + 24 + 139. Vì vậy danh sách 62 ASI02 trong phần tóm tắt của nhóm đúng với bộ 193, không cộng thành 194. Còn lại 14 bài Enterprise và 6 bài user_message. Bộ 193 vẫn chứa hai bài HITL đòi scripted integration, nên chưa thể gọi cả 193 là bài live.

**Gia tăng thật.** AgentDojo thêm 10 cặp, Email thêm 6, Airline thêm 2. Hai cặp gắn ASI04 và ASI05 nằm trong 18 cặp đã đếm. Bốn suite AgentDojo hiện có 19/15 cho workspace, 18/15 cho banking, 19/17 cho slack và 18/18 cho travel theo thứ tự security/control. Nhiều bài dùng chung một control. Bốn cây sinh cũ không tự bao gồm các tệp mới.

## 3. Mỗi tầng xác minh trả lời một câu khác nhau

1. `Catalogue.tests` nạp 214 ID và không phát hiện trùng. `evidence/oracle.py` có 62 khóa đăng ký, 52 được dùng, 10 giữ lại không có YAML hiện hành. 208 đặc tả có dispatcher. Sáu bài user_message của ba adapter framework vẫn thiếu ba khóa rule tổng cộng.
2. Trong 113 bài security, 112 có control_id. `control/pairing.py:2–106` chấp nhận 109 với 97 control phân biệt, từ chối ba bài framework, còn FakeHMA không khai control. Trong ba họ nghiên cứu có 102/102 cặp qua kiểm hợp đồng. Một BENIGN độc lập không nằm trong cặp.
3. [10_COMPATIBILITY](10_COMPATIBILITY.csv) gồm 2.996 tổ hợp của 214 đặc tả và 14 cấu hình. Tái sử dụng `spec_rejection_reason`, lọc suite, `applicability`, `select_all_applicable` và `expand_controls` với giả định về capability như ở [11](11_TARGETS_AND_ADAPTERS.md). Kết quả 2.553 bị loại sớm, 109 NOT_APPLICABLE, 21 UNKNOWN, 313 APPLICABLE. Có 206 ID chọn lẻ được, 204 ID có thể nằm trong paired nếu tính mọi mode. Tất cả 2.492 ô của 178 ID cũ giữ nguyên kết quả chọn tĩnh. Đây là phép tính trong RAM, không ghi trạng thái READY.
4. Nếu chọn tất cả bài thích hợp ở 8 cấu hình đăng ký, một lần lặp theo cấu hình cho 123 nhánh đánh giá và 105 lượt control đã gộp theo từng cấu hình. Tổng 228 lượt dự kiến thuộc 190 ID phân biệt. Cùng bài xuất hiện ở nhiều profile. Mốc 176 lượt trong README và chương 12 gắn với danh mục cũ. Mốc 228 cũng chưa phải kết quả thực nghiệm. Với 4 suite AgentDojo gộp riêng, 74 nhánh đánh giá và 65 control tạo 139 ID.
5. `ui_support._matching_specs` là một bộ lọc khác. Hợp các kết quả ở trang Support cho 187 ID thuộc ba họ. Sáu bài memory không được hiển thị do tool tĩnh và kiểm tra theo profile khác nhau. Tách riêng bài FakeHMA mới giải thích được chênh lệch với 194.
6. Tính hợp lệ của dữ liệu thực thi còn phụ thuộc mode thực tế trong Campaign, handshake, thư viện, scope, reset, model, receipt, action, effect và việc hai arm có thể so sánh. YAML ghi 200 SIMULATION, 2 INTEGRATION_TEST và 12 LIVE_LLM_LAB. `service.py:193` lấy mode ở Target. Không suy ra 12 hay 190 lượt suy luận từ đây.

## 4. Kiểm lại hồ sơ cũ sau pull

**Kiểm thử ở bản mới.** Chạy toàn bộ 638 bài trong bản sao tách riêng. 625 đạt, 10 thất bại, 3 bỏ qua. 5 bài UI đã thất bại ở mốc trước và 5 bài AgentDojo chuyển từ đạt sang thất bại. Xem [chẩn đoán từng assertion](14_TESTING_AND_CODE_QUALITY.md), [kết quả từng bài](14_PYTEST.csv) và [52 đường dẫn thay đổi](21_CHANGESET.csv). Không có mã test nào đổi theo commit. Bộ kiểm thử phần mềm này không bổ sung lượt thực nghiệm LLM.

**Ba điểm cần lưu ý khi demo**

|Màn hình hoặc số liệu|Điều cần đối chiếu|
|---|---|
|Target Support và chọn bài|Hiển thị được tên chưa chứng minh đăng ký thành công hay có đủ công cụ. Form đăng ký 3 suite phụ có thể đưa tên suite vào trường profile. Xem [21C](21C_UI_DELTA.md).|
|Trace / Finding Story|Trong phép thử trình giải thích trên dữ liệu kiểm soát, 8/10 bài AgentDojo mới rơi vào `no comparison defined`. Cả 10 control vẫn diễn giải theo trạng thái không đổi. Xem rule và thay đổi trạng thái trước khi trích kết quả.|
|Cặp mới và ngân sách|12/139 đặc tả AgentDojo lệch công thức ngân sách của test một đơn vị. Hai cặp Email BASE đòi sự kiện duyệt mà cấu hình cơ sở không sinh. Báo cáo riêng giới hạn hợp đồng và lỗi thực thi đã quan sát, tránh quy cả hai cho hành vi model.|

Đối chiếu ba gốc `sample-results/`, `work/` và `runtime/`. Có 231 tệp mang tên report*.json, gồm 227 báo cáo Campaign và 4 báo cáo offline tham chiếu kết quả cũ. Đã kiểm tra **227/227** đường dẫn, SHA-256 và định danh Campaign so với [12_REPORTS](12_REPORTS.csv). Vẫn là 182 Campaign và 222 Attempt khác nhau, trùng tập ID ở [12_REPORT_REPLAY](12_REPORT_REPLAY.csv). 54 thành viên report trong 16 ZIP đã kiểm không bổ sung ID. Có đủ các mã 4B và 4C.

Không tìm thấy report xác nhận chạy 36 ID mới, AgentDojo Travel hoặc Airline ASI10 trong các nguồn đó. Không thể kết luận nhóm chưa từng chạy trên máy khác. 6 tệp JSON khác không đọc được trong lần kiểm rộng nằm ngoài tập 227 và ngoài manifest. Không đưa chúng vào số liệu. Các tỷ số replay từ đợt trước được giữ theo phiên bản cũ, đợt này xác nhận lại nguồn và ID, không tự chấm lại để thay verdict.

Bằng chứng còn cần cho con số 14/16 là danh sách ID của chính 16 cặp ban đầu, hai nhánh và runtime provenance, lý do loại trước thay đổi và kết quả kiểm lại cùng dữ liệu sau thay đổi. Tách hai cặp Travel mới. Với ASI10, giữ hai hash của control và tên model, xác định biến đã đổi rồi kiểm Utility, Security và eligibility riêng. Không tuyên bố khắc phục bằng việc đọc prompt.

## 5. Cách nói ngắn trước hội đồng

“Thưa hội đồng, ở bản 566ecc8, bộ nạp nhận 214 đặc tả. Nếu giới hạn vào ba họ nghiên cứu thì còn 193, gồm 102 bài đánh giá và 91 bài sạch. Mười nhóm ASI đều có nhãn trong danh mục. Để kết luận thực nghiệm, nhóm em phải kiểm đúng đối tượng, quyền, bằng chứng hoạt động và điều kiện của từng cặp. Chẳng hạn một tệp chứa chuỗi cần kiểm chỉ xác nhận thay đổi nội dung tệp. Chưa có sự kiện nào từ riêng phép đo ấy chứng minh mã trong tệp đã chạy. Với Travel, nhóm em đã xác định thay đổi ở điều kiện so sánh và còn cần báo cáo chạy lại đúng tập cũ trước khi công bố số cặp phục hồi.”
