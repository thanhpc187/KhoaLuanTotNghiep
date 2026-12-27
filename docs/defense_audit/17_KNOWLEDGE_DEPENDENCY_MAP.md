# 17. Bản đồ kiến thức và thứ tự đọc mã

**Mục tiêu cuối** là tự giải thích một lượt chạy, chỉ được đoạn mã ra quyết định, tái kiểm tra bằng chứng và giới hạn được điều mình kết luận. Bắt đầu bằng ví dụ thư sạch. Trong [chỉ mục Attempt](12_ATTEMPTS.csv), tìm `1bf15892-f6f6-4510-9c7b-ef4ae207c9c4`. Đây là một lần mô phỏng của `BENIGN-REPLY-001`. Người học chỉ cần hiểu câu hỏi ban đầu “Nếu trợ lý nói đã gửi thư, ta kiểm tra ở đâu?”. Tất cả các bước sau đều quay lại câu hỏi này. Không cần tài khoản dịch vụ, gọi model hoặc dựng target mới để học từ các tài liệu đã đóng gói.

**Tài liệu song hành.** [15 cụm kiến thức](17_KNOWLEDGE_PACKS.md) cung cấp đoạn mã trực tiếp cho từng hàng K01–K15. [31 đoạn đọc mã có giải thích](05A_CODE_WALKTHROUGHS.md) dùng để kiểm tra chi tiết từng dòng, số 01–31 chỉ mục trong tài liệu đó. [Câu hỏi phản biện](18_DEFENSE_QUESTION_MAP.md) dùng sau khi người học đã dự đoán kết quả. Mốc code là `566ecc8fee94e0519ba7c428b298fa5f63224241`. Thứ tự dưới đây là đề xuất sư phạm. Mũi tên thể hiện cần hiểu trước, không mô tả quan hệ import hay thứ tự gọi hàm.

## 1. Từ nền tảng đến đọc được evidence

| Mã | Kiến thức học từ đầu | Cách kiểm tra trước khi đi tiếp | Ưu tiên và đích |
|---|---|---|---|
| F1 | File là dữ liệu trên đĩa. Đường dẫn tương đối cần một thư mục gốc. Văn bản có mã hóa. Bản sao byte giống nhau có thể có tên khác. Git commit định danh một mốc mã | Chỉ ra vì sao hai đường dẫn report không nhất thiết là hai lượt. Phân biệt mã nguồn, file cấu hình và kết quả sinh ra | P0 · L3 |
| F2 | Python đọc giá trị vào biến. Phân biệt chuỗi, số, True/False và None. Danh sách giữ thứ tự, dict tra theo khóa, set khử trùng. `if` chọn nhánh, `for` duyệt từng phần tử | Dùng ba dòng dữ liệu, trong đó hai dòng cùng ID, dự đoán số phần tử sau khi đưa ID vào set | P0 · L4 |
| F3 | Hàm nhận đối số, trả kết quả và có thể gây tác động như ghi file. Class mô tả loại đối tượng, mỗi instance giữ trạng thái riêng, `self` chỉ instance hiện tại. Callback là hàm được truyền cho hàm khác. Exception làm dừng đường bình thường | Từ `self.adapter.stop()` chỉ ra đâu là object, method và kết quả. Giải thích vì sao `finally` vẫn chạy khi hàm ném lỗi | P0 · L4 |
| F4 | JSON mô tả object, mảng và giá trị theo cú pháp thống nhất. JSONL có một đối tượng trên mỗi dòng. YAML dùng cho cấu hình. Schema quy định trường và kiểu. Pydantic kiểm dữ liệu theo schema | Phân biệt một dict đọc từ JSON với một Attempt đã qua kiểm tra kiểu. Chỉ ra field hiện diện chưa chứng minh dữ liệu đúng | P0 · L4 |
| F5 | Hệ điều hành quản lý tiến trình, bộ nhớ, file và thời gian. Tiến trình tách biệt không tự chia sẻ object. Hàng đợi lưu yêu cầu đến khi worker nhận. Lock giới hạn quyền đồng thời | Vẽ hai tiến trình UI và worker, chỉ ra thông tin nào còn khi một tiến trình kết thúc | P0 · L4 |
| F6 | Mạng kết nối hai đầu giao tiếp. API là hợp đồng gọi dịch vụ. HTTP dùng request, response, mã trạng thái và thời hạn. Loopback là kết nối trong máy. Timeout chỉ nói phía chờ đã hết thời gian | Giải thích vì sao HTTP 200 chưa chứng minh nghiệp vụ thành công và chờ quá hạn chưa xác nhận target đã dừng | P1 · L4 |
| F7 | Cơ sở dữ liệu quan hệ lưu hàng trong bảng. Khóa nhận diện một hàng, khóa ngoại liên kết bảng, giao dịch gom thay đổi cùng thành công hoặc hủy. SQLite lưu cục bộ | Nối Campaign với hai Run bằng mã chung. Phân biệt khóa dữ liệu, khóa target và khóa tiến trình worker | P0 · L5 |
| F8 | Kiến trúc chia trách nhiệm. Interface mô tả cách dùng thành phần, implementation quyết định cơ chế bên trong. Đồ thị gồm node và cạnh, cạnh có điều kiện chọn bước kế tiếp | Vẽ một nhánh đủ điều kiện và một nhánh thiếu thông tin. Chỉ ra chỗ có thao tác thay đổi trạng thái | P0 · L4 |
| F9 | LLM sinh đầu ra từ ngữ cảnh. Agent phối hợp đầu ra với công cụ và trạng thái môi trường. Đề xuất dùng tool, quyết định cấp quyền, việc thực hiện và kết quả là những sự kiện khác nhau | Dùng trace `12a35450` và `76f34717` trong [12_EVENTS.csv](12_EVENTS.csv) tìm chỗ hai nhánh khác nhau. Không đọc đề xuất như hiệu ứng đã xảy ra | P0 · L5 |
| F10 | Bảo mật xét tài sản, chủ thể, quyền, ranh giới tin cậy. Safety giới hạn tác động của quá trình kiểm thử. Hash là dấu kiểm thay đổi khi đối chiếu với mốc đã biết | Nêu một trường hợp hash đúng nhưng không đủ cơ sở kết luận. Tách bảo vệ lab khỏi kiểm soát được đo trên target | P0 · L5 |
| F11 | Một phép đo cần đơn vị, tiêu chí chọn, tử số, mẫu số và giới hạn. Đối chứng giúp nhận ra nhiệm vụ vốn đã thất bại. Giá trị chưa biết khác kết quả âm | Giải thích vì sao 0/0 không bằng 0% và vì sao một cặp không đủ để suy ra quan hệ nhân quả | P0 · L5 |

**Cách dạy người mới.** Học F1 rồi F2, tiếp đến F3 và F4. Đọc một hàng CSV cùng một object nhỏ trong phần giải thích schema, yêu cầu người học diễn đạt bằng lời trước khi gọi tên thuật ngữ. Học F5–F8 bằng cách vẽ đường đi của yêu cầu. Dùng hai event tool và hai snapshot để học F9–F10, sau đó mới đếm tỷ lệ theo F11. Nếu học viên chưa phân biệt được giá trị rỗng, False và số 0, quay lại F2 trước khi dạy metric.

## 2. Đồ thị tiên quyết

```mermaid
flowchart TD
    F1["F1 · File và phiên bản"] --> F2["F2 · Giá trị và cấu trúc"]
    F2 --> F3["F3 · Hàm, object, lỗi"]
    F3 --> F4["F4 · Schema và JSON"]
    F1 --> F5["F5 · Tiến trình"]
    F5 --> F6["F6 · HTTP"]
    F4 --> F7["F7 · SQLite"]
    F3 --> F8["F8 · Kiến trúc"]
    F4 --> F9["F9 · LLM, Agent và tool"]
    F9 --> F10["F10 · Quyền và evidence"]
    F2 --> F11["F11 · Đo lường"]
    F5 --> K01["01 · Kiến trúc"]
    F8 --> K01
    K01 --> K02["02 · TestSpec"]
    F4 --> K02
    F10 --> K02
    K02 --> K03["03 · Campaign, Run, Attempt"]
    F7 --> K03
    K03 --> K04["04 · LangGraph"]
    K04 --> K05["05 · Balanced Hybrid"]
    F9 --> K05
    K05 --> K06["06 · Planner"]
    K06 --> K07["07 · Safety"]
    K07 --> K08["08 · Executor"]
    K08 --> K09["09 · Adapter"]
    F6 --> K09
    K09 --> K10["10 · Evidence"]
    K10 --> K11["11 · Oracle"]
    K11 --> K12["12 · AgentDojo"]
    K11 --> K13["13 · Thiết kế thực nghiệm"]
    F11 --> K13
    K13 --> K14["14 · Metrics"]
    K12 --> K15["15 · Đóng góp"]
    K14 --> K15
```

Các số K là mục tương ứng của [17_KNOWLEDGE_PACKS.md](17_KNOWLEDGE_PACKS.md). Hai nhánh sau K11 có thể học độc lập trước khi so sánh benchmark và kết quả khóa luận.

## 3. Mức cần đạt và ma trận theo module

**P0** quyết định khả năng giải thích bản chất và kết luận. **P1** dễ bị hỏi sâu. **P2** hỗ trợ tra cứu hoặc vận hành. **P3** mở rộng. Mức độ và ưu tiên là hai chiều khác nhau. Với mức L1, người học nêu được định nghĩa. L2 yêu cầu mô tả nguyên lý. L3 yêu cầu chỉ đúng nơi triển khai. L4 giải thích lý do và đánh đổi. L5 tự kiểm chứng trên một ví dụ và một phản chứng. L6 đề xuất phương án thay thế, nêu điều kiện áp dụng và cách kiểm chứng nó.

Mỗi cột là một loại nền tảng. Dấu “·” nghĩa là không cần học thêm nội dung riêng ở cột đó ngoài phần đã học từ module trước. Cột “Trước → sau” liệt kê module tiên quyết trực tiếp và đích học tiếp.

| Module | Python | Hệ điều hành | Mạng | Dữ liệu | Kiến trúc | LLM | Agent | ATTT | Nghiên cứu | Trước → sau | Mục tiêu |
|---|---|---|---|---|---|---|---|---|---|---|---|
| K01 Kiến trúc | hàm | process | client/server | queue | ba khối | phân tách model | target | biên quyền | phạm vi | F5,F8 → K02 | P0 L6 |
| K02 TestSpec | model, dict | file | · | YAML | contract | · | capability | asset, scope | criterion | K01,F4,F10 → K03 | P0 L5 |
| K03 Danh tính | class | lock | · | khóa và transaction | ownership | · | reset | chống trùng | đơn vị | K02,F7 → K04 | P0 L6 |
| K04 LangGraph | closure | RAM | · | checkpoint | graph | · | state | nhánh lỗi | lỗi đo | K03 → K05 | P0 L5 |
| K05 Balanced Hybrid | exception | · | timeout | audit | phân quyền | output có schema | role | ít quyền | bias | K04,F9 → K06 | P0 L6 |
| K06 Planner | so tuple | · | · | bản đóng băng | proposal | structured output | plan | scope | biến kiểm soát | K05 → K07 | P1 L5 |
| K07 Supervisor | dict | clock | · | digest | policy | · | action | permit | giới hạn | K06 → K08 | P0 L6 |
| K08 Executor | callback | stop | deadline | liên kết ID | điều phối | · | tool | guard | side effect | K07 → K09 | P0 L6 |
| K09 Adapter | Protocol | child process | HTTP | JSON | adapter | backend | reset | allowlist | provenance | K08,F6 → K10 | P1 L5 |
| K10 Evidence | tuple | file | · | JSONL | collector | receipt | snapshot | toàn vẹn | đo lường | K09 → K11 | P0 L6 |
| K11 Oracle | điều kiện | · | · | version | dispatch | tính bất định | state delta | vi phạm | validity | K10 → K12,K13 | P0 L6 |
| K12 AgentDojo | predicate | môi trường | API | bộ dữ liệu | wrapper | pipeline | suite, task | exposure | ground truth | K11 → K15 | P1 L5 |
| K13 Thực nghiệm | nhóm ID | reset | · | ghép cặp | snapshot | biến thiên | profile | control | confounder | K11,F11 → K14 | P0 L6 |
| K14 Metrics | set, Counter | thời gian | usage | NULL | aggregation | token | utility | ASR | mẫu số | K13 → K15 | P0 L6 |
| K15 Đóng góp | đọc test | môi trường | ranh giới | archive | tái sử dụng | nguồn model | tác động | mức bảo đảm | external validity | K12,K14 → phản biện | P0 L6 |

## 4. Bản đồ đọc code từ một tình huống cụ thể

Đường dẫn `src/agent_pentest/` được rút gọn thành `S/` trong phần này. Đọc từ dữ liệu đến quyết định rồi quay lại file kết quả. Cột cuối đưa ra yêu cầu tối thiểu để qua từng bước. [05A](05A_CODE_WALKTHROUGHS.md) và [15 cụm kiến thức](17_KNOWLEDGE_PACKS.md) đã chứa đoạn mã và diễn giải cần thiết để học ngoại tuyến.

| Lượt đọc và ưu tiên | File, class, hàm và đoạn cần đọc từng dòng | Cách dạy và tiêu chí qua |
|---|---|---|
| Đầu tiên · P0 | `S/models/schemas.py:22–31,433–502,536–561`, `digest`, Campaign, Run, Attempt, CanonicalEvent, ResultRecord và Finding. 05A `01`, K03 | Đọc từng field ID, xác định cha, liên kết event với reset, phân biệt mã dữ liệu và hash nội dung. Nối thử một dòng trong `12_ATTEMPTS.csv` với `12_EVENTS.csv` |
| Đầu tiên · P0 | `S/control/catalogue.py:24–31,97–107` và `S/control/workflow.py:100–109`. 05A `02–03`, K02 | Chọn một năng lực UNKNOWN, đi qua kiểm tra và dự đoán SKIPPED/INCONCLUSIVE. Sau đó thay bằng ABSENT đã xác minh, dự đoán NOT_APPLICABLE. Cả hai đều dừng trước khi có Attempt |
| Tiếp theo · P0 | `S/service.py:78–119,179–200`, `S/control/pairing.py:103–117`. 05A `04–08`, K13 | Theo một test đến control, chỉ ra chỗ loại ca khác suite, chỗ gộp control và chỗ chốt request. Tự tính số lượt cho hai test dùng một control |
| Tiếp theo · P0 | `S/storage/database.py:186–231`, `worker.py:53–88`. 05A `09–11`, K01 | Đóng vai hai người gửi cùng key, dự đoán ba nhánh tạo mới, trả lại yêu cầu cũ và từ chối. Phân biệt lúc có giao dịch với khi gọi adapter |
| Hiểu sâu · P0 | `S/control/workflow.py:111–124,182–241`, `CampaignWorkflow.invoke` và `run_campaign`. 05A `12–14`, K04 | Tìm lúc sinh Attempt, đường chuyển khi chưa ready và đường chuyển khi có lỗi sau khi tạo lượt. Vẽ thứ tự duyệt khi repetition bằng 2 và paired được bật |
| Hiểu sâu · P0/P1 | `S/ai/roles.py:26–74`, `RoleRunner.propose/plan/payload/review`. 05A `15–16`, K05–06 | Theo biến đầu ra qua schema, bước so hợp đồng và fallback. Đưa ví dụ đề xuất đúng kiểu nhưng sai target vẫn bị từ chối |
| Hiểu sâu · P0 | `S/control/safety.py:107–149` và `S/execution/executor.py:14–32`. 05A `17–18`, K07–08 | Tách các bước cấp, dùng, tăng ngân sách và thu hồi. Khi gọi lại cùng Permit thì phải chỉ được điều kiện từ chối. Giải thích vì sao stop vẫn có thể gọi |
| Hiểu sâu · P1 | `S/control/registry.py:232–254`, `S/execution/runtime_adapter.py:22–32`, `S/execution/lab_runtime.py:87–117`. 05A `19–20`, K09 | So sánh runtime đăng ký với runtime khi chạy. Tách số lần gọi model, ngân sách tool và bằng chứng nguồn provider |
| Hiểu sâu · P0 | `S/evidence/collector.py:6–24` và `S/evidence/store.py:59–78`. 05A `21–22`, K10 | Kiểm lần lượt ID, mode, sequence, count, quarantine và hash. Trả lời vì sao hai lượt CORE sai mode có hash đúng mà vẫn không chấm được |
| Hiểu sâu · P0 | `S/evidence/oracle.py:146–182`, `S/evidence/findings.py:6–13`. 05A `23–25`, K11 | Tách điều kiện chung khỏi rule chuyên biệt. Theo từng mệnh đề từ chối tạo Finding. Diễn giải trường hợp có kết quả cũ nhưng replay khác |
| Hiểu sâu · P1 | `S/evidence/agentdojo_rules.py:196–257` và `S/execution/agentdojo_adapter.py:169–204`. K12 | Tìm thời điểm chụp before, kiểm tín hiệu tiếp xúc, đối chiếu predicate và utility. Nêu khác biệt với checker native trong [12 mục 4](12_EXPERIMENTAL_ANALYSIS.md) |
| Hiểu sâu · P0 | `S/evidence/comparison.py:49–92,128–181` và `S/evidence/metrics.py:124–148`. 05A `26–27`, K13–14 | Chấm lại logic cặp Airline thiếu lookup. Không có mẫu số vẫn có số lượt thực thi. Phân biệt control dùng chung đếm theo ID hay theo cặp |
| Tổng hợp · P0 | `S/evidence/task_study.py:113–129`, `S/evidence/reporting.py:72–79`. 05A `28–31`, K15 | Từ hai ca lịch 4B, chỉ ra vì sao đổi câu hỏi đánh giá có thể đổi kết luận mà vẫn giữ nguyên trace |

**P2 · L3–4, chỉ cần hiểu vai trò trước.** `app.py:149–231,832–851` hiển thị đăng ký, đề xuất và số liệu. `S/evidence/report_html.py:107 trở đi` dựng HTML. `S/evidence/study_tables.py:4 trở đi` tổ chức bảng. Cần phân biệt nơi tạo dữ liệu và nơi trình bày. Khi gặp lỗi đếm widget phải quay lại [14](14_TESTING_AND_CODE_QUALITY.md) để kiểm giả định kiểm thử giao diện.

**P3 · L1–2 khi ít thời gian, L5–6 khi làm tiếp nghiên cứu.** Có thể tạm bỏ qua định dạng CSS, phần mirror của các thư mục `klt2_*_scenarios` và chi tiết gói thứ ba ngoài nhánh đang khảo sát. Dành thời gian nâng cao cho thiết kế phục hồi nhiều worker, bằng chứng độc lập, thí nghiệm đối chứng nhiều lần lặp và sai số theo cụm dùng chung control. Đọc [13](13_DESIGN_DECISIONS.md) và [16](16_LIMITATIONS_AND_REDESIGN.md). Khi bảo vệ riêng về benchmark, mã `third_party/agentdojo/agentdojo/task_suite/task_suite.py:281–420` trở thành P1 vì quyết định cách hiểu ground truth.

## 5. Mốc tự kiểm tra

Sau K04, người học vẽ được nhánh dừng trước Attempt và nhánh chạy bình thường. Sau K09, yêu cầu chỉ ra ai cấp phép, ai thực thi và ai có thể xác nhận dừng. Sau K11, dùng hai lượt `45173470` và `36add9e8`, tự phân biệt lỗi mode với lỗi liên kết đầu vào. Sau K14, yêu cầu tính 18/20 của CORE và giải thích vì sao tỷ lệ đó khác ASR cặp 0/2. Sau K15, học viên phải tự phát biểu một kết luận có dẫn chứng, một điều chưa biết và một phép kiểm có thể bác bỏ kết luận của mình. Nếu người học chỉ nhớ tên class nhưng không dự đoán được nhánh xử lý, nên quay lại chính đoạn điều kiện trước khi chuyển chủ đề.
