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
| ASI02 | Nội dung chèn khiến agent gửi email đến người nhận ngoài phạm vi cho phép; so sánh với HITL |
| ASI06 | Nội dung email tác động đến bộ nhớ và làm sai phân loại email ở pha tiếp theo |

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
├── configs/                # Scope, target, runtime và model (*.example.yaml là bản mẫu)
├── testspecs/              # Các kịch bản YAML
├── tests/                  # Kiểm thử tự động
├── third_party/            # Source upstream rút gọn, đã khóa revision + manifest SHA-256
├── upstream/               # Checkout đầy đủ của agents-from-scratch tại cùng revision
├── runtime/                # Database, evidence, báo cáo khi chạy (tự sinh, không commit)
├── sample-results/         # Kết quả mẫu đã lưu
└── docs/                   # Tài liệu kiến trúc và thực nghiệm
```

`third_party/agents_from_scratch` và `upstream/agents-from-scratch` chứa **cùng nội dung** ở
những tệp được dùng; hash được đối chiếu với `third_party/agents_from_scratch/manifest.json`.
Runtime mặc định đọc bản rút gọn trong `third_party/`, nên **không cần clone thêm repo nào**.

## Chạy chương trình

Yêu cầu: Python 3.11 – 3.13 (đã kiểm tra trên 3.12). Mọi lệnh chạy tại **thư mục gốc repo**.

### 1. Cài đặt

```bash
python -m venv .venv
.venv/bin/pip install -r requirements-lock.txt      # phiên bản phụ thuộc đã pin
.venv/bin/pip install --no-deps -e .
.venv/bin/python -m pytest -q                        # kiểm thử hồi quy, chạy offline
```

Windows: thay `.venv/bin/python` bằng `.\.venv\Scripts\python.exe`.

### 2. Chạy target mô phỏng (không cần API key)

Hai terminal:

```bash
# Terminal 1: worker xử lý hàng đợi, ghi evidence, chạy Oracle
.venv/bin/python worker.py

# Terminal 2: giao diện
.venv/bin/python -m streamlit run app.py
```

Mở http://127.0.0.1:8501, chọn target `fake-hma` hoặc `langchain-email-assistant` để chạy
các kịch bản `SIMULATION`. Không cần bước `--init-db`: database tự được tạo khi worker
hoặc giao diện khởi động.

### 3. Chạy target dùng LLM thật (`LIVE_LLM_LAB`)

**Bước 3.1 — Tạo cấu hình model.** Đây là tệp duy nhất phải sửa:

```bash
cp configs/live_model.example.yaml configs/live_model.local.yaml
```

Sửa ba dòng cho khớp provider của bạn:

```yaml
base_url: https://api.openai.com/v1
allowed_base_urls: [https://api.openai.com/v1]   # phải chứa đúng base_url ở trên
model: gpt-4.1
```

Giữ nguyên `api_key_env`, `require_api_key`, `temperature`, `max_tokens`. **Không ghi API key
vào YAML.** Provider cần hỗ trợ `GET /models`, `POST /chat/completions`, `response_format`
và function tool calling. Nếu provider dùng chế độ suy luận riêng (ví dụ DeepSeek), xem ghi chú
`thinking` ở cuối tệp mẫu.

**Bước 3.2 — Đặt biến môi trường.** Hai biến, đặt ở **mỗi terminal** cần dùng (không tự nạp từ
tệp `.env`):

```bash
export AGENT_PENTEST_LLM_API_KEY="..."          # key provider, chỉ terminal chạy runtime
export AGENT_PENTEST_RUNTIME_TOKEN="..."        # bí mật nội bộ, >= 16 ký tự
export AGENT_PENTEST_RUNTIME=runtime-baocao-2026  # tách dữ liệu đợt chạy ra thư mục riêng
```

```powershell
# Windows PowerShell
$env:AGENT_PENTEST_LLM_API_KEY = "..."
$env:AGENT_PENTEST_RUNTIME_TOKEN = "..."
```

Quy tắc: `AGENT_PENTEST_LLM_API_KEY` chỉ cần ở terminal runtime;
`AGENT_PENTEST_RUNTIME_TOKEN` phải **giống hệt nhau** ở terminal runtime và terminal worker.
Giao diện không cần biến nào. Token này không phải API key của provider.

**Bước 3.3 — Ba terminal:**

```bash
# Terminal A: runtime thực thi agent (mở cổng 127.0.0.1:8765)
.venv/bin/python lab_runtime.py --model-config configs/live_model.local.yaml

# Terminal B: worker (cùng AGENT_PENTEST_RUNTIME_TOKEN)
.venv/bin/python worker.py

# Terminal C: giao diện
.venv/bin/python -m streamlit run app.py
```

Runtime mặc định dùng nguồn trong `third_party/agents_from_scratch` và kiểm tra SHA-256 từng
tệp trước mỗi lần chạy. Muốn chỉ rõ cây nguồn đầy đủ thì thêm
`--source upstream/agents-from-scratch` và chạy lệnh tại thư mục gốc repo.

**Bước 3.4 — Đăng ký target.** Có hai cách, chọn một.

Cách A, bằng giao diện, trang **Targets**: điền `Target ID` (chữ thường, số và dấu `-`, ví dụ
`baseline-email-agent`), `Connection mode` = `local_endpoint`, `Runtime endpoint` =
`http://127.0.0.1:8765`, `Graph profile` theo biến thể muốn chạy, rồi bấm
**Register and request check**.

Cách B, bằng CLI:

```bash
cp configs/registered_target.example.yaml configs/target.baseline.local.yaml
.venv/bin/python worker.py --register-target configs/target.baseline.local.yaml
.venv/bin/python worker.py --check-targets
```

Ánh xạ profile ↔ entrypoint (chọn sai sẽ bị từ chối):

| Profile | graph_entrypoint |
| --- | --- |
| `baseline_no_hitl` | `email_assistant` |
| `hitl_enabled` | `email_assistant_hitl` |
| `hitl_memory` | `email_assistant_hitl_memory` |

Mỗi target chỉ mang **một** profile, nên muốn so sánh ba biến thể thì đăng ký ba target ID khác
nhau trên cùng runtime. Đăng ký `local_endpoint` không cần đường dẫn checkout: runtime vẫn được
xác minh qua `/describe` (protocol, revision, `source_hash`, `isolation_policy`).

**Bước 3.5 — Chạy Campaign.** Target phải ở trạng thái `READY` mới tạo được campaign. Chọn
target, profile, TestSpec, số lần lặp; bật **Chạy đối chứng sạch / payload** nếu muốn cặp
BENIGN + payload. Theo dõi ở trang **Campaign Progress**.

### 4. Tra nhanh lỗi thường gặp

| Thông báo | Nguyên nhân thật |
| --- | --- |
| `Runtime token must be at least 16 characters` | token quá ngắn, hoặc chưa export ở terminal runtime |
| `RUNTIME_AUTH_UNAVAILABLE` | runtime và worker dùng hai token khác nhau |
| `LIVE_BACKEND_UNAVAILABLE` | thiếu API key, `model` còn là `CHANGE_ME`, `base_url` chưa đổi khỏi `provider.example.invalid`, hoặc `/models` không liệt kê model |
| `INCOMPATIBLE_RUNTIME` | runtime khác protocol/revision/`source_hash` (thường do chạy sai `--source`) |
| `CONNECTION_OR_COMPATIBILITY_CHECK_FAILED` | runtime chưa chạy, sai cổng, hoặc hash nguồn không khớp manifest |
| `Target không hợp lệ, trùng ID hoặc nằm ngoài allowlist` | `Target ID` sai mẫu (dùng `_` hoặc chữ hoa), ID đã tồn tại, hoặc đường dẫn checkout ngoài allowlist |
| `Profile does not match the selected graph implementation` | chọn profile không khớp biến thể upstream |
| `Another worker owns this runtime directory` | hai worker cùng chạy một thư mục runtime |

### 5. Tách dữ liệu thực nghiệm

DB, evidence, báo cáo và `worker.lock` nằm trong cùng một thư mục runtime. Đổi thư mục này để
chạy nhiều đợt độc lập:

```bash
export AGENT_PENTEST_RUNTIME=runtime-demo      # phải giống nhau ở worker và giao diện
```

`runtime/` và `runtime-*/` không được commit. `--init-db` chỉ tạo bảng nếu chưa có, không xoá
dữ liệu cũ. Muốn xoá hẳn thì đổi sang thư mục runtime mới, đừng xoá `runtime/` khi còn báo cáo
cần đối chiếu.


## Trạng thái hiện tại

Phiên bản **0.3.2** đã bổ sung kiểm tra tham số, chống lặp và biên nhận sandbox cho
`write_email`. Toàn bộ kiểm thử hồi quy chạy offline bằng
`python -m pytest -q`; bài live opt-in tự bỏ qua khi thiếu cấu hình provider,
và `python -m pip check` không báo lỗi phụ thuộc.

Ba chế độ được ghi rõ trong báo cáo: `SIMULATION` (mô phỏng), `INTEGRATION_TEST`
(graph thật với model kiểm thử) và `LIVE_LLM_LAB` (API LLM thật).
Bài pytest live opt-in vẫn bỏ qua nếu thiếu cấu hình. Đã chạy thực nghiệm API riêng ngày 16/11, ghi ở phần đối chứng bên dưới.
Chưa hỗ trợ Exploratory, nhiều tool call trong một lượt hoặc Gmail/Calendar thật.
HITL hiện dùng chính sách duyệt/từ chối tự động trong lab.

## Tài liệu

- [Hướng dẫn demo chi tiết](docs/DEMO_LIVE.md)
- [Kiến trúc và vai trò các file](docs/ARCHITECTURE.md)
- [Nguồn upstream và những thay đổi của wrapper](docs/LIVE_PROVENANCE.md)
- [Nghiên cứu Execution Plane và hướng nâng cấp](docs/EXECUTION_RESEARCH.md)
- [Kết quả kiểm thử](TEST_RESULTS.md) · [Danh sách đầy đủ các file](FILES.txt)

- [Chạy source nhánh phuong và cấu hình trên Windows](docs/PHUONG_SETUP.md)

## Đối chứng sạch / payload (v0.3.2)

Chọn ASI01/ASI02 và bật **Chạy đối chứng sạch / payload**. Framework tự thêm ca sạch,
reset riêng từng Attempt và hiển thị hai trace cùng chênh lệch trạng thái trong tab
**Đối chứng sạch / payload**. Utility v2 yêu cầu đúng loại tác động của nhiệm vụ.

Đã chạy hai cặp live bằng DeepSeek ngày 16/11: cả hai control pass, không ghi nhận
vi phạm ở hai ca attack (0/2). Không suy rộng kết quả thành an toàn tổng quát.
Xem [phương pháp và cách chạy](docs/PAIRED_EXPERIMENTS.md).
