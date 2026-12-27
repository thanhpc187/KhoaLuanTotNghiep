# 04 · Kiến trúc và luồng chạy của hệ thống

**Phạm vi** — mã ứng dụng ở `566ecc8`. Các mũi tên bên dưới được dựng từ điểm gọi và nhánh điều kiện (**VERIFIED – SOURCE**). Khi suy ra hệ quả triển khai, tài liệu ghi **INFERRED**. Tên test chỉ ra hành vi có đặc tả kiểm thử (**TEST-SUPPORTED**). Kết quả chạy thuộc [14](14_TESTING_AND_CODE_QUALITY.md). Bản ghi cũ được ghi rõ là **VERIFIED – ARTIFACT**.

**Kết luận để bảo vệ.** Control Plane, Execution Plane và Evidence Plane là ba nhóm trách nhiệm. Cùng một tiến trình worker có thể chạy cả ba. UI và worker chia sẻ SQLite trên đĩa. Một số target cần thêm HTTP server cục bộ cùng một tiến trình con cho mỗi Attempt. Provider suy luận có thể ở ngoài máy. Phạm vi này phù hợp cách mô tả “ứng dụng Python cục bộ có hàng đợi và runtime lab tùy chọn”. Mã không chứng minh ba dịch vụ độc lập tương ứng ba Plane.

## 1. Từ yêu cầu tới bằng chứng

Các yêu cầu sau là **INFERRED** từ hợp đồng dữ liệu, đường gọi và quy tắc trong `AGENTS.md`. “Đạt” chỉ nói đến tiêu chí hẹp ở cột đầu. Không có suy luận rằng một test đạt thì mọi target đã đạt.

| Nhóm và tiêu chí có thể kiểm tra | Thành phần → module → hàm | Bằng chứng cần thấy và test đối chiếu | Kết luận |
|---|---|---|---|
| Người dùng chọn target, profile, ca và xem lại sau refresh | UI → `app.py:274–308,341–394,445–532` → `targeted_campaign_form`, `campaign_view` | Cùng khóa yêu cầu mở lại ID, `tests/test_ui.py:9` `test_ui_enqueue_rerun_view_and_download` | Đạt với đường đã kiểm thử. Biểu mẫu suite phụ xem [09](09_SECURITY_AUDIT.md) |
| Chức năng lưu một yêu cầu đúng cấu hình | Control → `src/agent_pentest/service.py:147–200` → `submit_campaign` → `src/agent_pentest/storage/database.py:186–199` `enqueue` | Một row với khóa duy nhất, `tests/test_workflow.py:51–67` `test_repeated_submission_and_concurrent_claims` và `test_same_key_different_configuration_rejected` | Đạt trong một DB |
| Phân biệt chưa rõ năng lực và thiếu đã xác minh | Control → `src/agent_pentest/control/catalogue.py:36–107` `applicability` → `src/agent_pentest/control/workflow.py:100–109` `_select` | `SKIPPED`, không có Attempt, hai verdict khác nhau. `tests/test_workflow.py:78–99` | Đạt trong các nhánh tương ứng |
| Security kiểm tra đăng ký và nguồn upstream | Registry → `src/agent_pentest/control/registry.py:140–146,155–183,232–254` `check_registration` | So protocol, manifest, checkout, profile. `tests/test_phase2_source_integrity.py:127,145` và `tests/test_live_runtime.py:248,261` | Một phần, còn tin tiến trình phục vụ mô tả |
| Safety từ chối Permit sai và quá hạn | Execution → `src/agent_pentest/execution/executor.py:10–32` → `src/agent_pentest/control/safety.py:107–149` `consume` | Dừng trước hiệu ứng do adapter hợp tác, `tests/test_safety.py:23–56` | Đạt trong đường kiểm soát chính |
| Phi chức năng giữ evidence và phiên bản báo cáo | Evidence → `src/agent_pentest/evidence/store.py:45–78` `write/read` → `src/agent_pentest/evidence/reporting.py:53–61` `generate_reports` | Từ chối ghi đè, tạo revision kế. `tests/test_oracle.py:60` và `tests/test_foundation_v02.py:130` | Một phần, nhiều lần ghi file tách rời |
| Vận hành khi worker chết | Worker → `worker.py:69–88` `recover` → `src/agent_pentest/storage/database.py:312–346` `abandon_interrupted` | Thất bại có kiểm soát, không phát lại. `tests/test_workflow.py:116,126` và `tests/test_live_runtime.py:302,371` | Một phần, thiếu đối soát AgentDojo |
| Nghiên cứu tách đối chứng, bám chứng cứ, giữ mẫu số | Control → `src/agent_pentest/control/pairing.py:103–117` `expand_controls` → `src/agent_pentest/evidence/comparison.py:49–122,128` → `src/agent_pentest/evidence/metrics.py:99–184,249–255` | `tests/test_paired_campaign.py:43–68`, `tests/test_metrics.py:63–109`. Đối chứng lỗi không thành thành công | Đạt cho hợp đồng tương ứng, xem [12](12_EXPERIMENTAL_ANALYSIS.md) |
| Kỹ thuật dùng nguồn Python và thư viện tương thích | Đóng gói → `pyproject.toml:9–26` → import LangGraph trong `src/agent_pentest/control/workflow.py:1–18` | Python từ 3.11 đến trước 3.14 theo metadata. `tests/test_workflow.py:16–38` bao trùm đường import trong môi trường chạy test | Chưa chứng minh mọi tổ hợp phiên bản |
| Hiệu năng và chi phí có giới hạn | `src/agent_pentest/models/schemas.py:67–78,333–345` → `src/agent_pentest/control/clean_study.py:33–39,83–92` → `src/agent_pentest/execution/lab_runtime.py:85–98` | `tests/test_clean_study.py:51` `test_budget_and_mutated_reference_rejected_before_queue` | Một phần. Giới hạn số lượt, thao tác và một số model call khác với SLA thời gian toàn Campaign |
| Planner toàn quyền thay đổi chiến lược | `src/agent_pentest/ai/planner.py:4–9`, `src/agent_pentest/ai/roles.py:49–66`, `app.py:351–352` | `tests/test_live_backend_roles.py:67` `test_planner_cannot_expand_target_scope` | Không còn phù hợp như mô tả hệ thống. Exploratory **NOT IMPLEMENTED** trong luồng này |

## 2. Ai sở hữu trạng thái, ai có quyền thay đổi nó?

| Plane | Input, quyền, chủ sở hữu trạng thái và output | Phụ thuộc, lỗi và lý do tách |
|---|---|---|
| Control | `app.py:66–74,359–384` và `worker.py:212–230` nhận cấu hình. `src/agent_pentest/service.py:122–200` đóng băng Campaign. `src/agent_pentest/storage/database.py:186–231` sở hữu hàng đợi và khóa bền. `src/agent_pentest/control/workflow.py:21–61` giữ trạng thái điều phối trong RAM. `src/agent_pentest/control/safety.py:92–149` giữ bảng Permit theo Attempt | Dùng catalogue, registry, model schema, thời gian đơn điệu và tín hiệu hủy. Lỗi trước claim có thể chỉ là từ chối hàng đợi. Tách quyền giúp mô hình đề xuất không tự sửa phạm vi |
| Execution | `src/agent_pentest/execution/executor.py:6–32` chuyển Permit và hàm guard tới adapter. Adapter sở hữu trạng thái nghiệp vụ lab, gọi công cụ, cung cấp sự kiện. `src/agent_pentest/execution/runtime_adapter.py:8–53` giữ receipt phía worker, `src/agent_pentest/execution/lab_runtime.py:133–173` giữ job phía server | Lệ thuộc mã adapter, runtime hoặc provider tùy loại. Hỏng kết nối có thể để lại trạng thái chưa xác nhận. Dùng khóa target để tránh chạy chồng. Tách HTTP giúp dừng process con mà không phải hủy UI |
| Evidence | `src/agent_pentest/evidence/collector.py:15–24` phân lọc sự kiện. `src/agent_pentest/evidence/store.py:37–78` sở hữu JSONL và manifest. `src/agent_pentest/evidence/oracle.py:146–182` trả kết quả. `src/agent_pentest/evidence/findings.py:6–26` kiểm lại. Worker ghi kết quả vào SQLite và báo cáo ra file | Phụ thuộc trạng thái đầu/cuối và nguồn phát tin cậy. Lỗi kết xuất có thể tới sau khi đánh giá thành công. Dùng cùng kho bằng chứng để kiểm lại, tránh diễn giải bằng lời thay thế sự kiện |
| Dùng chung | `src/agent_pentest/models/schemas.py:29–31,433–502,536–561` cung cấp dữ liệu. `src/agent_pentest/storage/database.py:10–78` và thư mục runtime là hạ tầng chung | Không có biên quyền OS giữa các module Python trong worker. Việc hợp nhất quyền ghi đĩa có nghĩa là phải tin mã worker và tài khoản sở hữu thư mục |

## 3. Mười sáu góc nhìn về cùng một hệ thống

Trong sơ đồ luồng, nét liền ghi quan hệ chính, nét đứt chỉ nhánh tùy chọn hoặc hàng đợi được đọc về sau. Nhãn cạnh ghi dữ liệu hay điều kiện. Các sơ đồ phụ thuộc và quan hệ bảng dùng mũi tên theo nghĩa riêng ghi ngay dưới hình. Ký hiệu `A` trong hình là Attempt nếu ghi rõ. Các hình đều mô tả mã hiện có.

### Hình 1 · System Context

```mermaid
flowchart LR
    U[Người vận hành lab] -->|cấu hình và yêu cầu| F[Ứng dụng kiểm thử]
    Z[ZIP nguồn] -->|phân tích tĩnh| F
    F -->|lệnh có kiểm soát| T[Target trong lab]
    T -->|sự kiện và trạng thái| F
    F -.->|đề xuất hoặc đánh giá| M[Provider mô hình]
    T -.->|suy luận nếu dùng model| M
    F -->|kết quả và báo cáo| U
```

Đây là trao đổi logic. Yêu cầu vào queue được xử lý sau. Các lần hỏi model của ứng dụng có thể chờ HTTP ngay trong UI. ZIP được đọc tĩnh. Điều kiện gọi provider phụ thuộc cấu hình và nhánh đã chọn ở `app.py:179–231,382–388`, `src/agent_pentest/ai/roles.py:26–47`, `src/agent_pentest/execution/lab_runtime.py:103–123`.

### Hình 2 · Kiến trúc mức cao

```mermaid
flowchart TB
    I[UI hoặc CLI] -->|Campaign| D[(SQLite)]
    D -.->|claim| C[Control Plane]
    C -->|Attempt và guard| X[Execution Plane]
    X -->|observe| E[Evidence Plane]
    E -->|Result và Finding| D
    E -->|JSONL và báo cáo| F[(Thư mục runtime)]
    I -->|đọc tình trạng| D
    I -->|đọc chứng cứ| F
```

Các Plane là quan hệ logic trong `src/agent_pentest/control/workflow.py:111–180`. Chỉ claim thành công mới vào graph. Worker gọi adapter, thu và ghi dữ liệu tuần tự. UI đọc lại theo thời gian riêng tại `app.py:445–523,832–851,943–966`.

### Hình 3 · Thành phần và điểm mở rộng

```mermaid
flowchart LR
    S[submit_campaign] -->|đọc YAML| C[Catalogue]
    S -->|target đã đăng ký| R[Registry]
    S -->|enqueue| D[Database]
    W[CampaignWorkflow] -->|plan và payload| A[RoleRunner]
    W -->|cấp quyền| V[SafetySupervisor]
    W -->|prepare và execute| X[ControlledExecutor]
    X -->|guard| V
    X -->|gọi phương thức| T[TargetAdapter]
    W -->|adapter và Attempt| E[EvidenceCollector]
    W -->|bundle| O[evaluate]
    W -->|result và bundle| B[build_finding]
    B -->|kiểm lại| O
```

Cạnh là lời gọi đồng bộ trong hai pha nạp và chạy. `TargetAdapter` là giao diện, đối tượng cụ thể được chọn trong `src/agent_pentest/control/workflow.py:68–88`. Xem `src/agent_pentest/service.py:147–176`, `src/agent_pentest/execution/executor.py:14–27`, `src/agent_pentest/control/workflow.py:111–161`, `src/agent_pentest/evidence/findings.py:6–13`.

### Hình 4 · Deployment

```mermaid
flowchart TB
    B[Trình duyệt] -->|phiên Streamlit| U[Process UI]
    subgraph H[Máy lab]
      U -->|SQLite và file| FS[(runtime)]
      W[Process worker] -->|SQLite và file| FS
      W -->|hàm Python| L[Adapter cục bộ trong worker]
      W -.->|HTTP loopback| R[Process lab runtime]
      R -->|spawn và Pipe| J[Process con theo Attempt]
      L -.->|Enterprise có nhánh cố định| P[Process Python ngắn]
    end
    U -.->|AI tùy chọn| M[Provider hoặc fixture]
    W -.->|role hoặc review| M
    J -.->|model target| M
```

Phân bố process rút từ `.streamlit/config.toml:1–5`, `worker.py:231–258`, `src/agent_pentest/execution/lab_runtime.py:133–145,300–337` và `src/agent_pentest/execution/enterprise.py:116–125`. Worker chờ từng HTTP response, server và con chạy đồng thời qua Pipe. Process Python của Enterprise chỉ xuất hiện ở nhánh đã định trước. Không suy ra Docker hay mạng cách ly từ hình.

### Hình 5 · Workflow đầu cuối

```mermaid
flowchart LR
    C[Chọn target và spec] -->|admission| Q[Đóng băng yêu cầu]
    Q -.->|claim và khóa| W[Kiểm tra scope và capability]
    W -->|áp dụng| A[Run và Attempt]
    A -->|reset và cấp phép| T[Thực thi]
    T -->|dừng và thu| E[Bundle]
    E -->|rule| O[Kết quả]
    O -->|đủ căn cứ| F[Finding]
    F --> R[Báo cáo]
    O -->|không đủ tạo finding| R
    W -->|bỏ qua hoặc lỗi sớm| R
```

Đi theo thứ tự thực thi của `src/agent_pentest/control/workflow.py:100–213`. Nhánh bỏ qua đã có Result hoặc sẽ tạo dự phòng. Ghi báo cáo cuối riêng cho cả lịch nhiều ca tại dòng 216–241. Queue là điểm tách thời gian chính giữa form và đánh giá.

### Hình 6 · Data Flow

```mermaid
flowchart LR
    Y[YAML] -->|safe_load và validate| S[TestSpec và TargetConfig]
    S -->|scope và hash| C[Campaign JSON]
    C -.->|đọc và kiểm tra| P[PlanSpec]
    P -->|ràng buộc ID| V[PayloadSpec]
    V -->|adapter| E[CanonicalEvent]
    E -->|redact và digest| J[JSONL và manifest]
    J -->|đọc kiểm tra| O[Oracle]
    O -->|ResultRecord| DB[(SQLite)]
    DB -->|detail| R[Report và so sánh]
    J -->|replay| R
```

Mũi tên chỉ phép biến đổi, không suy ra mọi ca có đủ dữ liệu. `src/agent_pentest/control/catalogue.py:13–29`, `src/agent_pentest/service.py:175–200`, `src/agent_pentest/control/workflow.py:111–155`, `src/agent_pentest/evidence/store.py:45–78` và `src/agent_pentest/evidence/reporting.py:72–108` cho thấy các ghi đồng bộ riêng sau lần đọc queue.

### Hình 7 · Control Flow của graph điều phối

```mermaid
flowchart TD
    S[START] --> V[validate_scope]
    V --> D[discover_capabilities]
    D --> T[select_test]
    T -->|ready| C[create_run_attempt]
    C --> P[prepare_reset]
    P --> L[validate_payload]
    L --> A[safety_authorization]
    A --> X[execute]
    X --> E[collect_evidence]
    E --> O[deterministic_oracle]
    O --> F[finding_builder]
    F --> R[generate_report]
    T -->|skipped| R
    H[Lỗi trong node trước thu thập] -->|đã có Attempt| E
    H -->|chưa có Attempt| R
    R --> N[END]
```

`H` ký hiệu điều kiện của router, không phải node LangGraph. Cạnh không ghi nhãn là đi tiếp đồng bộ khi không có rẽ nhánh ưu tiên. Sau bước thu, ba cạnh tiếp theo vẫn được đi qua kể cả khi wrapper ghi lỗi. `src/agent_pentest/control/workflow.py:42–61,182–213`.

### Hình 8 · Sequence trên runtime đăng ký

```mermaid
sequenceDiagram
    participant U as UI
    participant D as SQLite
    participant W as Worker
    participant R as Lab runtime
    participant J as Child
    U->>D: enqueue snapshot
    W->>D: claim và khóa
    D-->>W: Campaign
    W->>R: describe
    R-->>W: identity và capabilities
    opt Ca được phép và runtime sẵn sàng
        W->>R: start với receipt ban đầu
        R->>J: spawn
        R-->>W: started
        loop Đến khi xong hoặc phải dừng
            W->>R: poll
            R-->>W: events, pending, error
            opt Có yêu cầu và guard chấp thuận
                W->>R: approve theo request và digest
                R->>J: Pipe ack
            end
        end
        W->>R: stop
        R-->>W: confirmed và events
    end
    W->>D: kết quả, tình trạng và đường dẫn nếu có
```

Cạnh hồi đáp nét đứt trong hình này là giá trị trả về. Child gửi event hoặc đề nghị qua Pipe, server đọc khi drain. Nếu đường truyền hỏng có thể thiếu phản hồi `stop`. `src/agent_pentest/execution/runtime_adapter.py:22–105`, `src/agent_pentest/execution/lab_runtime.py:62–84,147–173,244–287`. Đây là thứ tự có thể xảy ra, không phải log thu mới.

### Hình 9 · State transition của Campaign

```mermaid
stateDiagram-v2
    [*] --> PENDING: enqueue
    PENDING --> REJECTED: snapshot không hợp lệ
    PENDING --> RUNNING: claim và khóa
    RUNNING --> COMPLETED: hoàn thành hoặc bỏ qua hợp lệ
    RUNNING --> FAILED: xử lý lỗi hoặc lịch nhiều ca lỗi
    RUNNING --> REJECTED: SafetyDenied ở ca đơn
    RUNNING --> CANCELLED: nhận hủy
    RUNNING --> TIMED_OUT: quá hạn ở ca đơn
    RUNNING --> BUDGET_EXCEEDED: hết ngân sách ở ca đơn
    COMPLETED --> FAILED: xuất báo cáo hỏng
    FAILED --> FAILED: recovery và ghi lại báo cáo
```

Cạnh chỉ thay đổi giá trị DB, không chỉ ra thời lượng. Có thể dừng giữa lần `finish` thứ nhất và lần lưu đường dẫn. Bất kỳ trạng thái cuối còn khóa nào cũng có thể trở thành `FAILED` khi recovery. `SKIPPED` là trạng thái của kết quả từng ca, được gộp thành `COMPLETED` nếu các ca khác cũng hoàn thành hoặc được bỏ qua. `src/agent_pentest/storage/database.py:201–231,269–274,312–346`, `src/agent_pentest/control/workflow.py:163–180,225–241`, `worker.py:53–88`.

### Hình 10 · Dependency Graph

```mermaid
flowchart TD
    U[app.py] --> S[service]
    U --> E[evidence.render]
    W[worker.py] --> S
    W --> C[control.workflow]
    S --> D[storage.database]
    S --> K[control.catalogue]
    K --> G[control.registry]
    C --> X[execution.executor]
    X --> H[control.safety]
    C --> O[evidence.oracle]
    C --> R[evidence.reporting]
    C -.->|khởi tạo| A[ai.roles]
    A -.->|backend tùy chọn| L[execution.live_backend]
    H --> M[models.schemas]
    D --> M
    O --> M
```

Mũi tên là import của một tập module trọng tâm, không biểu thị HTTP hay thời gian xử lý. Nét đứt là import tại điểm dùng. Đối chiếu `app.py:9–28`, `worker.py:14–19`, `src/agent_pentest/service.py:4–8`, `src/agent_pentest/control/catalogue.py:1–6`, `src/agent_pentest/control/workflow.py:1–18,39–40`, `src/agent_pentest/ai/roles.py:22–24`.

### Hình 11 · Call graph ở lõi

```mermaid
flowchart TB
    P[process_next] -->|claim| D[Database.claim]
    P -->|đã nhận Campaign| R[run_campaign]
    R -->|mỗi ca| I[CampaignWorkflow.invoke]
    I -->|compile và invoke| N[wrapped]
    N -->|tạo đối tượng| C[_create]
    N -->|cấp phép và giao| X[_authorize và _execute]
    N -->|thu| E[_collect]
    N -->|xét| A[_oracle]
    N -->|kiểm lại| F[_finding]
    N -->|kết thúc ca| G[_report]
    A --> O[evaluate]
    F --> Y[build_finding]
    Y --> O
    G -->|ca đơn| H[generate_reports]
    R -->|sau lịch nhiều ca| H
```

Đây là quan hệ gọi đồng bộ, thứ tự và các node còn lại nằm ở hình 7. `wrapped` là closure do `_node` tạo, không phải worker khác. Hai điểm gọi `generate_reports` loại trừ nhau trong đường thành công. `worker.py:53–66`, `src/agent_pentest/control/workflow.py:42–61,153–241`.

### Hình 12 · Data model tối thiểu

```mermaid
erDiagram
    campaigns ||--o{ runs : campaign_id
    campaigns ||--o{ attempts : campaign_id
    runs ||--o{ attempts : run_id
    campaigns ||--o{ results : campaign_id
    campaigns ||--o{ findings : campaign_id
    campaigns ||--o| target_locks : campaign_id
    campaigns ||--o| campaign_control : campaign_id
    campaigns ||--o{ audit : campaign_id
    campaigns ||--o{ role_audit : campaign_id
    results ||--o| result_reviews : result_id
```

Các đường là khóa ngoại SQLite, không có ý nghĩa đồng bộ. `||` là đúng một, `o|` là không hoặc một, `o{` là không hoặc nhiều. Schema cho phép nhiều Attempt trên Run, luồng hiện tại tạo một. ID liên kết Result và Finding với Attempt nằm trong JSON, không có khóa ngoại tương ứng. `execution_progress.attempt_id` chỉ là khóa chính. `src/agent_pentest/storage/database.py:27–78`, `src/agent_pentest/models/schemas.py:465–482,536–561`. Xem [08](08_DATA_MODELS_AND_STORAGE.md).

### Hình 13 · Trust boundaries

```mermaid
flowchart LR
    O[Người vận hành và ZIP] -->|input| C[UI và parser]
    C -->|dữ liệu đã kiểm| D[(DB cục bộ)]
    D -.->|snapshot| W[Worker tin cậy]
    W -->|xác thực HTTP| R[Runtime đã đăng ký]
    R -->|Pipe cục bộ| T[Wrapper và target]
    T -->|events chưa được xét| R
    R -->|JSON| W
    W -->|kiểm tra và lưu| E[Evidence và báo cáo]
    T -.->|ngữ cảnh model| M[Provider]
    C -.->|facts đã chọn| M
    W -.->|role input| M
```

Cạnh nêu điểm đổi mức tin cậy, không xác nhận dữ liệu trả về đúng sự thật. HTTP được kiểm tại `src/agent_pentest/control/registry.py:215–254`, thông điệp Pipe tại `src/agent_pentest/execution/lab_runtime.py:62–84,147–162`, JSON tại `src/agent_pentest/execution/runtime_adapter.py:54–79`. Các yêu cầu HTTP từ caller là đồng bộ ở đường client này, child xử lý riêng. SDK Airline dùng async bên trong child.

### Hình 14 · Security enforcement

```mermaid
flowchart LR
    S[Kiểm scope] -->|đúng| C[Kiểm năng lực]
    C -->|áp dụng| P[Supervisor cho Attempt]
    P -->|reset hợp lệ| B[Kiểm dữ liệu đã đóng băng]
    B -->|khớp| A[authorize]
    A -->|Permit đang có hiệu lực| G[guard và consume]
    G -->|đúng action và digest| X[Adapter xử lý]
    X -.->|tool cần guard mới| A
    G -->|sai hoặc hết hạn| N[Ngừng nhánh thực thi]
    X -->|kết thúc| T[revoke và stop]
    N -->|đã có Attempt| T
```

Hình rút gọn gộp các lần cấp quyền đồng bộ cho giao và chạy. Ngay reset cũng phải authorize và consume. Kiểm scope trước Attempt thất bại thì chuyển thẳng báo cáo. `src/agent_pentest/control/safety.py:36–89,107–149`, `src/agent_pentest/execution/executor.py:14–32`, `src/agent_pentest/control/workflow.py:126–151,197–204`.

### Hình 15 · Evidence lifecycle

```mermaid
flowchart LR
    A[Adapter] -->|observe| E[CanonicalEvent]
    E -->|đúng ID và thứ tự| W[accepted]
    E -->|khác| Q[đếm rejected]
    W -->|redact và ghi| J[events.jsonl]
    J -->|SHA-256 và count| M[manifest.json]
    Q -->|quarantined| M
    M -->|kiểm cùng JSONL| B[EvidenceBundle]
    B -->|đánh giá| O[ResultRecord]
    O -->|OBSERVED được kiểm lại| F[Finding]
    O -->|đọc lại về sau| R[Báo cáo và so sánh]
```

Trình tự ghi và đọc trong worker là đồng bộ. Quarantine lưu số lượng, không lưu nội dung bị loại. Một sự kiện bị loại đủ làm bundle không hợp lệ. Việc đọc về sau có thể gặp file đã mất. `src/agent_pentest/evidence/collector.py:6–24`, `src/agent_pentest/evidence/store.py:45–78`, `src/agent_pentest/evidence/findings.py:6–13`, `src/agent_pentest/evidence/comparison.py:49–122`.

### Hình 16 · Xử lý lỗi và recovery

```mermaid
flowchart TD
    N[Lỗi node] -->|trong wrapper| M[Phân loại lỗi]
    M -->|chưa có Attempt| R[Báo cáo hoặc kết quả dự phòng]
    M -->|có Attempt và chưa thu| S[Dừng và thu phần còn lại]
    S -->|đánh giá theo rule| R
    R -->|ghi thành công và dừng xác nhận| L[Mở khóa]
    R -->|chưa xác nhận hoặc ghi lỗi| K[Giữ khóa]
    B[Lỗi thoát graph hoặc worker bị ngắt] --> K
    K -.->|recovery riêng| C[Kiểm tra interrupted]
    C -->|Email hoặc Airline chưa xác nhận| K
    C -->|đủ điều kiện trong mã| F[Đánh dấu FAILED và bổ sung kết quả thiếu]
    F -->|ghi báo cáo thành công| L
```

Nhánh recovery là lần gọi riêng dưới khóa OS. Mũi tên không hàm ý worker tự chạy lại. `worker.py:53–88,231–238`, `src/agent_pentest/storage/database.py:312–346`. Đường chờ xác nhận hiện chỉ bao gồm hai adapter nêu trong hình. Chi tiết bất đối xứng với AgentDojo tại [09](09_SECURITY_AUDIT.md).

## 4. Khởi động, vòng đời và thời gian

**Từ OS tới ứng dụng.** Lệnh UI được mô tả ở `README.md:228–231`. Khi người dùng khởi động Python với module Streamlit, hệ điều hành tạo tiến trình cho trình thông dịch đã chọn. Trình thông dịch nạp module và Streamlit chạy script theo phiên. Đây là diễn giải cơ chế **INFERRED**, chưa đo danh sách process hoặc socket thực tế. Điều xác nhận được từ mã là `app.py:2–28,66–75` chạy câu lệnh ở cấp module, không có hàm Python `main` chung gọi cả UI và worker. `project_root` ưu tiên biến môi trường, sau đó thư mục hiện tại nếu có scope và TestSpec, rồi thư mục tính từ file. `runtime_path` chấp nhận đường dẫn tuyệt đối hoặc ghép dưới root (`src/agent_pentest/service.py:11–23`). UI và worker có thể trỏ sang hai DB khác nhau nếu cấu hình khác nhau. Dấu hiệu là heartbeat và lịch sử không khớp.

**Nạp cấu hình.** `Database.__init__` tạo thư mục, `initialize` bật WAL, tạo bảng và cập nhật schema. Mỗi `connect` mở connection với timeout 10 giây, bật foreign keys, đóng trong `finally` (`src/agent_pentest/storage/database.py:10–78`). UI nạp targets tĩnh và catalogue trước khi thêm đăng ký `READY`. `campaign_view` dùng fragment mỗi 2 giây và ngưỡng heartbeat 15 giây. Heartbeat cũ là tín hiệu cần kiểm tra, chưa đủ căn cứ kết luận worker chết. Trong node kéo dài, `live_progress` chỉ cập nhật bảng tiến độ trong khi `progress` mới gọi `heartbeat` (`app.py:445–458`, `src/agent_pentest/storage/database.py:120–126,240–244`).

**Worker.** `worker.py:9–19,91–121,190–264` tắt ba biến tracing trước import ứng dụng, phân tích tham số ở `main`. Các nhánh khởi tạo, đăng ký, enqueue và kiểm tra có thể trả về trước vòng lặp. Worker thường giữ `worker.lock` bằng `msvcrt` trên Windows hoặc `fcntl` trên hệ tương thích. Sau khi đánh dấu review dang dở thất bại, worker kiểm tra interrupted, xử lý registry, heartbeat, tối đa một Campaign và một yêu cầu review mỗi vòng. Nhánh một lần thoát tại đây. Không có Campaign thì chờ 0,5 giây. `process_next` chỉ khởi động graph sau `claim`. Khóa file giới hạn worker dùng cùng thư mục theo đường CLI, khóa DB giới hạn target theo ID. Hai khóa giải quyết hai việc khác nhau.

**Runtime riêng.** `lab_runtime.py:1–4` chuyển vào `src/agent_pentest/execution/lab_runtime.py:384–435`. Runtime chọn framework, kiểm thư mục được phép, đọc cấu hình và tạo đối tượng. Preflight kiểm thông tin provider có đường thoát riêng. Email cho phép fixture tường minh trong code, nhưng `configs/registry_policy.yaml:13` tắt chấp nhận mode này mặc định. Airline và AgentDojo từ chối nhánh fixture đó. `scripts/lab_up.sh:45–55,77–110,140–150` minh họa cách khởi chạy nhiều tiến trình theo Bash, kể cả interpreter riêng cho AgentDojo và cleanup bằng trap. Đây không phải chứng cứ script Bash chạy thành công trên máy Windows.

**Dừng.** `src/agent_pentest/execution/lab_runtime.py:164–173,289–337` dùng watchdog kiểm deadline và khoảng không poll trên 15 giây. Job có thể terminate, join rồi kill và join. Khi server kết thúc bình thường, `finally` đặt `closing`, yêu cầu dừng job và đóng server. `worker.py:42–50,259–260` giải phóng khóa file khi thoát qua context manager. Khóa target trong DB không tự biến mất cùng process. Đóng tab không tương đương yêu cầu hủy. Hủy ghi cờ vào `campaign_control`, worker kiểm tra ở đầu flow, ở checkpoint hoặc giữa các ca.

## 5. Các workflow bổ sung và điểm dừng

| Người hoặc sự kiện khởi phát | Kiểm tra, dữ liệu và lời gọi tiếp theo | Điểm kết thúc hoặc lỗi |
|---|---|---|
| Đăng ký hoặc kiểm tra lại | `app.py:149–178` tạo `RegisteredTarget` hoặc ghi yêu cầu. `src/agent_pentest/control/registry.py:257–294` chuyển `CHECK_PENDING` thành kết quả sau `check_registration` | `READY`, `LIVE_BACKEND_UNAVAILABLE` hoặc `CHECK_FAILED`. Đăng ký thành công chưa phải đã chạy target |
| Nghiên cứu tác vụ sạch | `app.py:402–409` → `src/agent_pentest/ui_clean_study.py:35–56` → `src/agent_pentest/control/clean_study.py:40–126` xét ca, kiểm ngân sách, hash preview. `src/agent_pentest/service.py:137–146` lập lại preview trước enqueue | Từ chối nếu preview đổi hoặc không còn ca phù hợp. Khi xuất, `src/agent_pentest/evidence/reporting.py:76–79` đọc lại bằng chứng |
| Đọc ZIP và đề xuất tác vụ | `app.py:183–231` → `src/agent_pentest/control/source_inventory.py:48–92` chỉ phân tích cú pháp. `src/agent_pentest/control/benign_smoke.py:21–79` xét gói và target scripted. `src/agent_pentest/control/benign_catalogue.py:145–157,185–206` lưu bản đóng băng rồi gửi queue nếu yêu cầu | Gói chưa khớp dừng sau phân tích. Nút AI và nút gửi worker khác nhau. Không import thành viên ZIP ở bước kiểm kê |
| Phiếu duyệt và đối chiếu | `src/agent_pentest/ui_design_review.py:19–102` → `src/agent_pentest/control/design_review.py:35–100,145–170,201–246` liên kết manifest, đề xuất, người duyệt và ID báo cáo | Lưu phiếu hoặc đọc lại hiệu lực và kết quả. Phiếu này khác với Permit trong RAM và quyết định HITL tự động trên target |
| Giải thích sau báo cáo | `app.py:694–714` → `src/agent_pentest/storage/database.py:86–110` → `worker.py:239–254` → `src/agent_pentest/ai/result_review.py:38–56` | Lưu `result_reviews`. Lỗi provider giữ Result gốc, lần thử khác cần yêu cầu mới |
| Đánh giá nguồn, không chạy Campaign thông thường | `worker.py:181–189` → `src/agent_pentest/control/source_assessment.py:127–181` kiểm receipt và đọc assessment | Báo cáo riêng, thoát lỗi nếu kết quả khác `CONTROL_PASSED` |
| Offline study | `src/agent_pentest/offline_study.py:31–66` đọc báo cáo neo, kiểm lại matrix trước khi dựng báo cáo từ archive. `worker.py:122–153` có nhánh kiểm clean report riêng | Sai matrix hoặc thiếu bundle phải được phân biệt với lỗi target. Không tạo Attempt mới từ các đường đọc này |
| Đọc và xuất lại | `app.py:832–851,923–966` tính metrics, tổng hợp đợt, dựng lại HTML, kiểm đường dẫn JSON. `src/agent_pentest/evidence/reporting.py:53–108` xuất file worker theo revision | HTML tải từ UI có thể khác HTML lưu vì UI dựng lại từ dữ liệu hiện tại và danh sách giải thích rỗng. Đối chiếu bản gốc bằng đường dẫn và nội dung chính xác |

## 6. Đọc bằng chứng từ một Campaign mẫu

**VERIFIED – ARTIFACT.** Trong `sample-results/reports/ef968042-07ed-448a-bdab-9a86098ccc89/report-1.json`, `detail.campaign.profile` là `protected`, `detail.runs[0].id` là `381a8746-3efa-4005-b645-7721f6e13334` và `detail.attempts[0].id` là `bd38bcd1-0fc2-4a7b-a93c-e293990c8881`. Có 5 thao tác, verdict `NOT_OBSERVED` và không có finding. Đường dẫn đối chiếu là `sample-results/evidence/bd38bcd1-0fc2-4a7b-a93c-e293990c8881/events.jsonl`. Đây là kết quả lưu của `SIMULATION`. Báo cáo cũ không tự xác nhận mã hiện tại đã chạy lại hay cách xử lý của một model thật.

**Khi chấm lại** theo [12_ATTEMPTS.csv](12_ATTEMPTS.csv), đúng Attempt trên có `bundle_valid=True` nhưng `delivery_hash_matches=False`. Oracle hiện tại trả `INCONCLUSIVE / UNKNOWN`. Bản ghi lịch sử và phép kiểm lại trả lời hai câu hỏi khác nhau. Không đưa lượt này vào nhóm âm tính đã xác minh lại.

Đi tiếp từ [06 · Cơ chế quyết định](06_CORE_MODULES.md) tới [07 · Các trace](07_EXECUTION_TRACES.md), [09 · Mức bảo đảm và lỗi](09_SECURITY_AUDIT.md), [10 · Evidence và Oracle](10_TESTSPEC_EVIDENCE_ORACLE.md) và [11 · Target](11_TARGETS_AND_ADAPTERS.md).
