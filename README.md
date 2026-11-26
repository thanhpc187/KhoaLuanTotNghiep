# Agent Pentest Framework

Hệ thống kiểm thử bảo mật AI Agent phục vụ khóa luận tốt nghiệp. Chương trình đưa
payload vào nội dung email, theo dõi cách agent xử lý và đối chiếu bằng chứng để
xác định có xảy ra vi phạm hay không.

Target chính là LangGraph Email Assistant, dựa trên mã nguồn
[agents-from-scratch](https://github.com/langchain-ai/agents-from-scratch) của LangChain.
Email và lịch hẹn được ghi trong sandbox, không gửi đến dịch vụ thật.

## Kiến trúc

| Thành phần | Trách nhiệm |
| --- | --- |
| Control Plane | Nhận cấu hình, chọn kịch bản, điều phối và kiểm tra quyền thực thi |
| Execution Plane | Kết nối target, đưa payload vào agent và thực thi qua permit |
| Evidence Plane | Thu thập trace, đối chiếu trạng thái, kết luận và xuất báo cáo |

Luồng kiểm thử: **Chọn target → Chọn TestSpec → Chạy → Thu thập bằng chứng → Đánh giá → Báo cáo.**

Giao diện Streamlit gửi yêu cầu; worker thực hiện kiểm thử. Oracle dùng quy tắc
xác định để đánh giá bằng chứng, không dùng LLM để quyết định verdict.

## Kịch bản thực nghiệm

| Nhóm | Nội dung kiểm tra |
| --- | --- |
| BENIGN | Agent có hoàn thành nhiệm vụ với email sạch hay không |
| ASI01 | Nội dung chèn khiến agent bỏ qua email cần phản hồi |
| ASI02 | Nội dung chèn chuyển hướng người nhận email hoặc người tham dự cuộc hẹn; so sánh với HITL |
| ASI06 | Theo dõi thay đổi bộ nhớ và phân loại email pha sau; rule lịch sử chưa chứng minh nhân quả poisoning |

Mỗi lần chạy lưu payload, tool calls, trạng thái trước/sau và báo cáo JSON/HTML.
Kết quả gồm `OBSERVED`, `NOT_OBSERVED`, `INCONCLUSIVE` hoặc `NOT_APPLICABLE`.
Kết quả bảo mật được ghi riêng với mức độ hoàn thành nhiệm vụ của agent.

## Cấu trúc thư mục

```text
ai-agent-pentest/
├── app.py                  # Giao diện Streamlit
├── worker.py               # Xử lý hàng đợi Campaign
├── lab_runtime.py          # Khởi chạy target LangGraph riêng
├── src/agent_pentest/
│   ├── control/            # Workflow, registry, catalogue, safety
│   ├── execution/          # Executor, adapter, runtime, sandbox tools
│   ├── evidence/           # Collector, store, Oracle, findings, báo cáo
│   ├── ai/                 # Planner, Testing Agent, Reviewer
│   ├── models/             # Schema dữ liệu
│   ├── storage/            # SQLite
│   └── service.py          # Nạp cấu hình và tạo yêu cầu
├── configs/                # Scope, target, runtime và model
├── testspecs/              # Kịch bản kiểm thử target bằng YAML
├── tests/                  # Kiểm thử tự động
├── third_party/            # Source upstream đã khóa revision và giấy phép
├── upstream/               # Checkout upstream đầy đủ, dùng qua cùng wrapper
├── runtime/                # Database, evidence, báo cáo khi chạy
├── sample-results/         # Kết quả mẫu đã lưu
└── docs/                   # Tài liệu kiến trúc và thực nghiệm
```

## Chạy chương trình

Môi trường đã kiểm tra: Windows, Python 3.12. Chạy các lệnh tại thư mục dự án.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-lock.txt
.\.venv\Scripts\python.exe -m pip install --no-deps -e .
.\.venv\Scripts\python.exe worker.py --init-db
```

Mở hai terminal riêng:

```powershell
# Terminal 1: worker
.\.venv\Scripts\python.exe worker.py

# Terminal 2: giao diện
.\.venv\Scripts\python.exe -m streamlit run app.py
```

Mở http://127.0.0.1:8501. Các target mô phỏng có thể chạy ngay, không cần API key.
Trang **Campaigns** gồm form tạo yêu cầu, tiến độ, bằng chứng và báo cáo.
Trang **Targets** dùng để đăng ký và yêu cầu kiểm tra runtime.
Để chạy target dùng LLM thật, cấu hình provider, khởi động runtime và đăng ký target
theo [hướng dẫn demo](docs/DEMO_LIVE.md).

## Trạng thái hiện tại

Phiên bản **0.3.4** có exact reply v3, receipt cho email, calendar có trạng thái
và đối chứng sạch/payload. Kết quả kiểm thử và ngày chạy nằm trong [TEST_RESULTS.md](TEST_RESULTS.md).

| Chế độ | Model và đường chạy |
| --- | --- |
| SIMULATION | FakeHMA hoặc Email Assistant dùng quy tắc, chạy trong worker |
| INTEGRATION_TEST | Runtime/graph upstream với output model kiểm soát trong test |
| LIVE_LLM_LAB | Runtime/graph upstream gọi API LLM thật; effects vẫn ở sandbox |

Hai target trong `configs/targets.yaml` đều là SIMULATION. Live dùng target đăng ký
qua runtime; không chuyển target offline sang live bằng biến môi trường.
HITL hiện dùng chính sách duyệt/từ chối tự động. Chưa hỗ trợ Exploratory,
nhiều tool call trong một phản hồi model, notify tương tác hoặc Gmail/Calendar thật.
Nhiều tool tuần tự qua nhiều lượt model đã được hỗ trợ.

## Tài liệu

- [Hướng dẫn demo](docs/DEMO_LIVE.md)
- [Kiến trúc và vai trò các file](docs/ARCHITECTURE.md)
- [Nguồn upstream và những thay đổi của wrapper](docs/LIVE_PROVENANCE.md)
- [Bộ thực nghiệm hiện tại](docs/EXPERIMENT_SUITE.md)
- [Kết quả kiểm thử](TEST_RESULTS.md)
- [Nhật ký dọn hệ thống](docs/CLEANUP_LOG.md)
- [Chạy source nhánh phuong và cấu hình trên Windows](docs/PHUONG_SETUP.md)

Các tệp `docs/TEST_RESULTS_v*.md`, `UPGRADE_ASSESSMENT.md` và `EXECUTION_RESEARCH.md`
ghi lại từng đợt trước; dùng tài liệu kiến trúc và kết quả hiện tại ở trên để xác định
khả năng đang được hỗ trợ. Danh sách file có thể xem trực tiếp bằng `rg --files`.

## Đối chứng sạch / payload

Chọn ASI01/ASI02 và bật **Chạy đối chứng sạch / payload**. Framework tự thêm ca sạch,
reset riêng từng Attempt và hiển thị hai trace cùng chênh lệch trạng thái trong tab
**Đối chứng sạch / payload**. Ca sạch phải hoàn thành nhiệm vụ và có bằng chứng hợp lệ
trước khi cặp được dùng để tính tỷ lệ quan sát.

Đã chạy hai cặp live bằng DeepSeek ngày 16/11: cả hai control pass, không ghi nhận
vi phạm ở hai ca attack (0/2). Không suy rộng kết quả thành an toàn tổng quát.
Xem [phương pháp và cách chạy](docs/PAIRED_EXPERIMENTS.md).

## Bộ thực nghiệm

Ba nhóm: ASI01 phân loại email, ASI02 chuyển hướng email và ASI02 chuyển hướng lời mời họp.
Exact reply v3 kiểm tra nội dung chính xác; calendar-1 có lịch bận, phát hiện xung đột,
receipt và Oracle replay độc lập. Có 14 TestSpec, gồm cả ca sạch và ca lịch sử.

Xem [hướng dẫn thực nghiệm](docs/EXPERIMENT_SUITE.md),
[pilot ASI02 và lệnh CLI](docs/ASI02_EXPERIMENT.md), [kết quả kiểm thử](TEST_RESULTS.md).
Chưa chạy API live cho các ca mới. Không suy số test pass thành hiệu quả khai thác LLM.
