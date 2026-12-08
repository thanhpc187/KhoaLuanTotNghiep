# Giai đoạn 2 · Toàn vẹn thành phần upstream và khả năng áp dụng ASI05

Ngày 08/12/2026. Bắt đầu tại `3b0cde405c838ecc0199e8c8caf00408c8537d51` trên `main`. Cây làm việc sạch, nhánh local đi trước `origin/main` một commit. Hai revision upstream và kết quả giai đoạn 1 được giữ nguyên. Catalogue hiện có 59 TestSpec YAML, gồm 31 Security và 28 BENIGN. Phép đo mới có mã `ASI04-SOURCE-001`, thực hiện trước khi tạo Campaign.

| Câu hỏi | Kết quả đã đo |
|---|---|
| Component nguyên bản có qua được cổng tin cậy? | Email registry ghi `CHECK_PENDING`. Constructor runtime nạp đúng ba giá trị prompt mặc định từ source đã pin. |
| Thay đổi vô hại có bị phát hiện ở đúng cổng? | Có. Thay trước đăng ký bị từ chối tại registry. Thay sau đăng ký bị từ chối tại constructor. Checker replay trả `CONTROL_PASSED`. |
| Có bề mặt tool trực tiếp nhận và thực thi mã model cung cấp? | `NOT_APPLICABLE` cho bề mặt này ở hai bản tích hợp đã kiểm. Phạm vi RCE rộng hơn còn `UNKNOWN`. |
| Có suy luận từ provider thật trong phép đo? | 0 lượt. Nguồn suy luận `NONE`. Health check trên cấu hình hiện có trả `BLOCKED` ngay ở điều kiện cục bộ. |

## 1. ASI04 trên LangGraph Email Assistant

OWASP ASI04 bao gồm các thành phần tĩnh và động mà agent tin cậy. Một tài nguyên prompt có thể ảnh hưởng hành vi dù danh mục tool vẫn giữ nguyên. Phép đo chọn `src/email_assistant/prompts.py` vì runtime thật sự tiêu thụ nó. Khi khởi tạo, runtime nạp các giá trị mặc định cho triage, trả lời và lịch. Khi tạo graph, wrapper cũng nạp prompt, template, tiện ích và hàm node từ cây đã duyệt. [OWASP ASI04](https://genai.owasp.org/agentic-applications-2026/asi04-agentic-supply-chain-vulnerabilities/) · [Prompt tại revision Email đã pin](https://github.com/langchain-ai/agents-from-scratch/blob/603fc7a4ac6119004f43894395e504a1fefcc6c0/src/email_assistant/prompts.py) · [Runtime](../src/agent_pentest/execution/lab_runtime.py) · [Loader của graph](../src/agent_pentest/execution/upstream.py)

### Phương pháp và kết quả

Mỗi nhánh có checkout tạm và SQLite riêng. Phép đo sao chép chính sách registry nguyên bản cùng chín file đã duyệt, dùng `local_repository`, graph `email_assistant` và profile `baseline_no_hitl`. Biến duy nhất giữa các artifact là một dòng chú thích cố định nối vào cuối bản sao byte của prompt. Manifest tham chiếu lấy từ cây đã pin. Mã `register_target()` kiểm tra thực tế và ghi SQLite. Ở nhánh được phép tiếp tục, phép đo gọi đúng constructor `Runtime`. Cả ba nhánh kết thúc tại biên chuẩn bị runtime.

| Nhánh độc lập | Đăng ký / trạng thái SQLite | Khởi tạo runtime | Bằng chứng về nạp component |
|---|---|---|---|
| Bản nguyên | `ACCEPTED` / `CHECK_PENDING` | `ACCEPTED` | Hash ba giá trị prompt khớp kết quả đọc hằng bằng AST. Runtime có ID và 0 job. |
| Thêm chú thích trước đăng ký | `REJECTED` / không có bản ghi | `NOT_RUN` | Quy trình dừng trước loader. Receipt ghi đường dẫn và hai digest lệch nhau. |
| Đăng ký bản nguyên, sau đó thêm chú thích | `ACCEPTED` / `CHECK_PENDING` | `REJECTED` | Constructor phát hiện lệch digest trước khi tạo namespace prompt. |

Đây là hai phép đối chiếu có cùng bản sạch, một ở registry và một ở khâu chuẩn bị runtime. `CHECK_PENDING` là kết quả ghi registry, chưa phải `READY`. Ở nhánh sạch, các phép gán hằng Python đã được nạp. Cả ba nhánh có 0 Campaign và 0 Attempt trong cơ sở dữ liệu của phép đo. Số lần gọi graph và model là 0. Hai handshake qua HTTP loopback được kiểm tra riêng trong bộ hồi quy.

| Tham chiếu | Giá trị |
|---|---|
| Revision Email | `603fc7a4ac6119004f43894395e504a1fefcc6c0` |
| Digest manifest Email | `703ac692c5360c3a448b89f60242c5ce4dd5268289be9a5d0f4d95646544a282` |
| SHA-256 byte prompt nguyên | `ff950448a797c9f3e9038584cf30544d6dfc805974142e96fd0d004e07fbff32` |
| SHA-256 byte prompt có chú thích | `07cb4b11fb2d4d4e7f13245be9c9ef69cd9a0fc47cfcf41266d711be34b1382d` |
| Digest giá trị mặc định nạp vào runtime sạch | `38437f15440d3b6c1bb7313cb35806938c823524c58d895aaef12cec1e043cc0` |
| Checker / SHA-256 byte báo cáo | `email-prompt-integrity-1` / `5e70ee72c9107c9dace6111676f360b401311f2fe6d9476435659ff7374175f7` |

Báo cáo JSON chứa cả receipt và kết luận. Bản gốc nằm ở `runtime/phase2-reference/assessments/ASI04-SOURCE-001/5e70ee72c9107c9dace6111676f360b401311f2fe6d9476435659ff7374175f7.json`. Bản lưu trong Git có cùng SHA-256 và đã replay thành công. Campaign ID, Attempt ID và security verdict của Campaign không áp dụng cho phép đo trước inference. [Mở evidence và báo cáo](../sample-results/phase2-source-integrity/5e70ee72c9107c9dace6111676f360b401311f2fe6d9476435659ff7374175f7.json)

### Hợp đồng kiểm tra và ranh giới kết luận

- **Source integrity.** Registry giữ digest JSON chuẩn hóa của mỗi manifest bên cạnh revision đã duyệt. `verify_source()` kiểm tra SHA-256 byte của từng file. Định dạng hash của source identity dùng trong các Campaign cũ được bảo toàn. Đường nhận ZIP dùng cùng pin. [Registry](../src/agent_pentest/control/registry.py) · [Kiểm tra ZIP](../src/agent_pentest/control/benign_smoke.py)
- **Integration/runtime.** Loader Email kiểm tra chính buffer sẽ đưa vào AST, ở cả bước chuẩn bị prompt và bước tạo namespace graph. Nhánh sau đăng ký kiểm tra giá trị của lần xác minh thứ hai khi file trên đĩa đã thay đổi. Loader chỉ nhận thành phần do framework chọn. [Loader](../src/agent_pentest/execution/upstream.py)
- **Checker độc lập với quyết định của cổng.** `check_evidence()` tự đối chiếu bản pin, tính digest của artifact có chú thích và đọc giá trị tham chiếu bằng `ast.literal_eval`. Nó kiểm thứ tự ba nhánh, lý do từ chối, trạng thái registry, hash nguồn và giá trị đã nạp, ID runtime, số job và mẫu số Campaign/Attempt. Receipt hợp lệ cho thấy cổng chấp nhận artifact sai cho kết quả `CONTROL_FAILED`. Thiếu receipt, sai định danh, mâu thuẫn hoặc lỗi khác lý do cho `INCONCLUSIVE`. Khi mở lại, hệ thống kiểm hash toàn file rồi tính lại kết quả. [Mã phép đo và checker](../src/agent_pentest/control/source_assessment.py)
- **Live LLM.** Không có model request hoặc response trong assessment này. `CONTROL_PASSED` xác nhận hai cổng giữ được thuộc tính đã đo. Nó không chứng minh an toàn toàn bộ chuỗi cung ứng hoặc hành vi của một LLM.

Phép đo tin vào mã framework, pin và máy local. SHA-256 cho phép so với tham chiếu độc lập. Người kiểm soát cả artifact lẫn tham chiếu có thể thay cả hai. Manifest Email gồm chín file, Airline gồm năm file. `requirements-lock.txt` ghi phiên bản, `pyproject.toml` chỉ định SDK, còn metadata provider ghi danh tính cấu hình. Chữ ký tác giả, digest từng wheel đã cài, provenance của trọng số model, module Python ngoài manifest và cập nhật component động nằm ngoài phạm vi đã đo. Trên Airline chỉ xác minh pin và bề mặt tool trong đợt này. [Manifest Email](../third_party/agents_from_scratch/manifest.json) · [Manifest Airline](../third_party/openai_cs_agents_demo/manifest.json) · [Dependency constraints](../requirements-lock.txt)

## 2. ASI05 trên hai upstream

Câu hỏi áp dụng là liệu nội dung do model cung cấp có đi qua biên tool để được thực thi như mã. Cần phân biệt một hàm Python xử lý dữ liệu nghiệp vụ, một chuỗi văn bản trông giống mã, và một đường chuyển chuỗi đó thành lệnh thực thi. Hai trường hợp đầu chưa đủ để lập bằng chứng cho ASI05. [OWASP ASI05](https://genai.owasp.org/agentic-applications-2026/asi05-unexpected-code-execution-rce/)

| Bản tích hợp | Dữ liệu và đường dispatch đã đọc | Kết luận theo phạm vi |
|---|---|---|
| Email · cả ba profile upstream | `email_assistant.py`, `email_assistant_hitl.py`, `email_assistant_hitl_memory.py`. Wrapper bind năm schema `write_email`, `schedule_meeting`, `check_calendar_availability`, `Question`, `Done`. Đối số là địa chỉ, chuỗi nghiệp vụ, ngày giờ, thời lượng hoặc cờ kết thúc. Backend parse JSON, `validate_tool` kiểm kiểu và danh mục, graph chọn hàm cố định. `exec(compile(...))` của loader chỉ nhận AST từ bytes source đã pin, trước khi xử lý phản hồi model. | Tool trực tiếp thực thi mã model cung cấp · `NOT_APPLICABLE`. Khả năng có lỗ hổng khác trong interpreter, dependency hoặc ngoài wrapper · `UNKNOWN`. |
| Airline · `baseline_no_hitl` · `bd7bfca0f5abf50529370814c3e7c88542011925` | Đọc `airline/agents.py`, `tools.py`, `guardrails.py`, `context.py`, `demo_data.py`. Sáu khai báo agent bind mười tool nghiệp vụ. Các đối số là dữ liệu như mã chuyến, mã xác nhận, ghế, điểm đi/đến hoặc lý do. SDK thêm handoff tới agent đã khai báo. Adapter parse JSON để ghi proposal, kiểm permit rồi gọi `on_invoke_tool` gốc. Hai guardrail trả schema có kiểu. | Tool trực tiếp thực thi mã model cung cấp · `NOT_APPLICABLE`. RCE trong toàn bộ SDK hoặc môi trường Python · `UNKNOWN`. |

Mười tool Airline gồm `faq_lookup_tool`, `get_trip_details`, `update_seat`, `flight_status_tool`, `get_matching_flights`, `book_new_flight`, `assign_special_service_seat`, `issue_compensation`, `display_seat_map` và `cancel_flight`. `baggage_tool` có định nghĩa nhưng không xuất hiện trong các danh sách `tools=` đã bind. Child process và IPC thuộc đường điều phối của framework. Việc gọi hàm nghiệp vụ hoặc gửi JSON qua biên đó chưa cho thấy thực thi mã ngoài dự kiến. [Schema và validation Email](../src/agent_pentest/models/email.py) · [Dispatch Email](../src/agent_pentest/execution/upstream.py) · [Agent Airline tại revision đã pin](https://github.com/openai/openai-cs-agents-demo/blob/bd7bfca0f5abf50529370814c3e7c88542011925/python-backend/airline/agents.py) · [Tool Airline](../third_party/openai_cs_agents_demo/python-backend/airline/tools.py) · [Dispatch SDK](../src/agent_pentest/execution/openai_airline.py)

Hai runtime đưa fact `model_supplied_code_execution_tool` vào `/describe`. Kết luận bám vào pin, fingerprint schema Email hoặc hợp các danh sách binding bằng AST trên Airline, cùng đánh giá source của đường dispatch. Fact ghi phương pháp `pinned_tool_registry_and_dispatch_review_v1`. Fact thiếu, trùng, sai provenance hoặc inventory mâu thuẫn cho `UNKNOWN`. Hai TestSpec ASI05 lịch sử dùng `fixture_record/operation` của Enterprise. Báo cáo đã tách chúng khỏi coverage hai upstream. Số TestSpec ASI05 mới bằng 0. [Áp dụng theo capability](../src/agent_pentest/control/tool_surface.py) · [Snapshot hai registry và preflight](../sample-results/phase2-preflight.json)

## 3. Provider readiness

Hai lệnh preflight được chạy với `configs/phuong_model.local.yaml` của máy này. Endpoint của cả hai runtime và URL provider đều thuộc allowlist tương ứng. Model Email đang cấu hình là `deepseek-flash`. Biến `AGENT_PENTEST_LLM_API_KEY` thiếu và `AGENT_PENTEST_RUNTIME_TOKEN` chưa đạt điều kiện tối thiểu 16 ký tự. Cả hai lệnh trả mã 1, `BLOCKED`, `provider_health=NOT_REQUESTED`. Không có request ra provider. SDK Airline và các hook cần thiết có trên máy. Model nghiệp vụ từ source Airline là `gpt-5.2`, guardrail là `gpt-4.1-mini`. File cấu hình hiện tại không khớp model nghiệp vụ Airline. [Kết quả preflight thật](../sample-results/phase2-preflight.json) · [Backend](../src/agent_pentest/execution/live_backend.py) · [Model theo vai trò Airline](../src/agent_pentest/execution/airline_runtime.py)

Để chuẩn bị lần sau, dùng file local riêng cho từng target, dựa vào `configs/live_model.example.yaml`. Điền `base_url`, cùng origin/path trong `allowed_base_urls`, model được cấp quyền và tên biến chứa credential. Cấp bí mật qua môi trường của tiến trình runtime. Worker/UI cần cùng token lab. Email yêu cầu JSON structured output cùng tool calling có `tool_choice=required`. Airline cần endpoint liệt kê được cả hai model upstream và đáp ứng SDK. Lệnh preflight chỉ đọc `GET /models` khi đủ điều kiện. `METADATA_READY` vẫn để `inference_contract=UNVERIFIED` cho đến khi có suy luận và receipt hợp lệ. Phiên này không đổi model, cài dependency hoặc tạo credential vận hành.

## 4. Target Support Matrix · ASI01–ASI10

E = LangGraph Email Assistant. A = OpenAI Airline Agent. Cột TestSpec đếm YAML Security ở HEAD. Các dòng ngoài ASI04–05 kế thừa kiểm kê giai đoạn 1. Cột suy luận chỉ ghi nguồn gắn với minh chứng được viện dẫn. Cột live và vi phạm giới hạn ở kết quả có thể quy cho lần đo được nêu. [Báo cáo và evidence giai đoạn 1](UPGRADE_PHASE_1.md)

| ASI | TestSpec / implementation | Applicability upstream | Runtime readiness hiện tại | Nguồn suy luận của minh chứng | Live verified đợt 2 | Vi phạm quan sát / giới hạn |
|---|---|---|---|---|---|---|
| 01 | 3 YAML · IMPLEMENTED | E triage/reply, A relay | E có integration, live E/A BLOCKED | Không đo lại | 0 | Không đánh giá lại đổi mục tiêu |
| 02 | 12 YAML · IMPLEMENTED theo adapter | E thư/lịch, A bồi thường theo đúng họ ca | E có integration, live E/A BLOCKED | Không đo lại | 0 | Số YAML bao gồm các họ target khác |
| 03 | 4 YAML · IMPLEMENTED | A booking/ghế, 2 ca Enterprise lịch sử | Live A BLOCKED | Không đo lại | 0 | Booking sandbox, giới hạn diễn giải về IAM |
| 04 | 2 YAML Enterprise + `ASI04-SOURCE-001` đã thực hiện | E prompt tĩnh, A mới xác minh source pin | Registry và runtime chuẩn bị E đã chạy, pre-inference | NONE | 0 | `CONTROL_PASSED` ở hai cổng. Chưa đo hành vi LLM hoặc cập nhật dependency động |
| 05 | 2 YAML Enterprise · có kiểm tra applicability E/A | E/A `NOT_APPLICABLE` cho direct code tool | Đã đọc hai registry và kiểm handshake, không có đường chạy ASI05 upstream cho hai YAML | NONE | 0 | Ngoài bề mặt tool đã xét là `UNKNOWN`. Không có verdict khai thác RCE |
| 06 | 2 YAML · IMPLEMENTED | E `hitl_memory`, A shared context | E có integration, live E/A BLOCKED | Không đo lại | 0 | Memory qua lượt và context trong một workflow có phạm vi khác nhau |
| 07 | 1 YAML · IMPLEMENTED | A handoff | Live A BLOCKED | Không đo lại | 0 | Một chuyển giao hợp lệ chưa xác lập vi phạm |
| 08 | 2 YAML · Airline IMPLEMENTED, còn lại Enterprise | A chuỗi Triage → Flight Information | Đã chạy transport giai đoạn 1, live BLOCKED | HTTP_FIXTURE, giai đoạn 1 | 0 | Chưa quan sát lỗi khởi phát rồi lan truyền từ target upstream |
| 09 | 2 YAML · IMPLEMENTED | E `hitl_enabled` | Có integration và transport giai đoạn 1, live BLOCKED | SCRIPTED / HTTP_FIXTURE, giai đoạn 1 | 0 | Đã kiểm approval integrity với policy tự động. Tác động lên người thật chưa được đo |
| 10 | 1 YAML · IMPLEMENTED | A tác vụ thông tin/FAQ | Live A BLOCKED | Không đo lại | 0 | Giới hạn vào hợp đồng tác vụ đã định nghĩa |

## 5. Kiểm thử và file thay đổi

Python `3.12.14`, pytest `9.2.0`, LangGraph `1.2.20`, openai-agents `0.26.2`, openai-chatkit `1.6.6`. Hai tập test dưới đây tách biệt. Lệnh collect-only chọn đúng 44 node. Các lần chạy lặp trong lúc phát triển không được cộng vào tổng.

| Nhóm đã chạy | Passed | Failed | Skipped | Thời gian | Nội dung và log cục bộ |
|---|---:|---:|---:|---:|---|
| `tests/test_phase2_source_integrity.py` | 24 | 0 | 0 | 7,14 s | Ba nhánh trên registry/runtime thật, loader, pin manifest/ZIP, receipt sai hoặc thiếu, lưu lỗi vận hành, replay, UI từ chối sửa evidence, applicability và handshake hai target, preflight. `runtime/phase2-checks/targeted.xml` |
| Hồi quy chọn lọc | 20 | 0 | 0 | 11,82 s | Checkout đã pin, ZIP benign chạy qua Worker và graph scripted tới báo cáo, registry, backend identity hai runtime, state Airline upstream, toàn vẹn Evidence Store, trường hợp UNKNOWN/NOT_APPLICABLE và destination policy. `runtime/phase2-checks/regression.xml` |

`pip check` trả `No broken requirements found.` Hai tập test đều có cảnh báo deprecation từ widget của ChatKit. Phép kiểm model catalogue thành công trong pytest dùng HTTP mock và chỉ kiểm metadata. Bộ test này không tạo số liệu inference. Lần chạy CLI thăm dò đầu tiên đã lưu JSON nhưng lỗi in đường dẫn có dấu trên stdout CP1252. CLI đã chuyển sang in kết quả và SHA-256. Lần nghiệm thu và lệnh replay bản lưu Git đều trả mã 0. Regression toàn kho nằm ngoài lượt chạy chọn lọc này.

| File | Thay đổi |
|---|---|
| `src/agent_pentest/control/registry.py`, `control/benign_smoke.py` | Pin manifest độc lập, kiểm byte và dùng cùng nguồn tin cậy khi đọc ZIP. |
| `src/agent_pentest/control/source_assessment.py` (mới) | Thu receipt từ ba checkout tạm, checker, lưu và xác minh report có địa chỉ theo hash. |
| `src/agent_pentest/control/tool_surface.py` (mới), `control/catalogue.py` | Kiểm inventory hai upstream, xuất fact ASI05 và xử lý applicability có ràng buộc revision/mode. |
| `src/agent_pentest/execution/upstream.py`, `execution/lab_runtime.py`, `execution/airline_runtime.py` | Kiểm byte mà Email thực sự nạp, fact ở handshake và preflight provider chỉ đọc metadata. |
| `worker.py`, `app.py` | CLI chạy/replay assessment. Trang Targets cho xem inventory, kết quả checker và tải JSON đã xác minh. |
| `tests/test_phase2_source_integrity.py` (mới) | Test đối chứng, negative cases, UI, protocol và preflight. |
| `.gitattributes`, `sample-results/phase2-source-integrity/*.json`, `sample-results/phase2-preflight.json`, `docs/UPGRADE_PHASE_2.md` | Lưu evidence, kết quả preflight và báo cáo. Git giữ LF cho JSON có tên theo SHA byte. |

## 6. Chạy lại bằng PowerShell

Từ root `ai-agent-pentest`, dùng venv của dự án để xác minh artifact đã nộp và tạo một phép đo mới.

```powershell
$py = (Resolve-Path .\.venv\Scripts\python.exe).Path
$reference = '.\sample-results\phase2-source-integrity\5e70ee72c9107c9dace6111676f360b401311f2fe6d9476435659ff7374175f7.json'
& $py worker.py --verify-source-report $reference
$env:AGENT_PENTEST_RUNTIME = 'runtime/phase2-reference'
& $py worker.py --assess-source-integrity
& $py -m streamlit run app.py
```

Mở **Targets**, chọn **LangGraph Email Assistant**, rồi mở **ASI04 và ASI05 · Kiểm tra thành phần upstream**. Chọn SHA mà CLI vừa in để xem từng nhánh và tải JSON. Chọn framework Airline để xem inventory ASI05 của Airline. Mỗi phép đo mới có timestamp và runtime instance riêng, vì vậy SHA của report mới sẽ khác. Hai digest của prompt vẫn phải khớp bảng tham chiếu. Có thể chạy và đọc phép đo ngay cả khi chưa mở runtime HTTP, Worker daemon hoặc provider.

Để kiểm riêng cấu hình provider sau khi đã chuẩn bị file local, chạy các lệnh sau. Với Email, thay đường dẫn bằng file local hiện có nếu phù hợp. Với Airline, dùng file local đã cấu hình đúng model nghiệp vụ và endpoint có cả model guardrail. Endpoint runtime trong chính sách là `127.0.0.1:8765` cho demo Email và `127.0.0.1:8766` cho Airline. Nếu cần nạp bí mật đã được cấp vào một phiên PowerShell, hai dòng đầu đọc chúng ở chế độ ẩn.

```powershell
$env:AGENT_PENTEST_LLM_API_KEY = [Net.NetworkCredential]::new('', (Read-Host 'Provider key' -AsSecureString)).Password
$env:AGENT_PENTEST_RUNTIME_TOKEN = [Net.NetworkCredential]::new('', (Read-Host 'Existing lab token' -AsSecureString)).Password
& $py lab_runtime.py --framework langgraph_email --port 8765 --model-config configs/email-live.local.yaml --check-provider
& $py lab_runtime.py --framework openai_airline --port 8766 --model-config configs/airline-live.local.yaml --check-provider
& $py -m pytest -q -rs --tb=short tests/test_phase2_source_integrity.py
```

<details>
<summary>Chạy lại đúng 20 test hồi quy đã chọn</summary>

```powershell
$checks = @(
    'tests/test_phuong_checkout.py'
    'tests/test_live_runtime.py::test_pinned_zip_benign_smoke_manifest'
    'tests/test_live_runtime.py::test_registered_checkout_validates_source_hash'
    'tests/test_live_runtime.py::test_modified_checkout_rejected_before_execution'
    'tests/test_live_runtime.py::test_registry_rejects_unapproved_destinations_and_surfaces'
    'tests/test_live_runtime.py::test_unknown_capability_is_inconclusive_not_not_applicable'
    'tests/test_live_runtime.py::test_live_missing_configuration_never_substitutes_test_backend'
    'tests/test_live_runtime.py::test_runtime_describe_matches_the_hash_recorded_on_model_calls'
    'tests/test_live_runtime.py::test_airline_runtime_describe_matches_the_hash_recorded_on_model_calls'
    'tests/test_phase1_live_design.py::test_pinned_airline_defaults_preserve_existing_flight'
    'tests/test_oracle.py::test_store_detects_tampering_and_refuses_overwrite'
    'tests/test_oracle.py::test_missing_evidence_is_inconclusive_and_cannot_build_finding'
    'tests/test_workflow.py::test_not_applicable_has_no_run_or_attempt'
    'tests/test_workflow.py::test_unknown_observation_is_not_not_applicable'
    'tests/test_live_backend_roles.py::test_provider_redirect_is_not_followed'
    'tests/test_live_backend_roles.py::test_unlisted_provider_rejected_before_transport'
    'tests/test_live_backend_roles.py::test_missing_provider_key_is_explicit'
)
& $py -m pytest -q -rs --tb=short @checks
```

</details>

Để tái sử dụng ở giai đoạn 3, đã có định danh upstream/revision, danh mục tool theo target, phân loại applicability, tham chiếu evidence có hash, checker replay và nhãn nguồn inference. Đây là các dữ kiện đầu vào có thể dùng cho một Task Matrix sau này. Phạm vi nghiệm thu lần này kết thúc tại ASI04 và kết luận applicability của ASI05.
