# 10 · Đối chiếu trước và sau nâng cấp

Mốc trước là commit `566ecc8` và [kết quả kiểm toán ban đầu](../defense_audit/21_UPDATE_VERIFICATION.md). Mốc sau là bản làm việc trong thư mục dự án. Xem [định vị hàm theo số dòng](12_CHANGELOG.md) và [hồ sơ các lần chạy pytest](07_REGRESSION_TEST_RESULTS.md).

|Phần kiểm tra|Trước|Sau|Căn cứ|Giới hạn|
|---|---|---|---|---|
|Quy mô|214 TestSpec, 193 thuộc ba họ|Giữ nguyên 214 và 193. Có 102 bài bảo mật thuộc ba họ, bao phủ 10 nhãn|[Danh mục và đối chứng](02_ASI_COVERAGE_MATRIX.csv)|Nhãn mô tả chủ đề, cần xem thuộc tính đo thật|
|Chọn theo profile|228 lượt lý thuyết, lẫn các cấu hình Email khác nhau|212 vị trí cho một lần lặp, gồm 115 đánh giá và 97 đối chứng. 16 vị trí bị loại do profile|[Kiểm lại tám cấu hình](01_CURRENT_STATE.md), `service.selection_reason`|Giả định capability đúng khai báo của từng runtime. Chỉ có 101 ID đánh giá riêng biệt trong dự báo LIVE|
|Định danh|32 ID DRAFT không trùng tên tệp, control cũ và phiên bản ASI10 bị sử dụng lại|Đồng bộ ID, version, control. Control Airline ASI10 lên 1.1. Nội dung đầu vào có hash đối chiếu|[35 tệp](12_TESTSPEC_MIGRATION.csv)|Replay bằng snapshot gốc. Không đổi tên trong báo cáo cũ. Danh sách chọn thủ công chứa ID cũ cần đối chiếu bảng chuyển đổi|
|Quyền và điều kiện Email|Hai cặp BASE yêu cầu sự kiện HITL không phát sinh|Bỏ yêu cầu quan sát HITL ở đúng bốn YAML cho BASE, khóa profile cho 12 YAML. Giữ chính sách thực thi|`catalogue.profile_constraint`, `tests/test_catalogue_upgrade.py`|Không suy ra hễ có profile là có thao tác duyệt thật|
|Chi phí thao tác|12 bài AgentDojo lệch ngân sách tối thiểu|Đồng bộ công thức `6 + len(required_tools)` trên các bài lệch|`tests/test_platform_cleanup_phase0.py`|Ngưỡng tĩnh không ước lượng chính xác chi phí model|
|So sánh cặp|Cùng số hàng có thể che khuất dị biệt dữ liệu. Tên mode không xác minh được nguồn|Đối chiếu nội dung trạng thái đã chiếu, digest khi reset và liên kết tín hiệu provider, kiểm thêm trường nhiệm vụ của cặp|`evidence/comparison.py`, `tests/test_defense_upgrade.py`|Chỉ xét trường quan sát được. Chưa đo lại tỷ lệ các cặp Travel. Cặp cũ thiếu receipt có thể không đủ điều kiện|
|Theo dõi model AgentDojo|Thiếu dấu nối request và phản hồi ở client|Quan sát SDK, giữ nguyên đối tượng trả về, ghi digest, định danh, model và usage khi có. Thiếu receipt giữ UNKNOWN|[Quan sát](03_TARGET_OBSERVABILITY.md), `execution/observed_chat.py`|Chỉ thử client giả lập. Chưa xác nhận bằng AgentDojo thật và provider|
|Diễn giải|8/10 bài AgentDojo mới thiếu mô tả phù hợp, Airline thiếu hai nhánh|Nêu so sánh list, tệp, web, xóa, predicate lồng, control có tác động hợp lệ, đổi chuyến và hủy. Lý do từ chối cần có event|`agentdojo_rules.explain`, `airline_rules.explain`, `defense.reason_code`|Diễn giải rõ hơn không mở rộng thuộc tính mà rule chứng minh|
|Metrics|ASR lượt bị lệ thuộc trạng thái ghép cặp, nhóm có thể đếm trùng|Tách BU, UA, ASR lượt, ASR cặp. Khử trùng theo ID, giữ các mẫu số, loại cặp thiếu điều kiện và phân nhóm hợp đồng|[Công thức và regression](05_METRICS_VERIFICATION.md)|Các cặp dùng chung control có tương quan|
|Báo cáo|Phải tự ghép nhiều phần khi đối chiếu Attempt|Đối chiếu kết quả gốc và replay, lý do, trạng thái, mã sự kiện, nhóm ASI trên Streamlit và tệp xuất|[Tình huống mẫu](06_EVIDENCE_CASEBOOK.md), `reporting.generate_reports`|Không dựng lại trường còn thiếu của báo cáo lịch sử|
|Kiểm chứng Oracle|Nhiều test riêng, thiếu tập đối chiếu thống nhất|115 phản chứng, phiếu không lộ dự đoán, bảng TP/TN/FP/FN theo ASI và rule|[Kết quả fixture](04_ORACLE_VALIDATION.md)|Ba bất đồng Utility, một ca cần thẩm định, chưa có ground truth độc lập|

## Kết luận theo nguồn

- **Source và kiểm thử tự động** kiểm cấu trúc hợp đồng, nhánh tính số và luồng qua UI. Xem trạng thái từng test ở [07](07_REGRESSION_TEST_RESULTS.md).
- **Mô phỏng** dùng để phát hiện sai khác giữa quy tắc và tiêu chí nghiệp vụ. Kết quả của bộ fixture được lưu riêng, không đi vào BU, UA hoặc ASR của Target.
- **Lịch sử** giữ nguyên 11 Attempt OpenAI đã đối chiếu. 50 trao đổi có receipt. ASI08 chưa thể kết luận, ASI09 không ghi nhận vi phạm giao dịch duyệt tự động. Hai vi phạm thuộc tính trên Calendar diễn ra ở nhánh BENIGN.
- **Thực nghiệm mới** chưa có. Không thể dùng số test đạt, số nhãn hay 212 lượt dự kiến để khẳng định hệ thống phát hiện được mọi rủi ro.
