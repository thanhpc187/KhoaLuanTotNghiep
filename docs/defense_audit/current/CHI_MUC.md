# Chỉ mục nguồn và cách kiểm lại

[Tổng quan](README.md) · [Phần cập nhật từng chương](CAC_CHUONG.md) · [Số liệu máy đọc được](counts.json)

## Mốc định danh

- Mốc cũ `566ecc8fee94e0519ba7c428b298fa5f63224241`. Mốc code mới `97a3b40681af2949a71dd6ae393fe18bc0599747`. Hai lần đếm dùng cây Git của từng commit, không dùng ngày sửa tệp. Tài liệu được xuất bản sau mốc code nên không nằm trong mẫu số 1.200.
- Cách tính hash trong bảng tệp dùng nội dung Git đã chuẩn hóa. Một tệp trên Windows có thể khác byte do CRLF. Số dòng lấy bằng splitlines trên dữ liệu không có byte NUL. Đây là số dòng vật lý, bao gồm chú thích. Đối với các manifest phiên, cần kiểm byte đúng như lúc xuất, bao gồm cả xuống dòng.
- 103 tệp Python dưới src/agent_pentest, trong đó control 18, execution 23, evidence 40, ai 7, models 5, storage 2 và 8 cấp ngoài. Các thư mục upstream và third_party có 331 tệp thuộc nhiều loại. Không tính những tệp này là mã do nhóm viết.
- Python 3.12.14, Streamlit 1.67.0, LangGraph 1.2.20, Pydantic 2.14.3, OpenAI SDK 3.66.0 và pytest 9.2.0 trong venv được kiểm. pyproject.toml cùng __init__.py khai báo 0.3.4, trong khi metadata cài đặt agent-pentest-mvp báo 0.3.2. Dùng Git SHA và đường dẫn mã để nhận diện bản đo. Không cài lại môi trường khi xuất bản.

## Chọn đúng bảng

| Cần tìm | Nguồn và đơn vị đếm |
|---|---|
| Tệp, kích thước, nhóm, dấu Git và SHA-256 | [01_FILES.csv](01_FILES.csv) có 1.200 dòng tệp. |
| Thư viện và quan hệ import | [03_DEPENDENCIES.csv](03_DEPENDENCIES.csv) có 85 bản phân phối nhìn thấy từ venv. [03_IMPORTS.csv](03_IMPORTS.csv) có 1.718 dòng tham chiếu tĩnh. Không suy ra mọi import đều đã chạy. |
| Tên module và vị trí hàm | [05_MODULES.csv](05_MODULES.csv) có 128 tệp ở src, scripts, tools và điểm vào gốc. [05_SYMBOLS.csv](05_SYMBOLS.csv) có 1.812 khai báo lớp, hàm, phương thức và hàm lồng kể cả test. |
| Cấu trúc dữ liệu | [08_FIELDS.csv](08_FIELDS.csv) có 560 khai báo trường có annotation của lớp Python. Không đồng nhất với số cột lưu trong SQLite. |
| Danh mục | [10_CATALOGUE.csv](10_CATALOGUE.csv) ghi ID, phiên bản, nhãn, họ, mode khai báo, rule và digest bản Pydantic. [10_COUNTS.csv](10_COUNTS.csv) tách từng suite và tổng. |
| Kiểm thử | [14_TESTS.csv](14_TESTS.csv) có 487 định nghĩa hàm test tĩnh. Các bộ tham số làm số mục pytest có thể lớn hơn. |
| Các thay đổi | [21_CHANGESET.csv](21_CHANGESET.csv) liệt kê đường dẫn, số dòng thêm/bớt và Git blob trước/sau. [21_SPEC_CHANGES.csv](21_SPEC_CHANGES.csv) ghi cặp ID và version trước/sau cùng tên trường thay đổi. |
| Mẫu số | [BU_NGHIEP_VU.csv](BU_NGHIEP_VU.csv) có 11 dòng cấu hình, gồm cả cấu hình chưa sẵn sàng. |

Các bảng Python dùng AST cho tệp .py ngoài third_party và upstream. Các chỉ mục tĩnh không phản ánh phân nhánh khi chạy hoặc xác nhận sự có mặt của một công cụ tại thời điểm thực thi. Trong bảng đặc tả có 55 giá trị rule_version khác nhau, trong khi RULE_REGISTRY có 66 khóa kể cả hợp đồng phục vụ lịch sử. Sáu đặc tả kênh user_message ngoài ba họ chính không tìm thấy tên rule trong registry mặc định. Chưa kết luận tính thực thi của các bài đó. Trong 193 đặc tả thuộc ba họ chính, tên rule đều có trong registry. Không có control_id trỏ tới ID bị thiếu. BENIGN-EMAIL-001 đứng riêng.

## Kiểm thử và tính toàn vẹn

| Lần kiểm | Phạm vi | Kết quả |
|---|---|---|
| [Kiểm toán 566ecc8](../14_TESTING_AND_CODE_QUALITY.md) | Toàn bộ ở mốc cũ | 638 thu thập, 625 đạt, 10 lỗi kiểm thử, 3 bỏ qua |
| [Đợt nâng cấp sau đó](../../defense_upgrade/07_REGRESSION_TEST_RESULTS.md) | Bản sao lúc chạy đợt đó | 701 thu thập, 698 đạt, 3 bỏ qua |
| [Hồi quy V5](../../defense_v5_benign/v5-20261227-133738/TESTS.md) | Tập chọn tại V5 | 184 đạt trong 138,16 giây |
| Đợt xuất bản hiện tại | Chỉ liệt kê toàn bộ bằng collect-only | 898 mục, 2,47 giây. Chưa chạy toàn bộ 898 mục. |
| Đợt xuất bản hiện tại | Bảy module V5 cùng provider, replay và report V4 | 146 đạt, 0 thất bại, 0 lỗi, 0 bỏ qua trong 34,44 giây. pip check không thấy xung đột. |

Các dòng là những phép kiểm có giao nhau. Không cộng kết quả. Lần xuất bản dùng terminal không có opt-in live, không cài thêm thư viện, không gọi API mô hình, không chạy phiên nghiệp vụ mới. Các lượt phát sinh trong pytest dùng thư mục tạm. Hai lần đọc báo cáo V5 dùng cùng Attempt ID.

Lệnh đã dùng để kiểm tra tập chọn tại thư mục dự án sau khi tắt opt-in live và tracing trong terminal tạm.

```powershell
$env:PYTHONPATH=(Resolve-Path .\src).Path
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe -m pytest --collect-only -p no:cacheprovider -q
.\.venv\Scripts\python.exe -m pytest -p no:cacheprovider -q --tb=short tests/test_benign_batch_v5.py tests/test_benign_data_v5.py tests/test_benign_dinner_v5.py tests/test_benign_html_v5.py tests/test_benign_outcome_v5.py tests/test_benign_results_v5.py tests/test_benign_ui_v5.py tests/test_v4_provider.py tests/test_v4_replay.py tests/test_v4_report.py
```

Lệnh kiểm trên máy giữ kho bằng chứng riêng là `.\.venv\Scripts\python.exe -I -B -X utf8 .\scripts\benign_v5.py verify --session v5-20261227-133738`. Người nhận chỉ tải Git có thể mở bảng, HTML, JSON đã lọc và kiểm manifest. Việc chấm lại từ đầu cần kho gốc hoặc bản sao độc lập đầy đủ.

## Quy ước khi trích dẫn

Dẫn đúng commit, đường dẫn, phiên bản đặc tả và nguồn dữ liệu. Ví dụ một tệp minh họa có thể đứng ở phiên bản cũ dù bảng chỉ mục hiện tại mô tả phiên bản mới. Khi bất đồng, giữ cả bản gốc lẫn mô tả mới để thẩm định, không sửa lịch sử theo bộ chấm hiện hành.
