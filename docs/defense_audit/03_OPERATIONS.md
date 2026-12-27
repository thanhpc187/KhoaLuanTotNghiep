# 03 · Triển khai, tái lập và xử lý sự cố

**Giới hạn kiểm chứng** · Tại `566ecc8`, bốn lệnh trợ giúp và kiểm tra dependency chạy được trong venv hiện có trên Windows 11. Việc cài mới, bật máy chủ Streamlit, vận hành lab hay gọi provider **chưa được kiểm chứng trực tiếp trong phần triển khai này**. [Chương 14](14_TESTING_AND_CODE_QUALITY.md) ghi riêng phép chạy pytest và AppTest trong bản sao tạm. AppTest không xác nhận trình duyệt ngoài truy cập được máy chủ.

## 1. Xác định môi trường trước khi khởi động

**VERIFIED – RUNTIME** · Chạy từ gốc dự án trong PowerShell. Bốn lệnh `--help` đều trả mã thoát 0. Lệnh cuối báo `No broken requirements found.`

```powershell
.\.venv\Scripts\python.exe -B worker.py --help
.\.venv\Scripts\python.exe -B lab_runtime.py --help
.\.venv\Scripts\python.exe -B -m agent_pentest.offline_study --help
.\.venv\Scripts\python.exe -B -m streamlit run --help
.\.venv\Scripts\python.exe -B -m pip check
```

- `.\.venv\Scripts\python.exe` chọn interpreter trong dự án mà không phụ thuộc thứ tự PATH. `-B` tránh ghi bytecode. `-m` tìm module nằm trong môi trường đó. `--help` dừng ở phần mô tả giao diện lệnh. Các import ở đầu module vẫn có thể chạy. `streamlit run --help` xác nhận CLI, chưa nạp `app.py`.
- `worker.py` định nghĩa tham số ở `worker.py:91–121`. `lab_runtime.py:1–4` chuyển vào `src/agent_pentest/execution/lab_runtime.py:384–399`. `offline_study` có hai nhánh preview và tính lại report từ evidence, cả hai có thể tạo file `src/agent_pentest/offline_study.py:18–42`.
- `pip check` kiểm quan hệ phiên bản trong metadata đã cài. Nó không khẳng định có mọi extra, app sẵn sàng hay mô hình phản hồi. **Điểm lệch** · venv dùng Python 3.12.14, `.python-version:1` là 3.12.13. Metadata gói 0.3.2 trong khi `src/agent_pentest/__init__.py:3` và `pyproject.toml:7` là 0.3.4. Report lấy phiên bản từ module `src/agent_pentest/evidence/reporting.py:97–98`. Xem [kiểm kê dependency](03_TECHNOLOGY_STACK.md) trước khi đối chiếu máy thứ hai.

### Chọn thư mục dữ liệu

**VERIFIED – SOURCE** · `src/agent_pentest/service.py:11–23` ưu tiên `AGENT_PENTEST_ROOT`, sau đó thư mục hiện hành nếu thấy `configs/scope.yaml` và `testspecs`, cuối cùng suy từ vị trí source. `AGENT_PENTEST_RUNTIME` mặc định `runtime`, đường dẫn tương đối ghép với gốc. Riêng `worker.py:93,190` nhận `--runtime` ưu tiên hơn biến môi trường, `Database` gọi `resolve()` theo thư mục tiến trình ở `src/agent_pentest/storage/database.py:10–14`. Bash lab mặc định `runtime-lab` ở `scripts/lab_up.sh:18,29`.

**Khuyến nghị** · Dùng một thư mục trống riêng cho lần thử, đặt cùng đường dẫn tuyệt đối trong cả hai terminal. Tách kho lưu lịch sử khỏi mọi đường ghi. Worker khi khởi động có thể xử lý đăng ký, Campaign và yêu cầu review còn chờ. UI cũng gọi `initialize()`, có thể thêm bảng và cột. Không mở trực tiếp bản gốc cần bảo toàn để xem thử. Xem `app.py:66–74`, `worker.py:190–198,231–258` và `src/agent_pentest/storage/database.py:27–78`.

## 2. Chuyển sang máy mới và chạy phần mô phỏng

**VERIFIED – SOURCE · chưa chạy lại việc cài mới** · Dựa trên `README.md:30–54,225–238`, `pyproject.toml:1–31` và [phép kiểm môi trường](03_TECHNOLOGY_STACK.md).

1. Giữ đúng commit, toàn bộ `src`, `configs` mẫu, `testspecs`, dữ liệu fixture và mã đã ghim trong `third_party`. Đối chiếu danh sách [01_FILES.csv](01_FILES.csv). Sao lưu riêng dữ liệu thực nghiệm, không sao chép khóa cá nhân vào bản triển khai.
2. Dùng Python `>=3.11,<3.14`. Để khớp máy đo, ưu tiên 3.12.14. Tạo venv mới trong gốc repo. Các dòng sau là công thức README khi dùng PowerShell trên Windows.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements-lock.txt
python -m pip install --no-deps -e .
```

`venv` tạo môi trường. `Activate.ps1` đưa Python của venv lên trước PATH cho terminal hiện tại. `-r` đọc 67 pin chính, gồm pytest. `-e .` liên kết project đang sửa. `--no-deps` giữ bộ dependency đã cài. Backend build vẫn cần `setuptools>=75`. Lần cài đầu có thể cần mạng hoặc kho gói nội bộ tương thích OS, CPU, Python và build backend. Các dòng này thay đổi môi trường. Không dùng lại venv chép từ hệ điều hành khác.

3. Kiểm `pip check`, module đang nạp, phiên bản và các lệnh trợ giúp ở mục 1. README dùng `python -m pytest -q` để nghiệm thu. Xem [quy trình cô lập và 10 lỗi hiện có](14_TESTING_AND_CODE_QUALITY.md) trước khi kết luận sẵn sàng. Môi trường chính được kiểm có thêm gói Airline ngoài khóa nên chưa chứng minh cài đúng 67 gói là tái hiện được toàn suite.
4. **Khởi động mô phỏng theo README, chưa kiểm chứng bằng phiên terminal phục vụ thật**. Mở hai terminal tại gốc repo, kích hoạt cùng venv ở cả hai. Kiểm tra thư mục dữ liệu mới, không gắn khóa hay cấu hình vai trò model. Terminal thứ nhất chạy Worker, terminal thứ hai phục vụ UI.

```powershell
python worker.py
```

```powershell
python -m streamlit run app.py
```

`worker.py` dùng SQLite trong thư mục đã chọn và lặp nhận việc. `-m streamlit` chọn CLI từ interpreter cùng venv, `run` chạy ứng dụng `app.py`. `.streamlit/config.toml:1–5` giới hạn địa chỉ ở `127.0.0.1`, headless và tắt thống kê sử dụng. Đọc `streamlit.config.get_option` trên máy kiểm tra cho `server.address=127.0.0.1`, `server.port=8501`, khớp `README.md:99`. Cổng là giá trị cấu hình hiệu lực tại lúc kiểm tra, chưa chứng minh có listener.
5. **Nghiệm thu ban đầu** · Xác nhận UI đọc đúng DB, Worker duy nhất có heartbeat, catalogue hợp lệ và không chờ công việc cũ. Không mặc định lựa chọn UI đầu tiên là cặp hợp lệ. `tests/test_ui.py:9–28` và [phân tích lỗi](14_TESTING_AND_CODE_QUALITY.md) cho thấy trường hợp Campaign hoàn tất nhưng TestSpec không áp dụng, chưa hề có Attempt. Nếu cần chứng minh đường xử lý, ưu tiên kết quả kiểm thử cô lập có đủ Attempt, bundle, verdict và hai report.
6. **Dừng** · Ngừng gửi thêm việc, đợi trạng thái cuối, hoặc yêu cầu hủy từ UI rồi chờ xác nhận dừng. Dừng UI và Worker bằng Ctrl+C sau khi không còn việc đang chạy. Worker bắt `KeyboardInterrupt` ở `worker.py:259–260`, khóa OS được nhả trong `finally` ở dòng 42–50. Trạng thái DB và khóa target có thể còn nếu ngắt giữa chừng. Khóa OS, khóa target và job con là ba tài nguyên khác nhau.

## 3. Điều kiện chạy và đường truyền

|Phần hệ thống|Tài nguyên, dữ liệu và mạng|Giới hạn cần ghi nhận|
|---|---|---|
|Mô phỏng|`configs/targets.yaml:1–16` có `fake-hma`, `langchain-email-assistant` và `enterprise-operations-assistant`. Dùng mô hình quy tắc hoặc fixture nội bộ. `src/agent_pentest/execution/email_model.py:70–74` chỉ nhận `rule` ở nhánh offline.|Có thể chạy phần cốt lõi khi không có Internet sau cài đặt. Cần đủ file nguồn và fixture. Các tiện ích AI ở UI, vai trò model và review tùy chọn có cấu hình riêng.|
|Phạm vi|`configs/scope.yaml:1–5,17–21` mặc định 10 giây, 12 thao tác và 2.000 ký tự. `configs/enterprise_scope.yaml:1–11` dùng 512 ký tự. `src/agent_pentest/service.py:26–42` hợp nhất giới hạn với yêu cầu tối thiểu của TestSpec và tham số nhập.|Đây là mặc định. Đọc snapshot Campaign để biết giá trị áp dụng. `network_enabled: false` trong scope không phải tường lửa của hệ điều hành.|
|Runtime đăng ký|`configs/registry_policy.yaml:1–13` cho phép bốn gốc nguồn và loopback 8765–8770. `scripts/lab_up.sh:19–28` có mặc định Email 8765, Airline 8766, bốn suite AgentDojo 8767–8770. `src/agent_pentest/execution/lab_runtime.py:300–337,431` kiểm token, dùng server nhiều luồng và watchdog.|Cần quyền bind cổng cục bộ, token phiên và process riêng. `allow_integration_test_runtime` đang false. Cổng mở chưa chứng minh đúng runtime. Cần kiểm protocol, source, profile, instance và trạng thái READY ở `src/agent_pentest/control/registry.py:232–293`.|
|Phụ thuộc tùy chọn|Airline cần extra `airline` ở `pyproject.toml:18–20`. AgentDojo có interpreter, khóa và manifest riêng `README.md:46–54`. `scripts/lab_up.sh:79–108` thiết lập đường nạp cho process con.|Không thấy `.venv-agentdojo` ở gốc máy kiểm tra. Không thể xác nhận triển khai đầy đủ chỉ bằng venv chính. Không tự tạo lại manifest để hợp thức hóa sai khác nguồn.|
|Provider và fixture|`configs/live_model.example.yaml:1–14` chỉ là mẫu. URL và model cần được phê duyệt, nếu yêu cầu khóa thì người vận hành cung cấp qua biến được chỉ định bởi `api_key_env`. `src/agent_pentest/execution/live_backend.py:35–75,105–142` kiểm đích, metadata và chat. `configs/email_clean_http_fixture.yaml:1–10` ghi `HTTP_FIXTURE` trên loopback 18767.|Provider ngoài cần kết nối ra ngoài. Mô hình nội bộ hay fixture phải ghi đúng nguồn. `/models` thành công chưa chứng minh suy luận hay JSON hợp lệ. Endpoint fixture model khác cổng registry target.|
|Role, review, đề xuất|`configs/roles.example.yaml:1–13` dùng biến riêng `AGENT_PENTEST_ROLE_API_KEY`, mặc định vai trò cố định `src/agent_pentest/ai/roles.py:17–28`. `worker.py:239–245` nhận model review. `src/agent_pentest/ai/benign_proposal.py:35–55` ưu tiên fixture rồi cấu hình cục bộ, sau đó cấu hình mặc định có thể dùng `OPENAI_API_KEY` hoặc `AGENT_PENTEST_LLM_API_KEY`.|Không cần khóa cho hai terminal mô phỏng cơ bản. Để chứng minh ngoại tuyến, tách cả môi trường của UI, Worker và mọi tiện ích gọi model. Không suy nguồn suy luận từ nhãn target.|
|Bộ nhớ và đĩa|`src/agent_pentest/storage/database.py:10–78` dùng `app.sqlite3` và WAL, `src/agent_pentest/evidence/store.py:37–78` ghi `evidence/<attempt_id>/events.jsonl` và `manifest.json`. `src/agent_pentest/evidence/reporting.py:53–61,97–108` tạo từng revision JSON/HTML dưới `reports/<campaign_id>`.|Cần quyền tạo file, ghi transaction, khóa, RAM cho bundle đọc trọn và đĩa cho từng revision. Không thấy ngưỡng CPU, RAM, GPU tối thiểu được xác nhận. Đo trên dữ liệu đại diện trước khi ước lượng. Không thấy Dockerfile/Compose là điều kiện triển khai.|

**Thứ tự của lab trong nguồn** · Theo `scripts/lab_up.sh:31–55,79–110,138–150`, script Bash xác nhận đầu vào, tạo `AGENT_PENTEST_RUNTIME_TOKEN` theo phiên, khởi động runtime và chờ từng cổng. Tiếp theo là khởi tạo DB, đăng ký, yêu cầu kiểm lại, kiểm tương thích, rồi chạy Worker đã bỏ biến khóa provider chính. UI là tiến trình riêng cùng thư mục dữ liệu. Khi nhận tín hiệu, trap dừng và đợi PID đã ghi. `src/agent_pentest/execution/lab_runtime.py:325–337` có nhánh dọn job và đóng server khi thoát khối phục vụ. Không giả định mọi cách chấm dứt cưỡng bức đều đi qua nhánh đó. Đây là phân tích tĩnh, không có phiên gọi provider qua script trong lần kiểm tra này.

**Đừng dùng lệnh làm thay đổi trạng thái để chẩn đoán ban đầu** · `--init-db` tạo hoặc nâng cấp schema. `--request-check` ghi hàng chờ kiểm tra, `--check-targets` có thể phát HTTP. `--once` vẫn chạy kiểm tra registry, nhận tối đa một Campaign và có thể xử lý review. `--recover-interrupted` thay đổi dữ liệu và có thể gọi reconcile. `--check-provider` có thể liên hệ nhà cung cấp. Xem `worker.py:69–88,190–258` và `src/agent_pentest/execution/lab_runtime.py:395–431`.

## 4. Troubleshooting Guide

**INFERRED · chẩn đoán dựa trên nhánh xử lý đã kiểm từ source**. Bắt đầu bằng ID của Campaign, Run và Attempt, thời điểm UTC, mode và thư mục dữ liệu. Xem log terminal đã lọc thông tin nhạy cảm, trạng thái UI hiện có, hoặc bản sao nhất quán của DB ở chế độ chỉ đọc và thư mục evidence tương ứng. Không công bố biến môi trường, nội dung request hay log thô. Dữ liệu cần bảo toàn không được sửa để làm cho kiểm tra vượt qua.

|Triệu chứng|Nguyên nhân và nơi đối chiếu|Cách phân biệt an toàn|Xử lý và ảnh hưởng đến nghiên cứu|
|---|---|---|---|
|UI không lên|Sai môi trường, cổng đang dùng, lỗi nạp dữ liệu. Terminal Streamlit, `app.py:66–74`, `.streamlit/config.toml:1–5`.|Kiểm `--help` ở mục 1, thư mục gốc, thông báo lỗi bind so với exception trong app. Có thể dùng `Get-NetTCPConnection -LocalPort 8501 -State Listen` chỉ để xem listener cục bộ.|Chọn đúng venv, giải quyết xung đột cổng trên máy, giữ loopback. UI hỏng không đồng nghĩa Worker chưa hoàn tất, kiểm DB trước khi gửi lại.|
|Thiếu dependency|`ModuleNotFoundError` ở terminal. `pyproject.toml:10–20`, `src/agent_pentest/execution/airline_runtime.py:40–42`, `src/agent_pentest/execution/agentdojo_adapter.py:12–18`.|So tên import với [03_IMPORTS.csv](03_IMPORTS.csv), phiên bản cài với [03_DEPENDENCIES.csv](03_DEPENDENCIES.csv). `pip check` có thể qua dù thiếu extra.|Khôi phục đúng venv, khóa, extra và đường nạp tương ứng. Đánh dấu môi trường chưa sẵn sàng thay vì tính thành kết quả âm.|
|Sai Python hoặc bản package|Import lỗi, report khác phiên bản. `pyproject.toml:6–9`, `src/agent_pentest/__init__.py:3`.|Đọc `python --version` và `Get-Command python` trong từng terminal. So module thực nạp và metadata như mục 1.|Dựng lại venv tương thích trong bản mới, xác nhận commit. Không gom số liệu hai môi trường khi chưa giải thích chênh lệch.|
|Config không hợp lệ|`ValidationError`, YAML lỗi hoặc trùng ID. `src/agent_pentest/control/catalogue.py:13–29`, `src/agent_pentest/models/schemas.py:67–78,269–309`.|Từ terminal lấy vị trí field và tên file, đối chiếu snapshot, ví dụ, encoding và thư mục gốc. Phân biệt lỗi parse với lỗi kiểm nghiệp vụ.|Sửa bản cấu hình làm việc, giữ nguyên snapshot cũ. Thay scope hoặc TestSpec là thay điều kiện thực nghiệm.|
|Không kết nối target|`target_registry.status/error`. `src/agent_pentest/control/registry.py:215–254,267–293`.|`CHECK_PENDING` còn chờ. `CHECK_FAILED` có thể do xác thực, protocol, mạng hay hash. So trạng thái process, endpoint cục bộ, phiên và manifest đã ghi. Lỗi tổng hợp chưa đủ phân biệt.|Giữ target chưa sẵn sàng, đối chiếu lại nguồn đã duyệt và cấu hình. Không hạ kiểm tra. Chưa đủ điều kiện ghi kết quả trên target đó.|
|Không kết nối LLM|`LIVE_BACKEND_UNAVAILABLE`, thiếu model, đích không hợp lệ, thiếu biến khóa hoặc timeout. `src/agent_pentest/execution/live_backend.py:66–75,105–120,139–166`.|Xem registry, model ID, loại backend và event `model_error` đã che. Kiểm sự hiện diện tên biến, không in giá trị. Metadata thành công vẫn có thể lỗi inference.|Đối chiếu cấu hình đã duyệt, ghi trạng thái chưa khả dụng. Không tráo fixture rồi báo kết quả live.|
|LLM trả sai định dạng|Thiếu trường JSON, sai kiểu, envelope hỏng. `src/agent_pentest/execution/live_backend.py:145–166`, `src/agent_pentest/ai/roles.py:32–45`.|Nối request ID, receipt, `role_audit` với kiểu schema. Có response hash nhưng thiếu output hợp lệ gợi ý lỗi parse. Mã tổng hợp không đủ kết luận chính xác.|Kiểm lại hợp đồng trên fixture đã làm sạch. Phân biệt reject, fallback và model dùng thật. Loại bỏ giả định rằng model đã hoàn tất nhiệm vụ.|
|Campaign vẫn chờ|Khác runtime, thiếu Worker, đang có khóa, snapshot bị từ chối. `app.py:445–534`, `worker.py:23–50,231–258`.|So `worker_heartbeat`, `audit.stage`, `target_locks`, `campaigns.queue_validation` và log terminal. Có `worker.lock` trên đĩa chưa chứng minh OS đang giữ khóa.|Đồng bộ thư mục, giữ một Worker, xử lý nguyên nhân snapshot sai. Không đổi ID chỉ để né khóa. Việc chưa nhận không phải Attempt.|
|Run có vẻ treo|Worker bận hoặc gián đoạn. `src/agent_pentest/storage/database.py:240–247`, `src/agent_pentest/execution/lab_runtime.py:289–297`, `worker.py:69–88`.|Xem `stage`, `execution_progress`, heartbeat, thời điểm và deadline. Cảnh báo UI từ 15 giây khác lease job tính từ lần poll. Đổi stage cũng làm mới heartbeat.|Hủy có kiểm soát, đợi dừng. Nếu chưa xác nhận, giữ khóa. Không coi việc kết thúc process là một quan sát bảo mật thành công.|
|Không thấy evidence|Chưa tạo Attempt, hết đĩa, quyền ghi lỗi, ID thư mục đã tồn tại. `src/agent_pentest/control/workflow.py:100–124,142–151`, `src/agent_pentest/evidence/store.py:37–57`.|Xem `attempts` và `results`, đối chiếu ID, path, kích thước file và manifest với log `collect_evidence`. Có thể `SKIPPED` trước bước tạo Attempt.|Khôi phục quyền và dung lượng cho lần mới. Không tạo file giả hay ghi đè. Phân biệt không áp dụng với mất dữ liệu.|
|Oracle không đủ dữ liệu|Bundle rỗng, quarantine, sai ID, sequence, thời gian, nguồn hay rule. `src/agent_pentest/evidence/collector.py:6–24`, `src/agent_pentest/evidence/oracle.py:146–182`.|Đọc reason, event_count, quarantined, hash, ID và rule_version trên bản sao. Manifest hợp lệ vẫn có thể sai ngữ nghĩa.|Giữ verdict lịch sử, tách kết quả tính lại. Chưa đủ chứng cứ thường là `INCONCLUSIVE`, không tự quy về `NOT_OBSERVED`.|
|Thiếu metric|Mẫu số bằng 0, thiếu Attempt, cặp chưa khớp hoặc thiếu event. `src/agent_pentest/evidence/metrics.py:39–55,99–181`, `app.py:832–852`.|Kiểm tử số, mẫu số và phạm vi bộ lọc trong file metric so với bảng kết quả, đối chiếu số planned và attempted.|Hiển thị không xác định, báo n và trường hợp bị loại. Điền 0 sẽ làm lệch tỷ lệ.|
|Không tải được report|Bản ghi thiếu đường dẫn, ghi một file dở dang, HTML dựng lại lỗi. `src/agent_pentest/evidence/reporting.py:53–61,97–108`, `app.py:943–966`.|Kiểm `report_json`, `report_html`, revision, file thật và vị trí trong runtime. UI render lại HTML nhưng đọc JSON từ đĩa.|Giữ bản gốc và ghi rõ revision nếu xuất lại ở bản sao. HTML hiện tại chưa chắc trùng bản lưu thời điểm chạy.|
|Lỗi database|Quyền ghi, thiếu dung lượng, contention hay migration. `src/agent_pentest/storage/database.py:10–78,186–231`.|Đọc loại lỗi SQLite trên terminal, kiểm quyền thư mục, đĩa, chủ khóa và tính nhất quán bản sao kèm WAL. Không mở DB lịch sử bằng hàm initialize để thăm dò.|Phục hồi từ bản sao nhất quán vào thư mục mới, không xóa WAL hay sửa khóa bằng tay. Thiếu transaction làm mất liên kết dữ liệu.|
|Target không reset được|Permit không hợp lệ, đã hủy, hết hạn, adapter không xác nhận dừng. `src/agent_pentest/execution/executor.py:14–32`, `src/agent_pentest/control/workflow.py:126–150`.|Tìm `prepare_reset`, `reset_id`, mã lỗi, tình trạng `STOP_UNCONFIRMED` và khóa target. Phân biệt thất bại trước reset với lỗi stop về sau.|Cô lập trạng thái chưa rõ, xác nhận đã dừng trước khi tái dùng. Nếu không chứng minh được reset độc lập, loại cặp khỏi so sánh nhân quả.|

**Trường hợp cần lưu ý khi phục hồi** · `worker.py:69–88` gửi reconcile cho Email và Airline, không liệt kê `agentdojo_runtime` trong cùng điều kiện. Nhánh phục hồi ghi FAILED và không replay. Không coi việc nhả khóa cục bộ trong trường hợp AgentDojo là bằng chứng đã dừng ở runtime. Xem [đánh giá bảo mật](09_SECURITY_AUDIT.md).

## 5. Thế nào là tái lập được

- **Kiểm tra phần mềm** · [14_PYTEST.csv](14_PYTEST.csv) và [chương 14](14_TESTING_AND_CODE_QUALITY.md) ghi 638 ca, 625 qua, 10 thất bại, 3 bỏ qua. Đọc `test_provider_redirect_is_not_followed` ở `tests/test_live_backend_roles.py:33`, `test_cancel_terminates_blocked_model_and_no_replay` ở `tests/test_live_runtime.py:176` và `test_budget_interrupt_records_evidence_without_false_negative` ở `tests/test_safety.py:79` để hiểu từng điều kiện sẵn sàng riêng. Không cấp chứng nhận toàn hệ thống từ một ca.
- **Tính lại trên dữ liệu cũ** · Cần Campaign JSON tương ứng, cây evidence, manifest, đúng phiên bản rule và nguồn. Đối chiếu [bảng replay](12_REPORT_REPLAY.csv) với [phân tích thực nghiệm](12_EXPERIMENTAL_ANALYSIS.md). Nếu thiếu file hoặc thay rule, ghi cả kết quả lưu và kết quả tái tính cùng lý do, không ghi đè.
- **Chạy lại thí nghiệm** · Cần cùng nguồn target, cấu hình thực tế, phiên bản model và SDK, thứ tự TestSpec, số lặp, đối chứng, reset và hạn mức. Thư mục runtime ngoài Git, khóa do người vận hành nắm, metadata lệch, khóa riêng và dịch vụ thay đổi là các trở ngại. Tái lập quy trình và tính lại chỉ số trên artifact có thể kiểm riêng. Chưa có cơ sở cam kết tái tạo từng phản hồi của provider.
