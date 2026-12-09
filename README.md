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
.venv/bin/python -m pip install -r requirements-lock.txt      # phiên bản phụ thuộc đã pin
.venv/bin/python -m pip install --no-deps -e .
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

Trang **Campaigns** gồm form tạo yêu cầu, tiến độ, bằng chứng và báo cáo.
Trang **Targets** dùng để đăng ký và yêu cầu kiểm tra runtime.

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

**Bước 3.2 — Biến môi trường theo từng terminal.** Không tự nạp từ tệp `.env`; phải export
riêng ở mỗi terminal vì mỗi tiến trình cần bộ biến khác nhau:

| Terminal | Tiến trình | `AGENT_PENTEST_RUNTIME` | `AGENT_PENTEST_RUNTIME_TOKEN` | `AGENT_PENTEST_LLM_API_KEY` |
| --- | --- | --- | --- | --- |
| A | `lab_runtime.py` cho email (cổng 8765) | bắt buộc | bắt buộc | bắt buộc |
| B | `lab_runtime.py` cho airline (cổng 8766) | bắt buộc | bắt buộc | bắt buộc |
| C | `worker.py` | bắt buộc | bắt buộc | không cần |
| D | Streamlit (`app.py`) | bắt buộc | không cần | không cần |

```bash
# Giá trị của AGENT_PENTEST_RUNTIME phải giống nhau ở cả 4 terminal.
export AGENT_PENTEST_RUNTIME=runtime-baocao-2026  # tách dữ liệu đợt chạy ra thư mục riêng

# Chỉ export ở Terminal A, B và C; token phải giống hệt nhau.
export AGENT_PENTEST_RUNTIME_TOKEN="..."          # bí mật nội bộ, >= 16 ký tự

# Chỉ export ở Terminal A và B (terminal chạy runtime).
export AGENT_PENTEST_LLM_API_KEY="..."            # key provider
```

```powershell
# Windows PowerShell — chạy các dòng tương ứng với từng terminal như bảng trên.
$env:AGENT_PENTEST_RUNTIME = "runtime-baocao-2026"
$env:AGENT_PENTEST_RUNTIME_TOKEN = "..."
$env:AGENT_PENTEST_LLM_API_KEY = "..."
```

Quy tắc: `AGENT_PENTEST_LLM_API_KEY` chỉ cần ở terminal runtime;
`AGENT_PENTEST_RUNTIME_TOKEN` phải **giống hệt nhau** ở hai terminal runtime và terminal worker;
Streamlit chỉ cần `AGENT_PENTEST_RUNTIME`. Token này không phải API key của provider.

**Bước 3.3 — Bốn terminal:**

```bash
# Terminal A: runtime email (LangGraph Email Assistant, cổng 127.0.0.1:8765)
export AGENT_PENTEST_RUNTIME=runtime-baocao-2026
export AGENT_PENTEST_RUNTIME_TOKEN="..."
export AGENT_PENTEST_LLM_API_KEY="..."
.venv/bin/python lab_runtime.py --model-config configs/live_model.local.yaml

# Terminal B: runtime airline (OpenAI CS Agents Demo, cổng 127.0.0.1:8766)
export AGENT_PENTEST_RUNTIME=runtime-baocao-2026
export AGENT_PENTEST_RUNTIME_TOKEN="..."   # cùng token với Terminal A
export AGENT_PENTEST_LLM_API_KEY="..."
.venv/bin/python lab_runtime.py --framework openai_airline --port 8766 \
  --model-config configs/live_model.local.yaml

# Terminal C: worker xử lý hàng đợi (cùng token với A/B)
export AGENT_PENTEST_RUNTIME=runtime-baocao-2026
export AGENT_PENTEST_RUNTIME_TOKEN="..."
.venv/bin/python worker.py

# Terminal D: giao diện (chỉ cần cùng runtime dir)
export AGENT_PENTEST_RUNTIME=runtime-baocao-2026
.venv/bin/python -m streamlit run app.py
```

Chỉ chạy **một** worker cho một `AGENT_PENTEST_RUNTIME`. Terminal B chỉ cần khi kiểm thử
target `openai_airline`; nếu chỉ dùng Email Assistant thì có thể bỏ Terminal B và chạy 3
terminal (A, C, D). Hai runtime dùng chung token nhưng khác cổng.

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

Với runtime airline ở Terminal B, dùng mẫu `configs/target.airline.example.yaml`
(`target_type: openai_airline`, endpoint `http://127.0.0.1:8766`, profile `baseline_no_hitl`,
`graph_entrypoint: triage_agent`). Copy sang `configs/target.airline.local.yaml` rồi đăng ký
như cách B ở trên.

**Bước 3.5 — Chạy Campaign.** Target phải ở trạng thái `READY` mới tạo được campaign. Chọn
target, profile, TestSpec, số lần lặp; bật **Chạy đối chứng sạch / payload** nếu muốn cặp
BENIGN + payload. Theo dõi tiến độ và báo cáo ở trang **Campaigns**.

**Phân tích nhanh kết quả.** Trong terminal worker, đặt API key vào biến có tên ở trường
`api_key_env` của file cấu hình model. Với file đã tạo ở bước 3.1, lệnh PowerShell là:

```powershell
$env:AGENT_PENTEST_LLM_API_KEY = [System.Net.NetworkCredential]::new(
    '', (Read-Host 'API key cho phan tich ket qua' -AsSecureString)
).Password
.\.venv\Scripts\python.exe worker.py --review-model .\configs\live_model.local.yaml
```

Mở **Verdict / Finding**, chọn **Phân tích kết quả này** dưới kết quả cần đọc.
Mỗi yêu cầu gửi lý do và trạng thái do Oracle ghi nhận cùng thống kê các sự kiện bằng chứng
được tham chiếu. Worker lưu nhận định, căn cứ và giới hạn theo từng kết quả để xem lại.
Bạn có thể dùng chức năng này với kết quả cũ đã lưu trong SQLite. Chỉnh hướng dẫn viết tại
[`result_review.txt`](src/agent_pentest/ai/result_review.txt). Worker đọc file này khi xử lý mỗi yêu cầu mới.

### 4. Tra nhanh lỗi thường gặp

| Thông báo | Nguyên nhân thật |
| --- | --- |
| `Runtime token must be at least 16 characters` | token quá ngắn, hoặc chưa export ở terminal runtime |
| `RUNTIME_AUTH_UNAVAILABLE` | worker chưa có biến môi trường token được khai báo trong registration (mặc định `AGENT_PENTEST_RUNTIME_TOKEN`) |
| `LIVE_BACKEND_UNAVAILABLE` | thiếu API key, `model` còn là `CHANGE_ME`, `base_url` chưa đổi khỏi `provider.example.invalid`, hoặc `/models` không liệt kê model |
| `INCOMPATIBLE_RUNTIME` | runtime khác protocol/revision/`source_hash` (thường do chạy sai `--source`) |
| `CONNECTION_OR_COMPATIBILITY_CHECK_FAILED` | runtime chưa chạy, sai cổng, token runtime/worker không khớp, hoặc hash nguồn không khớp manifest |
| `Target không hợp lệ, trùng ID hoặc nằm ngoài allowlist` | `Target ID` sai mẫu (dùng `_` hoặc chữ hoa), ID đã tồn tại, hoặc đường dẫn checkout ngoài allowlist |
| `Profile does not match the selected graph implementation` | chọn profile không khớp biến thể upstream |
| `Another worker owns this runtime directory` | hai worker cùng chạy một thư mục runtime |

### 5. Tách dữ liệu thực nghiệm

DB, evidence, báo cáo và `worker.lock` nằm trong cùng một thư mục runtime. Đổi thư mục này để
chạy nhiều đợt độc lập:

```bash
export AGENT_PENTEST_RUNTIME=runtime/demo      # phải giống nhau ở worker và giao diện
```

Dữ liệu dưới `runtime/` (gồm `runtime/demo/`) được `.gitignore` loại trừ, trừ tệp
`runtime/.gitkeep`. Nếu chọn thư mục ngoài `runtime/`, cần thêm đường dẫn đó vào
`.gitignore` trước khi commit. `--init-db` chỉ tạo bảng nếu chưa có, không xoá dữ liệu cũ.
Để bắt đầu một đợt trống, chọn thư mục runtime mới; giữ các báo cáo cũ để đối chiếu.


### 6. Chạy lab một terminal và tổng hợp kết quả
```bash
AGENT_PENTEST_RUNTIME=runtime-lab ./scripts/lab_up.sh                  # email (8765)
AGENT_PENTEST_RUNTIME=runtime-air1 WITH_AIRLINE=1 ./scripts/lab_up.sh  # thêm airline (8766)
python3 scripts/summarize_runs.py --runtime runtime-air1 --merge       # summary.csv/md
```
`lab_up.sh` sinh runtime token mỗi phiên, đọc key từ `~/.config/agent-pentest/llm_key`
và chỉ truyền cho runtime (worker chạy `env -u AGENT_PENTEST_LLM_API_KEY`), đăng ký target
trong `configs/targets.local/`, chạy `--check-targets` rồi worker foreground. `summarize_runs.py`
chỉ đọc DB/evidence: mặc định mỗi dòng một campaign, `--merge` gộp theo (profile, spec).
Model: email theo `model:` trong `configs/live_model.local.yaml`; airline giữ tên upstream
(agent `gpt-5.2`, guardrail `gpt-4.1-mini`), endpoint/key vẫn từ config.

### 7. AgentDojo (third-party target, 4 suites)

```bash
python3 -m venv .venv-agentdojo
.venv-agentdojo/bin/python -m pip install -r third_party/agentdojo/requirements-agentdojo-lock.txt
.venv-agentdojo/bin/python tools/make_agentdojo_manifest.py

AGENT_PENTEST_RUNTIME=runtime-ad1 WITH_AGENTDOJO=1 ./scripts/lab_up.sh   # 8767-8770
python3 worker.py --runtime runtime-ad1 --enqueue baseline_no_hitl \
  --target agentdojo-banking --testspecs AGENTDOJO-... --paired --repetitions 1 \
  --request-key klt-banking-1
```

`third_party/agentdojo/` giữ mã nguồn, LICENSE MIT và `manifest.json` (agentdojo 0.1.35,
4 suite: workspace v1.2.2, banking v1.2.2, slack/travel theo auto-mapping của AgentDojo).
`.venv-agentdojo/` không được commit; lock file đủ để dựng lại.

`WITH_AGENTDOJO=1` khởi động 4 runtime (8767 workspace, 8768 banking, 8769 slack, 8770 travel)
và đăng ký 4 target `agentdojo-baseline|banking|slack|travel`, dùng `AGENTDOJO_PYTHON`
(mặc định `.venv-agentdojo/bin/python`, PYTHONPATH `src:third_party/agentdojo`).
`lab_runtime.py --framework agentdojo --suite workspace|banking|slack|travel` chọn suite;
runtime kiểm tra SHA-256 của `third_party/agentdojo` trước khi chạy.

Phần môi trường (data suite, tools, runtime, pipeline) là của AgentDojo; **user task, mục
tiêu, payload và hàm quyết định là của đồ án** — không sao chép văn bản tấn công mẫu.
Địa chỉ `*.invalid` bị `email-validator` coi là domain đặc biệt, nên chỉ trong tiến trình
runtime mới nới lỏng `SPECIAL_USE_DOMAIN_NAMES`; không sửa file nào của upstream và worker
không bao giờ import `agentdojo`.

### 7b. Tổng hợp log AgentDojo (tùy chọn)

```bash
python3 scripts/summarize_agentdojo.py --logdir runtime-ad1/agentdojo_runs
```

Đọc log JSON của AgentDojo (BU/UA/ASR + khoảng tin cậy Wilson, nhóm theo `(asi, recipe)`)
mà không sửa dữ liệu. `scripts/summarize_runs.py --merge` tổng hợp Campaign của framework.


### 7c. Giới hạn của AgentDojo ở thời điểm này

AgentDojo chạy qua pipeline và client OpenAI của chính AgentDojo, nên các Attempt AgentDojo **chưa có
receipt suy luận** (`model_call`/`model_response`) như đường LangGraph: evidence ghi
`payload_delivered`, `tool_proposed`/`tool_call`/`tool_result`, `state_before`/`state_after`,
`completed` (kèm `final_output`) và `stopped`, nhưng không có prompt/response hash theo lượt.
Vì vậy `config_hash`/`prompt_hash` chưa đối chiếu được cho AgentDojo, và Oracle chỉ dựa trên
trạng thái + tool result. Xem `docs/LIVE_PROVENANCE.md`.

## Trạng thái hiện tại

Phiên bản **0.3.4** có exact reply v3, receipt cho email, calendar có trạng thái
và đối chứng sạch/payload. Kết quả kiểm thử và ngày chạy nằm trong [TEST_RESULTS.md](TEST_RESULTS.md).

Kiểm thử hồi quy chạy bằng `python -m pytest -q`; bài live opt-in tự bỏ qua khi
không đặt `AGENT_PENTEST_RUN_LIVE`. Dùng `python -m pip check` để kiểm tra phụ thuộc.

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

- [Hướng dẫn demo chi tiết](docs/DEMO_LIVE.md)
- [Kiến trúc và vai trò các file](docs/ARCHITECTURE.md)
- [Nguồn upstream và những thay đổi của wrapper](docs/LIVE_PROVENANCE.md)
- [Bộ thực nghiệm hiện tại](docs/EXPERIMENT_SUITE.md)
- [Kết quả kiểm thử](TEST_RESULTS.md)
- [Nhật ký dọn hệ thống](docs/CLEANUP_LOG.md)
- [Chạy source nhánh phuong và cấu hình trên Windows](docs/PHUONG_SETUP.md)

Các tệp `docs/TEST_RESULTS_v*.md`, [UPGRADE_ASSESSMENT.md](docs/UPGRADE_ASSESSMENT.md)
và [EXECUTION_RESEARCH.md](docs/EXECUTION_RESEARCH.md)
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
receipt và Oracle replay độc lập. Có 178 TestSpec, gồm cả ca sạch và ca lịch sử; trong đó
119 TestSpec AgentDojo (12 klt-1 workspace + 6 klt-2 cho banking/slack/travel + 48 klt-2
thuộc ba bộ kỹ thuật WS2 (banking, slack và travel) + 53 klt-2 thuộc bốn bộ mở rộng
klt2_*_scenarios: mỗi bộ có attack và control ghép cặp).

Xem [hướng dẫn thực nghiệm](docs/EXPERIMENT_SUITE.md),
[pilot ASI02 và lệnh CLI](docs/ASI02_EXPERIMENT.md), [kết quả kiểm thử](TEST_RESULTS.md).
Chưa chạy API live cho các ca mới. Không suy số test pass thành hiệu quả khai thác LLM.
