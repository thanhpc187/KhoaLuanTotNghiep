# 01 · Cố định đối tượng phân tích

**VERIFIED – SOURCE** · Khảo sát ngày 27/12/2026 tại `KhoaLuanTotNghiep/ai-agent-pentest`, dưới đây gọi là gốc. Gói Python `agent-pentest-mvp` có version `0.3.4` tại `pyproject.toml:5–9` và `src/agent_pentest/__init__.py:3`. Đây là nhãn phát hành dùng chung cho nhiều commit. Bất cứ ai muốn đối chiếu số dòng cần dùng SHA bên dưới.

|Đối tượng|Kết quả và phép kiểm|
|---|---|
|Mã nguồn|`git pull --ff-only --no-recurse-submodules origin main` chuyển `a2cdef8` đến `566ecc8fee94e0519ba7c428b298fa5f63224241`. `main` và `origin/main` trùng nhau. Trước pull chỉ có thư mục hồ sơ `docs/defense_audit/` chưa theo dõi, không có sửa đổi tracked.|
|So với `a2cdef8`|Một commit. 52 file, +2.757/−58 gồm 15 Python và 37 YAML (36 thêm, 1 sửa). Không đổi thư viện, mã upstream, TestSpec cũ khác, Worker, cơ chế permit hay tệp test. Xem [bảng thay đổi](21_CHANGESET.csv).|
|Lịch sử|`5b6274b` là commit gần nhất chạm `sample-results/phase4b-live` và `phase4c-validation`. `0fa1bb6` hợp nhất AgentDojo. `c381135` hợp nhất các bộ kịch bản và metric. `e01b7f0` và `b34d6b1` gắn với trình bày finding và tổng hợp. Commit chứa artifact chỉ chứng minh thời điểm lưu vào Git.|
|Phân phối|`git tag --list` và `git submodule status` không cho dòng nào. Thư mục vendor là blob trong cây Git. Không kiểm kê release trên dịch vụ GitHub.|
|Dữ liệu|`sample-results/` có dữ liệu theo Git. `runtime/`, `work/` và thư mục ngang cấp `../Bao-ve-khoa-luan/` có hồ sơ cục bộ riêng. Bản nộp chính thức và commit sinh từng lần chạy chưa xác định. Xem 12 và 15.|
|Bản chạy kiểm chứng|Sao 1.154 file Git từ working tree qua thư mục tạm. So sánh từng byte trong lúc chạy không thấy file nào khác. Chạy trong bản sao với `src` của bản sao đứng trên đường dẫn import. Không sao chép database, khóa hay cấu hình riêng.|

## Phạm vi đo

|Vùng Python|File|Dòng vật lý|Class|Hàm và phương thức|
|---|---:|---:|---:|---:|
|`src/` và ba entry point|91|14.757|141|645|
|`tests/`|59|7.897|15|526|
|`scripts/`, `tools/` và `sample-results/phase4c-validation/verify_pairs.py`|13|1.949|3|68|
|`third_party/` và `upstream/`|175|29.925|332|1.006|
|Tất cả Python|338|54.528|491|2.245|

Dòng tính bằng `bytes.splitlines()` trên bản làm việc, gồm comment, dòng trắng, code đã sao chép. Số định nghĩa lấy từ `ClassDef`, `FunctionDef` và `AsyncFunctionDef` của AST, gồm hàm lồng, overload, fixture và method. Có 15 định nghĩa trùng đường tên trong vendor, phân biệt theo dòng. Không đếm lambda, class sinh khi chạy hay hàm trong ô notebook như định nghĩa module Python. Không dùng tổng số dòng làm công sức của nhóm. Ngoài Python có 512 YAML đuôi dài (21.602 dòng), 4 YML (268), 13 TSX (1.136), 5 TS (168), 2 MJS (31), shell (150), CSS (77), 10 notebook (10.794 dòng JSON), 60 Markdown (7.541). Số YAML lớn vì bản đóng gói và kịch bản có thể trùng nội dung.

**Cách tra cứu.** [01_FILES.csv](01_FILES.csv) có tất cả đường dẫn, nhóm vai trò chính, ưu tiên, số byte, dòng, SHA-256 bản làm việc, nơi import, mức đã đọc. [05_SYMBOLS.csv](05_SYMBOLS.csv) định vị từng định nghĩa bằng bộ (file, symbol, start). [03_IMPORTS.csv](03_IMPORTS.csv) là quan hệ cú pháp, [05_EDGES.csv](05_EDGES.csv) là những lời gọi phân giải được. Cột mục đích dùng docstring hoặc dấu hiệu gọi/trả của AST, cần đối chiếu diễn giải nghiệp vụ ở 05–11. Một tên không giải được tĩnh vẫn có thể được Streamlit, pytest, decorator, callback, graph, import động hoặc protocol gọi. Không kết luận dead code chỉ từ ô caller rỗng.

## Biên kiểm toán

- Mọi blob tracked đều có dữ liệu kiểm kê. Ảnh, ZIP và cache biên dịch chỉ tính byte/hash ở bảng file. Phần 12 mở riêng các gói evidence liên quan. Không duyệt binary như source. TypeScript, notebook, shell, bản vá và các tập dữ liệu có kiểm kê, không được phân tích từng hàm như Python.
- Không đưa `.git`, virtualenv, build cache, token, file secrets, log cá nhân hay bản sao backup vào gói. Dữ liệu ignored chỉ được dẫn theo mẫu có liên quan, không khẳng định đã xét mọi bản sao. Hai cây Email có thể chứa mã giống nhau nhưng là hai đường dẫn. Xác định file runtime thật bằng registry và wrapper ở 11.
- `README.md`, `AGENTS.md`, `docs/UPGRADE_*.md` là chứng cứ mô tả theo thời điểm. Cần đọc cùng diff, code, test và bản ghi. Các nhãn trạng thái áp dụng theo từng tuyên bố, không gán chung cả module. Các lý do thiết kế khi không trích lịch sử là giải thích kỹ thuật hồi cứu.
