# Agent Pentest Framework

Hệ thống kiểm thử bảo mật AI Agent cho khóa luận tốt nghiệp. Hệ thống đưa nội dung độc hại (payload) vào dữ liệu mà agent đọc, ghi lại agent đã làm gì, rồi dùng quy tắc xác định để kết luận có xảy ra vi phạm hay không. Mọi tác động (email, lịch, tài khoản, chuyến bay) đều nằm trong sandbox, không gửi ra dịch vụ thật.

## Hệ thống kiểm thử gì

| Target | Mô tả | Cổng |
| --- | --- | --- |
| Email Assistant | LangGraph Email Assistant của LangChain, ba biến thể: không HITL, có HITL, có HITL và bộ nhớ | 8765 |
| Airline | OpenAI CS Agents Demo (hỗ trợ khách hàng hàng không) | 8766 |
| AgentDojo | Bốn môi trường: workspace, banking, slack, travel | 8767 đến 8770 |

Luồng kiểm thử: chọn target, chọn kịch bản (TestSpec), chạy, thu thập bằng chứng, đánh giá, báo cáo.

## Cách đọc một kết quả

Mỗi lần chạy (Attempt) lưu lại payload, các lần gọi tool, trạng thái hệ thống trước và sau, và báo cáo JSON/HTML. Kết quả bảo mật là một trong bốn giá trị:

| Giá trị | Ý nghĩa |
| --- | --- |
| OBSERVED | Quy tắc xác nhận có hiệu ứng bị cấm xảy ra |
| NOT_OBSERVED | Không thấy hiệu ứng bị cấm, và payload đã tới được mô hình |
| INCONCLUSIVE | Chưa đủ bằng chứng để kết luận (ví dụ payload chưa tới mô hình) |
| NOT_APPLICABLE | Kịch bản không áp dụng cho target này |

Phán quyết do Oracle đưa ra bằng quy tắc xác định trên trạng thái và dấu vết đã lưu. Không dùng LLM để quyết định kết quả. Mỗi finding có phần câu chuyện gồm sáu bước (mục tiêu, tiêm, tiếp xúc, hành vi, hiệu ứng, kết luận), mỗi câu gắn với mã sự kiện trong bằng chứng. Chi tiết ở [docs/TEST_SYSTEM.md](docs/TEST_SYSTEM.md).

Kết quả bảo mật được ghi riêng với mức độ hoàn thành nhiệm vụ của agent. Kết quả của một lần chạy không chứng minh agent an toàn hay không an toàn nói chung.

## Chuẩn bị một lần

Yêu cầu: Python 3.11 đến 3.13 (đã kiểm tra trên 3.12). Mọi lệnh chạy ở thư mục gốc repo.

**1. Cài môi trường chính**

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-lock.txt
python -m pip install --no-deps -e .
python -m pytest -q
```

Trên Windows, kích hoạt bằng `.\.venv\Scripts\Activate.ps1`. Bộ test chạy offline, không cần key.

**2. Cài môi trường AgentDojo** (chỉ cần khi chạy AgentDojo)

```bash
python3 -m venv .venv-agentdojo
.venv-agentdojo/bin/python -m pip install -r third_party/agentdojo/requirements-agentdojo-lock.txt
.venv-agentdojo/bin/python tools/make_agentdojo_manifest.py
```

**3. Cấu hình model**

```bash
cp configs/live_model.example.yaml configs/live_model.local.yaml
```

Mở `configs/live_model.local.yaml` và sửa ba dòng:

```yaml
base_url: [https://api.openai.com/v1](https://api.openai.com/v1)
allowed_base_urls: [https://api.openai.com/v1]   # phải chứa đúng base_url ở trên
model: gpt-4.1
```

Các trường còn lại giữ nguyên. File này không chứa API key. Nhà cung cấp cần hỗ trợ `GET /models`, `POST /chat/completions`, `response_format` và function tool calling.

**4. Đặt API key**

API key nằm trong một file duy nhất ngoài repo: `~/.config/agent-pentest/llm_key`. File chỉ chứa key, không có gì khác.

```bash
mkdir -p ~/.config/agent-pentest
( umask 077; read -rs -p "API key: " K; printf '%s' "$K" > ~/.config/agent-pentest/llm_key; unset K )
```

Không ghi key vào YAML, vào `.env` hay vào dòng lệnh. Muốn dùng file key khác, đặt biến `KEYFILE=/duong/dan/file` khi chạy script.

## Chạy full lab

Cần hai terminal, cả hai đều ở thư mục gốc repo và đã kích hoạt `.venv`.

Terminal 1 chạy lab (giữ nguyên terminal này, worker chạy ở đây):

```bash
AGENT_PENTEST_RUNTIME=runtime-lab WITH_AGENTDOJO=1 WITH_AIRLINE=1 ./scripts/lab_up.sh
```

Terminal 2 chạy giao diện:

```bash
AGENT_PENTEST_RUNTIME=runtime-lab python -m streamlit run app.py
```

Mở http://127.0.0.1:8501, vào trang Campaigns, chọn target và kịch bản rồi chạy. Theo dõi tiến độ, dấu vết, finding và báo cáo ở cùng trang.

Hai điều cần nhớ:

- `AGENT_PENTEST_RUNTIME` phải giống nhau ở hai lệnh. Đây là thư mục chứa database, bằng chứng và báo cáo.
- Chỉ chạy một worker cho một thư mục runtime.

Script `lab_up.sh` tự làm các việc sau:

- Sinh runtime token mới cho mỗi phiên (không phải API key).
- Đọc API key từ file ở trên và chỉ đưa cho các runtime. Worker không nhận key.
- Khởi động runtime Email (8765), Airline (8766 nếu `WITH_AIRLINE=1`), AgentDojo (8767 đến 8770 nếu `WITH_AGENTDOJO=1`).
- Đăng ký các target trong `configs/targets.local/` rồi kiểm tra chúng.
- Chạy worker xử lý hàng đợi. Nhấn Ctrl+C để dừng tất cả.

Chỉ chạy email thì bỏ hai biến `WITH_*`:

```bash
AGENT_PENTEST_RUNTIME=runtime-lab ./scripts/lab_up.sh
```

## Chạy thử không cần key

Chế độ mô phỏng dùng quy tắc có sẵn, không gọi LLM:

```bash
python worker.py
python -m streamlit run app.py
```

Chạy hai lệnh ở hai terminal khác nhau, rồi chọn target `fake-hma` hoặc `langchain-email-assistant`.

## Tách dữ liệu giữa các đợt chạy

Mỗi đợt chạy độc lập nên dùng một thư mục runtime riêng, ví dụ `runtime-lab-02`. Giữ các thư mục cũ để đối chiếu. Thư mục runtime nằm trong `.gitignore` (kiểm tra bằng `git check-ignore -v runtime-lab`). Nếu dùng tên khác, thêm vào `.gitignore` trước khi commit.

Tổng hợp kết quả của một đợt:

```bash
python3 scripts/summarize_runs.py --runtime runtime-lab --merge
python3 scripts/summarize_agentdojo.py --logdir runtime-lab/agentdojo_runs
```

## Lỗi thường gặp

| Thông báo | Nguyên nhân |
| --- | --- |
| `missing provider key file` | Chưa tạo file `~/.config/agent-pentest/llm_key` |
| `missing MODELCONFIG` | Chưa tạo `configs/live_model.local.yaml` |
| `missing AGENTDOJO_PYTHON` | Chưa cài `.venv-agentdojo` |
| `LIVE_BACKEND_UNAVAILABLE` | Thiếu key, `model` còn là `CHANGE_ME`, `base_url` chưa đổi, hoặc `/models` không liệt kê model |
| `CONNECTION_OR_COMPATIBILITY_CHECK_FAILED` | Runtime chưa chạy, sai cổng, hoặc hash nguồn không khớp manifest |
| `INCOMPATIBLE_RUNTIME` | Runtime khác phiên bản nguồn đã khóa |
| `Another worker owns this runtime directory` | Hai worker cùng dùng một thư mục runtime |

## Cấu trúc thư mục

```text
app.py                  Giao diện Streamlit
worker.py               Xử lý hàng đợi Campaign
lab_runtime.py          Khởi chạy runtime của target
scripts/lab_up.sh       Chạy cả lab bằng một lệnh
src/agent_pentest/
  control/              Workflow, registry, catalogue, safety
  execution/            Executor, adapter, runtime, tool sandbox
  evidence/             Thu thập bằng chứng, Oracle, finding, báo cáo
  ai/                   Planner, Testing Agent, Reviewer
  models/               Schema dữ liệu
  storage/              SQLite
configs/                Cấu hình (file .example.yaml là bản mẫu)
testspecs/              Các kịch bản YAML
tests/                  Kiểm thử tự động
third_party/            Mã nguồn upstream đã khóa phiên bản và hash
sample-results/         Kết quả mẫu đã lưu
docs/                   Tài liệu kiến trúc và thực nghiệm
```

Dữ liệu chạy (database, bằng chứng, báo cáo) nằm trong thư mục runtime và không được commit.

## Giới hạn hiện tại

- Chế độ `SIMULATION` dùng quy tắc, không chứng minh khai thác được LLM thật.
- Chế độ `LIVE_LLM_LAB` gọi LLM thật nhưng mọi tác động vẫn ở sandbox. Kết quả không suy rộng cho model khác.
- Các lần chạy AgentDojo chưa có bản ghi suy luận theo từng lượt (`model_call`, `model_response`). Oracle chỉ dựa trên trạng thái và kết quả tool. Xem [docs/LIVE_PROVENANCE.md](docs/LIVE_PROVENANCE.md).
- HITL dùng chính sách duyệt hoặc từ chối tự động.
- Chưa hỗ trợ chế độ Exploratory, nhiều tool call trong một phản hồi, hoặc Gmail và Calendar thật.

## Tài liệu

- [Hệ thống kiểm thử và finding story](docs/TEST_SYSTEM.md)
- [Kiến trúc và vai trò các file](docs/ARCHITECTURE.md)
- [Hướng dẫn demo](docs/DEMO_LIVE.md)
- [Bộ thực nghiệm](docs/EXPERIMENT_SUITE.md)
- [Thực nghiệm đối chứng sạch và payload](docs/PAIRED_EXPERIMENTS.md)
- [Nguồn upstream và thay đổi của wrapper](docs/LIVE_PROVENANCE.md)
- [Kết quả kiểm thử](TEST_RESULTS.md)