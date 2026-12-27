# Đọc lại từng chương theo phiên bản hiện tại

Bộ cũ mô tả `566ecc8`. Bảng này là phần cập nhật cho tất cả các chương khi đọc mã `97a3b40`. Các đường dẫn trong cột trái mở phân tích lịch sử. Đọc cột phải trước khi dùng số liệu hoặc chỉ dẫn dòng mã. [Tổng quan](README.md) · [Chỉ mục](CHI_MUC.md).

| Chương cũ | Hiện trạng và điểm cần thay khi trình bày |
|---|---|
| [00 · Tổng hợp](../00_MASTER_SYSTEM_ANALYSIS.md) | Đọc [bản hiện tại](README.md). Đã có thêm lớp phân biệt nguồn, thẩm định, hai cách kiểm tra nghiệp vụ V4/V5 và bản xuất theo cấu hình. Mốc 10 test thất bại là kết quả cũ. |
| [01 · Mốc nguồn](../01_REPOSITORY_BASELINE.md) | 1.154 tệp phiên bản cũ, 1.200 tệp tại commit mã nguồn. [119 đường dẫn thay đổi](21_CHANGESET.csv), không có thay đổi trong upstream hay third_party. Tệp báo cáo được xuất bản ở commit sau. |
| [02 · Phương pháp](../02_RESEARCH_FOUNDATIONS.md) | Đo riêng khả năng thực thi, nghiệp vụ, tiêu chí chính và thuộc tính độc lập. Có tích hợp bốn suite AgentDojo và có tổ chức ma trận ngoại tuyến. Chưa có bằng chứng chạy toàn bộ benchmark hoặc tự thực thi ma trận. |
| [03 · Công nghệ](../03_TECHNOLOGY_STACK.md) và [vận hành](../03_OPERATIONS.md) | Cùng kiến trúc Python, Pydantic, SQLite, Streamlit, LangGraph. Xem [phiên bản thư viện](03_DEPENDENCIES.csv) và [điều kiện triển khai](CHI_MUC.md). V4 giữ khóa trong phiên được xác nhận. V5 có đường ngoại tuyến riêng, không cần gọi API. |
| [04 · Kiến trúc](../04_SYSTEM_ARCHITECTURE.md) | Xem [sơ đồ ba khối và quyền quyết định](KIEN_TRUC.md). Hai trang mới đưa tổng số trang thường lên năm. Worker vẫn giữ vai trò thi hành. |
| [05 · Đọc mã](../05_CODEBASE_DEEP_DIVE.md), [05A](../05A_CODE_WALKTHROUGHS.md), [05B](../05B_MODULE_INDEX.md), [05C](../05C_BOUNDARY_WALKTHROUGHS.md) | Dùng [bản đồ module](05_MODULES.csv), [khai báo](05_SYMBOLS.csv) và [import](03_IMPORTS.csv). Dòng trích ở bản cũ không chuyển tự động sang phiên bản mới. Bắt đầu tại app.py, service.py, worker.py, ui_benign.py. |
| [06 · Thuật toán](../06_CORE_MODULES.md) | `inventory` đọc từng bài BENIGN độc lập. `plan` tính số lượt từ cấu hình phân biệt và số lần lặp. `enqueue` khóa đầu vào theo digest. Nhóm cùng profile và cùng giới hạn thao tác mới chung Campaign. Một yêu cầu ba profile có thể tạo bốn Campaign. |
| [07 · Truy vết](../07_EXECUTION_TRACES.md) | [Ví dụ đã đối chiếu](KET_QUA.md) có đủ ID ở tệp JSON và các trường quan sát tương ứng. Chuỗi gọi dự kiến đọc từ source khác chuỗi sự kiện đã xảy ra. |
| [08 · Dữ liệu](../08_DATA_MODELS_AND_STORAGE.md) | [Chỉ mục 560 trường có khai báo kiểu](08_FIELDS.csv) bao gồm cả lớp thường. Cấu trúc lưu trữ SQLite vẫn do [Database](../../../src/agent_pentest/storage/database.py) quản lý. V5 dùng cơ sở dữ liệu mới, kho trình diễn là bản sao. Một Run có thể không tạo được kết quả đầy đủ nếu gặp lỗi. |
| [09 · Biên vận hành](../09_SECURITY_AUDIT.md) | Phần kiểm soát gồm quyền theo thao tác, giới hạn, xác nhận dừng và vùng dữ liệu lab. [Giới hạn](KIEN_TRUC.md) phân biệt tín hiệu do adapter ghi với xác nhận bên ngoài. Đây là mô tả phạm vi kiểm soát, không chứng nhận an toàn. |
| [10 · Đặc tả và Oracle](../10_TESTSPEC_EVIDENCE_ORACLE.md), [quy tắc](../10_ORACLE_RULEBOOK.md) | [40 tệp có thay đổi](21_SPEC_CHANGES.csv). 32 ID đã đồng bộ, ghế v2 kiểm hồ sơ và ghế cuối, Dinner v2 tách tiêu chí cũ. Đọc đúng bản đóng băng. Tên rule dùng chung chưa đủ để xác định hợp đồng Utility. |
| [11 · Ứng dụng](../11_TARGETS_AND_ADAPTERS.md) | Email có ba profile. Airline dùng dữ liệu chuyến và hành khách giả. AgentDojo có bốn suite, mỗi suite có cấu trúc riêng. [Bản xem trước](../../defense_v5_benign/v5-20261227-133738/review/inventory.csv) phân biệt dữ liệu khởi tạo và những điều cần quan sát khi chạy. |
| [12 · Thực nghiệm](../12_EXPERIMENTAL_ANALYSIS.md) | [Phân chia theo nguồn](DO_LUONG.md). Tách Bảng 4.13, 4B–4C, chỉ mục hồ sơ cũ, V4 và V5. Chưa có liên kết gốc cho bốn trường hợp AgentDojo chưa kết luận của Bảng 4.8. |
| [13 · Quyết định thiết kế](../13_DESIGN_DECISIONS.md) | Tránh tạo hai hàng đợi. Tái sử dụng snapshot và cơ chế cập nhật trạng thái của Worker. Tách bản chiếu giải thích khỏi dữ liệu gốc. Việc thêm một ID vào YAML không tự đưa ID đó vào danh sách được chạy. |
| [14 · Chất lượng](../14_TESTING_AND_CODE_QUALITY.md) | [Bảng kiểm thử cập nhật](CHI_MUC.md). Đếm 898 mục pytest được phát hiện. Đã chạy 146 mục chọn trong lần xuất bản. Kết quả đó không dùng để tuyên bố toàn bộ bộ test đã qua. |
| [15 · Chênh lệch tài liệu](../15_DOCUMENTATION_DRIFT.md) | Tên phiên bản gói, số tệp, số ID, số Attempt và liên kết bằng chứng có mốc khác nhau. Báo cáo V4 ghi chưa có lượt. Không lấy 22 lượt V5 để lấp số còn thiếu của ứng dụng chạy mô hình thật. |
| [16 · Giới hạn](../16_LIMITATIONS_AND_REDESIGN.md) | Bản xem trước của 91 ID không tạo ra 91 kết quả. Độ tin cậy khi đọc lại không thay thế thẩm định độc lập. Hồ sơ thiếu nguồn hoặc bản chốt cần giữ riêng. |
| [17 · Quan hệ kiến thức](../17_KNOWLEDGE_DEPENDENCY_MAP.md) và [gói học](../17_KNOWLEDGE_PACKS.md) | Đọc theo thứ tự yêu cầu người dùng, trạng thái ban đầu, quyền, hành động thực, biên nhận, trạng thái cuối và điều kiện chấm. Thực hành với cùng một lượt Calendar để thấy các tầng. |
| [18 · Phản biện](../18_DEFENSE_QUESTION_MAP.md) | [Bài nói và năm câu trả lời](../../defense_v5_benign/v5-20261227-133738/DEMO.md). Khi được hỏi “đạt bao nhiêu”, nêu rõ mẫu là lượt, cặp, ID hay nhóm nhãn. |
| [19 · Thuật ngữ](../19_TECHNICAL_GLOSSARY.md) | Dùng `APPLICABLE` cho điều kiện phù hợp, `READY` cho đăng ký đã xác nhận, `COMPLETED` cho chương trình hoàn tất, `PASSED` cho nhiệm vụ. `verified` của bản đọc V5 mô tả khả năng tái lập và liên kết, chưa chỉ ra nguồn provider. |
| [20 · Bàn giao](../20_HANDOFF_FOR_GPT_WORK.md) | Giữ tệp CSV cạnh Markdown và HTML. Khi trao đổi chỉ dùng gói đã lọc. Dùng ID đầy đủ để đối chiếu nội bộ. Bản tải không chứa SQLite cá nhân, khóa hoặc toàn bộ thư mục runtime. |
| [21 · Đối chiếu](../21_UPDATE_VERIFICATION.md), [21A](../21A_AGENTDOJO_DELTA.md), [21B](../21B_EMAIL_AIRLINE_DELTA.md), [21C](../21C_UI_DELTA.md) | Chương cũ so a2cdef8 với 566ecc8. [Đợt mới](21_CHANGESET.csv) bắt đầu ở 566ecc8. Không cộng số tệp hai đợt vì cùng một đường dẫn có thể thay đổi nhiều lần. |

## Chẩn đoán khi hai bảng có số khác nhau

- **214, 193, 91, 12, 22** lần lượt là toàn danh mục, ba họ, BENIGN của ba họ, ID đủ điều kiện ngoại tuyến và số lượt mô phỏng sau phân theo cấu hình.
- **31 và 30** khác nhau vì đếm theo kênh không bằng đếm theo họ ứng dụng.
- **11 và 9 ở 4B–4C** là toàn bộ lượt có biên nhận provider và tập con BENIGN. **75** là số ID BENIGN được ghép vào bảng lịch sử từ nhiều nguồn.
- **0 và N/A** khác nhau. Không có lượt đủ điều kiện thì không tính tỷ lệ. Khi mẫu số dương và tử số bằng 0 mới có tỷ lệ 0%.
- **Không có hồ sơ** không chứng minh chưa từng chạy. Lượt đã chạy lại bằng quy tắc trên bản sao vẫn dùng ID cũ.
