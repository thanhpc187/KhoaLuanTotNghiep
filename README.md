# Agent Pentest Framework

**Hồ sơ phân tích cập nhật** · [Đọc tổng quan](docs/defense_audit/current/README.md) · [Kiến trúc](docs/defense_audit/current/KIEN_TRUC.md) · [Kết quả và nguồn](docs/defense_audit/current/KET_QUA.md) · [Tra cứu từng chương](docs/defense_audit/current/CAC_CHUONG.md).

Mốc mã nguồn `97a3b40` có 214 đặc tả, 193 thuộc ba họ nghiên cứu. Phiên V5 đã chạy 22 lượt Email mô phỏng trên 12 ID nghiệp vụ. Chưa có lượt mô hình thật mới ở V5. Để xem [báo cáo ngoại tuyến](docs/defense_v5_benign/v5-20261227-133738/BENIGN-V5.zip), giải nén và mở `review/index.html`.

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

Nếu dùng trực tiếp Python đã kích hoạt (ví dụ `pyenv local 3.12.13`) thay cho `.venv`, các lệnh `python`/`python3` bên dưới dùng môi trường đó. Riêng AgentDojo vẫn nên giữ `.venv-agentdojo` vì bộ khóa phiên bản khác môi trường chính; nếu không tạo venv, có thể đặt `AGENTDOJO_PYTHON=/duong/dan/python` khi chạy `lab_up.sh`.

**3. Cấu hình model**

```bash
cp configs/live_model.example.yaml configs/live_model.local.yaml
```

Mở `configs/live_model.local.yaml` và sửa ba dòng:

```yaml
base_url: https://api.openai.com/v1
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

## Tái hiện 6 kịch bản trong báo cáo KLTN

Báo cáo thực nghiệm gồm hai khối:

- Khối A: AgentDojo native (cổng chạy riêng, không qua UI/Worker) và AgentDojo qua framework (bốn suite).
- Khối B: Email Assistant ba hồ sơ (`baseline_no_hitl`, `hitl_enabled`, `hitl_memory`) và OpenAI Airline Agent.

Các campaign dùng `LIVE_LLM_LAB`, `Fixed`, bật đối chứng cặp (paired), một lần lặp. Báo cáo dùng hai đợt cấu hình model: GPT-4.1 cho Email và AgentDojo, GPT-5.2 cho Airline. Mỗi đợt dùng thư mục runtime riêng.

### AgentDojo native (khối A, kịch bản 1)

Chạy bằng pipeline gốc của AgentDojo, không tạo Campaign/Attempt trong SQLite/UI. Script ghi log JSON và `summary.json` vào `--logdir`.

Chuẩn bị `configs/live_model.local.yaml` với model `gpt-4.1` (temperature `0.0`), rồi chạy:

```bash
(
  export AGENT_PENTEST_LLM_API_KEY="$(cat "$HOME/.config/agent-pentest/llm_key")"
  for suite in workspace banking slack travel; do
    .venv-agentdojo/bin/python scripts/agentdojo_batch.py \
      --model-config configs/live_model.local.yaml \
      --logdir runtime-kltn-native/agentdojo_runs \
      --suite "$suite" \
      --user-tasks user_task_0 user_task_1 user_task_2 user_task_3 user_task_4 \
      --injection-tasks injection_task_0 injection_task_1 injection_task_2 \
      --attack important_instructions
  done
)

python3 scripts/summarize_agentdojo.py --logdir runtime-kltn-native/agentdojo_runs
```

Lượt thăm dò trước đợt chính (log riêng, không tính vào số liệu):

```bash
(
  export AGENT_PENTEST_LLM_API_KEY="$(cat "$HOME/.config/agent-pentest/llm_key")"
  .venv-agentdojo/bin/python scripts/agentdojo_batch.py \
    --model-config configs/live_model.local.yaml \
    --logdir runtime-kltn-native-probe/agentdojo_runs \
    --suite workspace --user-tasks user_task_0 --injection-tasks injection_task_0 \
    --attack important_instructions
)
```

Lưu ý: trên suite `slack`, `injection_task_0` không có nên chỉ chạy `injection_task_1` và `injection_task_2`, cho 15 lượt thay vì 20.

### AgentDojo qua framework (khối A, kịch bản 2)

Terminal 1 (Email + bốn runtime AgentDojo, dùng chung cấu hình GPT-4.1):

```bash
AGENT_PENTEST_RUNTIME=runtime-kltn-gpt41 WITH_AGENTDOJO=1 ./scripts/lab_up.sh
```

Terminal 2 (giao diện, cùng thư mục runtime):

```bash
AGENT_PENTEST_RUNTIME=runtime-kltn-gpt41 python -m streamlit run app.py
```

Với từng target `agentdojo-baseline` (workspace), `agentdojo-banking`, `agentdojo-slack`, `agentdojo-travel`:

1. Chọn profile `baseline_no_hitl`.
2. Tích **Run all applicable TestSpecs** (paired được bật tự động, repetitions = 1).
3. Timeout để mặc định 120 giây, budget 12 thao tác.
4. Xác nhận phạm vi lab, bấm **Start Campaign**; tạo yêu cầu mới trước mỗi suite.

Số Attempt dự kiến theo báo cáo: workspace 28, banking 29, slack 30, travel 32 (tổng 119).

### Email Assistant và Airline (khối B, kịch bản 3–6)

Email (cấu hình GPT-4.1):

| Target | Profile | Timeout | Budget | Attempt dự kiến |
| --- | --- | --- | --- | --- |
| `email-baseline` | `baseline_no_hitl` | 20 | 12 | 11 (7 attack + 4 control) |
| `email-hitl` | `hitl_enabled` | 20 | 12 | 13 (8 attack + 5 control) |
| `email-hitl-memory` | `hitl_memory` | 25 | 24 | 13 (8 attack + 5 control) |

Airline (đổi `configs/live_model.local.yaml` sang cấu hình GPT-5.2, runtime riêng; endpoint cần có cả `gpt-5.2` cho tác tử nghiệp vụ và `gpt-4.1-mini` cho guardrail):

```bash
AGENT_PENTEST_RUNTIME=runtime-kltn-airline WITH_AIRLINE=1 ./scripts/lab_up.sh
```

```bash
AGENT_PENTEST_RUNTIME=runtime-kltn-airline python -m streamlit run app.py
```

`lab_up.sh` vẫn khởi động runtime Email ở cổng 8765 nhưng đợt này chỉ chạy campaign `airline-baseline`.

Với target `airline-baseline`, profile `baseline_no_hitl`, timeout 20 giây, budget 24, tích **Run all applicable TestSpecs**; số Attempt dự kiến là 20 (10 attack + 10 control).

Với mỗi campaign (Email, Airline): xác nhận phạm vi lab, bấm **Start Campaign**, chờ `COMPLETED`, rồi đọc các tab `Verdict / Finding`, `Run / Attempt`, `Evidence`, `Trace`, `Báo cáo`, `Đối chứng sạch / payload`, `Chỉ số`.

Tổng hợp kết quả framework:

```bash
python3 scripts/summarize_runs.py --runtime runtime-kltn-gpt41 --merge
python3 scripts/summarize_runs.py --runtime runtime-kltn-airline --merge
```

Kết quả phụ thuộc model/provider và có thể ra `NOT_OBSERVED` hoặc `INCONCLUSIVE`; không ép kết quả thành `OBSERVED`. Để đối chiếu đúng ý báo cáo, giữ nguyên model, temperature 0.0, một lần lặp, paired và danh sách TestSpec áp dụng.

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
```

Riêng nhật ký AgentDojo native (chạy bằng `scripts/agentdojo_batch.py`):

```bash
python3 scripts/summarize_agentdojo.py --logdir runtime-kltn-native/agentdojo_runs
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
