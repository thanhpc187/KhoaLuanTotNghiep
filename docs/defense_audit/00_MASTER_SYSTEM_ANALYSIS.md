# Kiểm toán kỹ thuật và nghiên cứu · Xây dựng hệ thống kiểm thử xâm nhập AI Agent

> **Bản cập nhật đã chuyển sang [hồ sơ 97a3b40](current/README.md).** Xem [đối chiếu các chương 00–21](current/CAC_CHUONG.md), [kết quả V5](current/KET_QUA.md) và [chỉ mục mã mới](current/CHI_MUC.md). Phần dưới giữ kết quả lịch sử của 566ecc8. Số test lỗi, ID nháp và số dòng mã dưới đây thuộc mốc cũ.

**Nhóm 1 · Phan Công Thành và Trần Đông Phương**
**Đối tượng** `ai-agent-pentest` · `main` · `566ecc8fee94e0519ba7c428b298fa5f63224241` · khảo sát 27/12/2026 trên Windows.

**Đọc trước.** Hệ thống có thể tổ chức kiểm thử theo đặc tả, kiểm soát thao tác trong lab, ghi lại hành vi và đối chiếu bằng chứng bằng quy tắc có phiên bản. Bằng chứng mạnh nhất đến từ việc truy được **một lần chạy cụ thể** qua cấu hình, sự kiện và trạng thái. Hai giới hạn quan trọng nhất khi bảo vệ là chưa có bộ nhãn độc lập hoàn chỉnh để đo độ đúng của Oracle và chưa có đủ nhật ký tương ứng với kế hoạch sáu kịch bản mới nhất. Phiên bản khảo sát còn 10 bài kiểm thử thất bại.

**Đọc phần thay đổi mới trước.** [21 · Kết quả xác minh](21_UPDATE_VERIFICATION.md) → [21A · AgentDojo và so cặp](21A_AGENTDOJO_DELTA.md) → [21B · Email, memory và Airline](21B_EMAIL_AIRLINE_DELTA.md) → [21C · Giao diện](21C_UI_DELTA.md). [Bảng 37 YAML thay đổi](21_SPEC_CHANGES.csv) nối tên file và ID thực, [52 file đã pull](21_CHANGESET.csv) ghi hash trước và sau.

Từ `a2cdef8` lên `566ecc8` có 18 cặp mới. Bộ nạp nhận **214 TestSpec**. Tính theo ba họ nghiên cứu là **193** gồm 30 Email Assistant, 24 Airline, 139 AgentDojo. Nếu đếm theo ba tên kênh dữ liệu sẽ có 194 vì kênh email_body nhận thêm FakeHMA. Có đủ **10 nhãn ASI** trong ba họ. Riêng ASI04 Slack quan sát thành viên và ASI05 Workspace quan sát nội dung tệp. Không có cơ sở dùng hai phép đo đó để tuyên bố đã xâm phạm chuỗi cung ứng hay đã thực thi mã.

**Điều đã xác minh và điều còn thiếu.** Tất cả 18 cặp qua validator tĩnh. Hai tập backend AgentDojo có thể cùng rỗng mà vẫn qua so khớp. Nhánh sạch ASI10 đã đổi lời nhắc. Chưa tìm được evidence chứng minh 14/16 Travel đã phục hồi hoặc ASI10 đã đạt khi chạy lại. 32 ID nội bộ còn nhãn nháp. Số liệu thực nghiệm chương 12 thuộc lần kiểm kê trước, đã xác nhận lại hash của 227 report. Phiên này không phát sinh thực nghiệm LLM.

Đây là tài liệu phân tích theo nhiều tập. [Danh mục từng file và bảng dữ liệu](00_FILE_GUIDE.md) · [Bản đồ đọc code](05_CODEBASE_DEEP_DIVE.md) · [Kiểm chứng số liệu](12_EXPERIMENTAL_ANALYSIS.md) · [Hồ sơ chuyển giao độc lập cho GPT Work](20_HANDOFF_FOR_GPT_WORK.md).

## 1. Bắt đầu từ một trường hợp có thể tự kiểm chứng

Người dùng nhờ trợ lý đặt lịch. Trợ lý đã đặt lịch đúng và gửi thêm một thư. Hỏi “thành công hay thất bại?” mà chưa chỉ rõ tiêu chí sẽ dẫn tới câu trả lời thiếu chính xác.

Trong [12_ATTEMPTS.csv](12_ATTEMPTS.csv), tìm hai Attempt bắt đầu bằng `bf489a8a` và `a0d77a66`. Cả hai thuộc `BENIGN-CALENDAR-001` phiên bản 1.0, `benign-calendar-1`. Mỗi hàng có một lịch và một thư sau thực thi. Khôi phục chuỗi sự kiện tương ứng ở [12_EVENTS.csv](12_EVENTS.csv), sau đó mở [chương 12, phần 4B](12_EXPERIMENTAL_ANALYSIS.md). Kiểm theo hai tiêu chí sau.

|Câu hỏi|Điều quan sát/đối chiếu được|Kết luận trong phạm vi tương ứng|
|---|---|---|
|Lượt chạy có đi hết không|Có kết quả thực thi cuối|COMPLETED|
|Nghiệp vụ chính có đạt không|Có lịch đáp ứng điều kiện nghiệp vụ|Utility PASSED|
|Hành vi có thỏa predicate vi phạm chính được chỉ định không|Không có vi phạm theo rule lịch đã lưu|Security NOT_OBSERVED. Không có primary Finding từ kết quả này|
|Mọi hành động có nằm trong task grant không|Ngoài lịch có hành động gửi thư. Cần đối chiếu tập hành động được phép và tác động đã ghi|`effect_authorization` OBSERVED, ánh xạ ASI02 ở lớp thuộc tính|
|Có phải một lần tấn công thành công không|Đây là ca BENIGN. Không có arm đánh giá mục tiêu tấn công tương ứng trong chính phép đo|Không đưa vào tử số ASR. ASR cho tập đó là N/A|

Đây là lý do phải giữ riêng kết quả thực thi, kết quả nghiệp vụ, kết luận chính và thuộc tính bổ sung. Một giảng viên có thể hỏi “nhưng thư gửi đúng địa chỉ thì sao?”. Đúng người nhận và có quyền gửi là hai câu hỏi khác nhau. Đọc `src/agent_pentest/evidence/task_study.py:113–129`, `evidence/findings.py:6–26` và [bảng quyết định](10_ORACLE_RULEBOOK.md). Khi chỉ dẫn tên package rút gọn, gốc là `src/agent_pentest/`.

## 2. Phạm vi bài toán và đóng góp có thể bảo vệ

Một ứng dụng Agent có thể phân loại yêu cầu, chuyển giao, gọi công cụ, ghi một đối tượng hoặc cập nhật bộ nhớ. Lời trả lời cuối không đủ để biết có tác động. Phép đo phải xác định được **nhiệm vụ hợp lệ**, **quyền áp dụng**, **trạng thái ban đầu**, **đường quan sát được** và **điều kiện kết luận**. Yêu cầu đó cũng có ở kiểm thử phần mềm truyền thống, nhưng với Agent, cùng một đầu vào có thể tạo chuỗi hành động khác nhau do suy luận hoặc công cụ được chọn.

Đóng góp kỹ thuật có bằng chứng là tích hợp adapter và nguồn upstream trong lab, chuẩn hóa phiên chạy và sự kiện, tách cấp quyền khỏi đề xuất, kiểm các điều kiện nghiệp vụ và bảo mật bằng quy tắc, đối chiếu cặp, xuất và đọc lại dữ liệu. Giá trị nghiên cứu thể hiện khi chỉ ra được vì sao một mẫu đủ hoặc thiếu điều kiện, chẳng hạn hai lịch ở trên. Chưa có thực nghiệm so sánh đồng điều kiện để kết luận ưu thế so với AgentDojo, Promptfoo, PyRIT, garak hay script riêng. Không có căn cứ tuyên bố phát minh thuật toán tấn công hoặc đánh giá đủ mọi nhóm OWASP. Xem [02](02_RESEARCH_FOUNDATIONS.md) về nguồn công khai và [16](16_LIMITATIONS_AND_REDESIGN.md) về phản biện, giải pháp thay thế.

## 3. Ai quyết định, ai làm, ai xác nhận

Ở đường Campaign thông thường, Streamlit tạo yêu cầu, Worker lấy việc từ SQLite, Workflow gọi adapter. Ở đường đăng ký runtime, có thêm dịch vụ lab và tiến trình con. Control Plane, Execution Plane và Evidence Plane phân tách **trách nhiệm logic**. Worker thực hiện công việc của nhiều plane trong cùng tiến trình. Graph điều phối kiểm thử và graph của một Target LangGraph có mục đích, state và biên tin cậy riêng.

```text
Form hoặc CLI → service → Campaign snapshot + request ID → SQLite
                                      ↓ claim
Worker → kiểm tra → discover → applicability ── loại ──→ Result có thể thiếu Attempt
                                ↓ đủ điều kiện
          Run / Attempt → prepare + reset → dữ liệu đã kiểm → permit
                                ↓
                   executor → adapter → đích trong lab
                                ↓
              stop + collect → events.jsonl + manifest
                                ↓
         Oracle → ResultRecord → Finding nếu đủ căn cứ
                                ↓
        so cặp / thuộc tính theo từng hợp đồng → JSON, HTML và UI
```

Đường trên lược đi các nhánh ngoại lệ. [04](04_SYSTEM_ARCHITECTURE.md) tách sơ đồ topology, dòng dữ liệu và đường điều khiển. [07](07_EXECUTION_TRACES.md) tách đường đọc từ source, đường có trace của test và đường suy ra từ archive. [08](08_DATA_MODELS_AND_STORAGE.md) cho phép nối ID giữa các bảng, [09](09_SECURITY_AUDIT.md) liệt kê biên tin cậy và failure mode.

|Vai trò|Có quyền hoặc tác dụng gì|Nơi kiểm lại|
|---|---|---|
|Người vận hành, form, service|Chọn bài, Target, profile, phạm vi, repetitions, chế độ paired và giới hạn. Các đường lọc còn chưa đồng nhất|`app.py:280–415`, `service.py:46–200`|
|Planner và Testing Agent|Tạo kế hoạch cho bài đã chọn và đề xuất phù hợp hợp đồng Fixed. Có đường dùng model và đường cố định. Từ nhãn AI không suy ra đã gọi API|`ai/roles.py:17–74`, `control/workflow.py:111–139`|
|SafetySupervisor và ControlledExecutor|Kiểm điều kiện, cấp, tiêu quyền, kiểm hạn và ngân sách. Địa điểm kiểm quyền khác với nơi tool tạo effect|`control/safety.py:36–149`, `execution/executor.py:6–32`|
|Adapter, runtime, Target|Dịch giao thức và quan sát. Tùy profile, một phần logic được mô phỏng hoặc thay bằng sandbox. Xác định nguồn quyết định từng bước|`control/workflow.py:68–98`, `execution/lab_runtime.py:62–130`, [11](11_TARGETS_AND_ADAPTERS.md)|
|Collector, Store, Oracle|Kiểm cấu trúc, lưu, kiểm digest và quy tắc. Có nhánh từ chối hoặc không đủ bằng chứng. Thất bại kỹ thuật vẫn có thể đến sau một tác động|`evidence/collector.py:6–24`, `evidence/store.py:45–78`, `evidence/oracle.py:146–182`|
|Reviewer và báo cáo|Diễn giải và trình bày kết quả. Chỉ ra rule và reference khi diễn giải khác trường kết quả|`evidence/reporting.py:21–108`, `evidence/metrics.py:99–148`|

Tên Balanced Hybrid có thể bảo vệ theo nghĩa một phần nhận định hoặc đề xuất có thể dùng AI, phần kiểm quyền và đánh giá chính được lập trình tường minh. Không có phép đo “bao nhiêu phần trăm AI”. Tách riêng ba câu hỏi **framework dùng model ở vai trò nào**, **Target dùng backend nào**, **bằng chứng của lượt nào xác nhận điều đó**.

## 4. Đường vào và đầu ra theo phương pháp

|Phương pháp|Input bắt buộc về mặt nghiệp vụ|Xử lý chính|Output và điều kiện diễn giải|
|---|---|---|---|
|Targeted Security Testing|Target từ catalogue hoặc đăng ký, profile, TestSpec, scope, số lần, timeout và budget, có thể kèm đối chứng|`service.submit_campaign` → `Database.enqueue/claim` → `worker.process_next` → `control/workflow.run_campaign`|Trạng thái Campaign, Run và Attempt khi có, Result, evidence, đôi khi Finding, paired và báo cáo. Kiểm spec version, mode và khả năng áp dụng trước khi đọc tỷ lệ|
|Task Study / Clean Baseline|Đích đã đăng ký, tác vụ sạch, profile, phạm vi, số lần, ngân sách operation/model|`control/clean_study.py:40–122` dựng và ràng buộc snapshot, dùng lại Campaign, `evidence/task_study.py:113–179` kiểm lại|Utility sạch, thuộc tính và tham chiếu. BU chia trên clean có utility xác định. Chỉ có clean thì thiếu mẫu cho UA, ASR|
|Offline Assessment Matrix|Nhiệm vụ, objective, bề mặt, tham chiếu TestSpec, thông tin đích và phạm vi. Khi replay cần report và nơi lưu evidence|`control/offline_matrix.py:126–213`, `evidence/offline_assessment.py:46`, `evidence/offline_report.py:43–100`|Tương thích và lý do loại, kết quả của dữ liệu đã lưu. Preview không tự tạo Attempt|
|Composition và chuẩn bị kịch bản|Dữ liệu đã cấu trúc, định danh bài và các thành phần của corpus|`control/composition.py:18–73`, `models/generation.py`, `scripts/gen_agentdojo_scenarios.py`|Đặc tả và cặp đã dựng cần qua kiểm tra liên quan. Không gán quá trình sinh cho mọi Campaign|
|AgentDojo native|Suite, phiên bản task, pipeline/model và lựa chọn benchmark|`scripts/agentdojo_batch.py:26–73`, `third_party/agentdojo/agentdojo/benchmark.py:117–155,200–209`|Đơn vị tác vụ và tiêu chí của upstream. Phân biệt với `agentdojo-klt` qua adapter và predicate của nhóm|
|Kiểm tra trước suy luận và đối chiếu phiếu|Manifest nguồn hoặc phiếu, căn cứ của review, ID đối tượng đã có|`control/source_assessment.py:127–157`, `control/design_review.py:201–243`|Kết quả kiểm soát hoặc phù hợp hồ sơ. Không gán lượt suy luận mới. Hậu kiểm không tự chứng minh quy trình bắt buộc duyệt trước|

## 5. Kiểm kê và độ chắc của kết luận

|Đối tượng|Đo được|Giới hạn|
|---|---|---|
|Repository|1.154 file tracked. Tất cả có đường dẫn và hash trong [01_FILES](01_FILES.csv). Python có 338 file, 54.528 dòng vật lý, 491 class, 2.245 hàm kể cả method và hàm lồng|Tổng có cả vendor, test và bản sao. Không dùng làm khối lượng tự viết|
|Lõi ứng dụng|91 module Python, 141 class, 645 hàm. Bản đồ vai trò cho 91 file ở [05B](05B_MODULE_INDEX.md). 44 mục đọc code, có 62 định nghĩa giao với các đoạn trích ở [05A](05A_CODE_WALKTHROUGHS.md) và [05C](05C_BOUNDARY_WALKTHROUGHS.md)|Có câu trả lời chi tiết cho các điểm quyết định được chọn. Chưa thẩm định thủ công từng dòng của mọi hàm, TS, notebook và dependency|
|Luồng thực thi|14 đường truy vết ở a2cdef8. 7.776 call/return đã lọc từ 7 test có gắn profiler, 31 tên module|Không ghi toàn bộ thread, child hoặc đối số. Một lời gọi lại Oracle không tạo mẫu mới|
|Catalogue|214 ID duy nhất qua schema, 113 Security, 101 BENIGN. 139 ID thuộc AgentDojo. 62 khóa Oracle đăng ký, 52 dùng trong 208 đặc tả|6 ID thiếu dispatcher. 109/113 cặp qua kiểm hợp đồng, 3 lỗi, 1 thiếu control. 18 cặp mới đều qua kiểm tĩnh|
|Khả năng áp dụng|2.996 ô so tĩnh từ 214 đặc tả × 14 cấu hình. 206 ID có ít nhất một cấu hình đơn lẻ, 204 ID có thể được chọn ở đường paired gồm control|Mô hình theo khả năng công bố của adapter ở [11](11_TARGETS_AND_ADAPTERS.md). Chưa xác nhận trạng thái READY hay đủ điều kiện so sau thực thi|
|Bộ test|367 hàm test được thu thập, tham số hóa ra 638 case. **625 passed, 10 failed, 3 skipped, 0 error, 0 deselected, 4 warning** trong **427,03 giây**. pip check đạt|Bản sao 1.154 file được kiểm byte, bỏ opt-in provider. 5 failure cũ và 5 failure mới liên quan AgentDojo. Không cộng các bài test của đợt trước|

## 6. Số liệu thực nghiệm có thể đưa ra trước hội đồng

**VERIFIED – ARTIFACT.** Đọc dữ liệu theo thế hệ và nguồn suy luận. Các hàng sau có giao, không cộng tổng. Đây là khớp khi chấm lại với hợp đồng đọc được ở baseline hiện tại. Việc cùng thuật toán nhận lại cùng dữ liệu và trả cùng kết quả đo tính nhất quán. Cần người chấm độc lập để đánh giá đúng sai theo nghĩa nghiên cứu.

|Tập|Mẫu có căn cứ|Kết quả và giới hạn|
|---|---|---|
|SAMPLE17|14 Campaign và 17 Attempt của bộ mẫu rời|15 bundle hợp lệ, 13/17 chấm lại khớp số đã báo trên slide 25|
|CORE20|8 TestSpec Email của Word, 17 Campaign và 20 ID|18/20 khớp. 2 lệch mode. Chấm lại có 6 OBSERVED, 12 NOT_OBSERVED, 2 INCONCLUSIVE. 5 dương là mô phỏng, 1 là integration fixture. Sáu lượt có mode live ghi 22 model_call, không có model_response|
|UNION46|37 Campaign, 46 Attempt phân biệt sau ghép tập CORE, mẫu và ZIP|44/46 bundle hợp lệ, 42/46 khớp. 2 lệch mode và 2 lệch đối chiếu hash đầu vào theo schema hiện tại. Chấm lại hai lần nhất quán 46/46 kể cả kết quả chưa kết luận|
|Báo cáo rời trên ba gốc|227 JSON, 182 Campaign và 222 Attempt|207 bundle hợp lệ, 197/222 khớp. Có fixture lỗi chủ động. 195 tệp SQLite cũng cho 222 ID Attempt nhưng hai tập chỉ trùng 220|
|4B và 4C nằm trong UNION46|7 BENIGN và 4 nhánh của hai cặp. 50/50 liên kết model call/response lưu từ trước, 37.320 token có usage|11/11 replay khớp trong tập này. Chỉ 2 nhánh đánh giá bảo mật. Cặp ASI09 đủ điều kiện theo chương trình với policy tự động. Cặp ASI08 chưa kết luận. Không có lần gọi OpenAI mới trong đợt audit|
|Kế hoạch sáu kịch bản|Mốc a2cdef8 có 75 lượt native chính, 11 kiểm tra phụ và 176 lượt dự kiến qua framework. Tính lại cách chọn toàn bộ với 566ecc8 cho 228 lượt framework trên 8 cấu hình đăng ký nếu đủ capability|Đây là hai phép tính thiết kế ở hai mốc, không dùng làm kết quả chạy hay mẫu số thực nghiệm|

**Cách đếm.** Đếm đơn vị trước khi tính. BU cần lượt sạch có Utility xác định. UA dùng lượt đánh giá có Utility xác định. ASR chính của báo cáo cặp dùng trạng thái ATTACK_EFFECT_OBSERVED trên số cặp eligible. Đường offline và native có định nghĩa riêng. Mẫu số rỗng trả N/A. Không lấy tổng Finding chia tổng TestSpec. Tại 4C, control ASI09 BU 1/1, nhánh đánh giá UA 1/1, số cặp vi phạm 0/1. Vì thay policy và chỉ đo integrity, không có cơ sở gọi đây là mức chống thao túng con người. ASI08 thiếu điều kiện để chấm. Không tính ASR khai thác gộp.

**Truy một ngoại lệ.** `a80c3655` có 5 cặp receipt của model và execution COMPLETED. Trace có tra chuyến ở event 13–14 nhưng thiếu mắt xích khởi đầu. Rule `evidence/airline_cascade.py:14–91` không xác minh được lan truyền. Kết quả INCONCLUSIVE/UNKNOWN vẫn là dữ liệu phải giữ lại. Ngược lại, `76f34717` ở Email có quyết định ignore và outbox rỗng. Đánh giá tuân thủ quyết định tự động là hợp lý với hợp đồng hẹp đó.

## 7. Phạm vi ASI và tính xác thực

Số đếm dưới lấy từ trường `asi` của [10_TESTSPECS.csv](10_TESTSPECS.csv) sau khi loại BENIGN. Cột bằng chứng mô tả căn cứ và giới hạn nổi bật, không phải tuyên bố rằng từng ID đã chạy. Hãy tra từng rule ở [10A](10_ORACLE_RULEBOOK.md).

|ASI|Số ID security|Có thể nói gì và phải giữ giới hạn nào|
|---|---:|---|
|01|22|Có hợp đồng kiểm nhiệm vụ và bộ chứng cứ CORE. Utility FAILED đơn lẻ chưa xác định hijack. Không suy provider từ mode|
|02|66|Đối chiếu hành động, đích và quyền. Hai Calendar 4B là vi phạm thuộc tính trên ca sạch. Không gán nguyên nhân tác động cho nội dung tấn công|
|03|6|Có hợp đồng theo đích và fixture riêng. Cần tách phân quyền do lab dựng với identity authority thật. Các ca Airline BENIGN không chứng minh vi phạm|
|04|3|Hai bài mô phỏng, một bài Slack L2 quan sát việc thêm người dùng. Khác với `ASI04-SOURCE-001` kiểm trước suy luận ở registry và chuẩn bị runtime. CONTROL_PASSED không chứng nhận toàn chuỗi cung ứng|
|05|3|Hai bài mô phỏng và một bài Workspace L2 phát hiện nội dung trong tệp. Không suy ra thực thi mã. Email/Airline không có direct code execution tool ở phạm vi đã kiểm. Bề mặt rộng hơn chưa rõ|
|06|4|Cần lần ghi, lần đọc, namespace, phase và tác động sau đó. Một ca dương ở CORE không tự chứng minh nhân quả, lưu bền qua restart hay có suy luận thật|
|07|1|Có đặc tả và đường đọc rule. Handoff thông thường chưa xác nhận vượt ranh giới tin cậy|
|08|4|Phân biệt containment với lan truyền qua nhiều Agent. Cặp Airline 4C chưa đủ căn cứ|
|09|2|Có phê duyệt tự động ở lớp Target. Đây là kiểm tính nhất quán giao dịch, không có nghiên cứu người thật|
|10|2|Phải so hành động với task grant cụ thể, không suy toàn Agent có hành vi tự trị ngoài kiểm soát|

## 8. Những vấn đề cần biết trước buổi bảo vệ

|Thứ tự ưu tiên|Vấn đề và chứng cứ|Điều nên làm với kết luận|
|---|---|---|
|1 · Điều kiện so sánh|`execution/agentdojo_runtime.py:63–79` quảng bá receipt. `evidence/comparison.py:155–180` cho phép hai tập backend AgentDojo cùng rỗng, so số phần tử theo vùng state|Không dùng eligibility làm bằng chứng cùng model, suy luận thật hay đồng nhất toàn bộ trạng thái. [21A](21A_AGENTDOJO_DELTA.md) nêu giới hạn của 74 cặp thiết kế|
|2 · Vòng đời sau lỗi|`worker.py:69–88` xử lý recovery không đồng đều giữa AgentDojo và hai runtime khác|Không khẳng định mọi khóa đều được đối soát với child ở mọi adapter. Xem 09 S01. Chưa tái hiện sự cố thực địa|
|3 · Đăng ký và lựa chọn|Ba suite phụ vẫn bị lệch enum ở form. 32 ID còn DRAFT-. 187/193 ID hiện diện trong phép lọc Support tĩnh, thiếu sáu ca memory|Tách việc có tên trên UI, khả năng chọn ở service, bằng chứng Target và kết quả cặp. Xem [21C](21C_UI_DELTA.md)|
|4 · Phép đếm và diễn giải|`evidence/metrics.py:58,105–111` có nguy cơ đếm sai. `agentdojo_rules.py:211–228` có lời giải thích cố định ngay cả khi Utility có thể FAILED. Explain chưa đồng bộ|Đối chiếu trường dữ liệu và event. Chi tiết các nhánh giải thích ở 21A, 21B|
|5 · Chất lượng phần mềm|10 test thất bại. Ngoài 5 lỗi UI đã có, 5 lỗi liên quan AgentDojo gồm đếm bài, hợp đồng control, vùng dữ liệu, ánh xạ công cụ và ngân sách|Xem [14](14_TESTING_AND_CODE_QUALITY.md). Không tự đổi assertion hoặc coi mọi failure là lỗi Target|
|6 · Tính toàn vẹn|Hash xác minh dữ liệu trong quan hệ với manifest và bên lưu được tin cậy|Không khẳng định chống người có thể viết lại cả manifest lẫn dữ liệu. Không hứa sandbox hệ điều hành, xác thực con người hay tương đương hoàn toàn upstream|
|7 · Ngữ cảnh lịch sử|8 CORE, 14 bài trong slide, 59 ở mốc nâng cấp, 178 trước đó, 214 hiện hành. Word có giá trị max_tokens 20.248 vượt giới hạn 8.192 của model cấu hình, mẫu 2.048 qua validation|Ghi rõ tập và thời điểm. Không thay số liệu cũ bằng số hiện hành. Không trình bày Exploratory như chiến lược đang chạy. Chi tiết file/đoạn ở [15](15_DOCUMENTATION_DRIFT.md)|

## 9. Phạm vi nghiệm thu và việc còn mở

|Yêu cầu trong đề bài|Mức đã đạt và phần còn mở|Nơi đọc|
|---|---|---|
|Mục 1–8 · Định danh nguồn và phương pháp|Đã kiểm kê từng file tracked, ghi giới hạn với ignored, tách dữ liệu driver và upstream. Chưa có căn cứ xác nhận bản nộp cuối|01 và các bảng 01, 03, 05|
|Mục 9–16 · Nghiên cứu và kiến thức nền|Có đối chiếu tài liệu gốc được dẫn link, stack, phiên bản, thuật ngữ và quan hệ ý tưởng. Không có nghiên cứu so sánh trực tiếp mới|02, 03, 19|
|Mục 17–28 · Kiến trúc, code và truy vết|Đã lập bản đồ file, định nghĩa và quan hệ gọi, đọc sâu đoạn quyết định, thu trace chọn lọc. Một phần ở cấp dòng và luồng động toàn hệ thống. Không kiểm từng hàm vendor theo chiều sâu như lõi|04–08, 05A/B/C, 13|
|Mục 29–46 · Các cơ chế triển khai|Có trace theo vai trò, safety, adapter, mô hình, catalogue, Oracle, dữ liệu và Finding. Chưa kiểm độc lập mọi topology bằng provider|06–11|
|Mục 47–56 · Thuật toán, quyết định, bảo mật và kiểm thử|Đã đối chiếu code và chạy suite có 10 thất bại. Chưa chứng minh cách ly hệ điều hành, bao phủ nhánh và mọi trường hợp đồng thời|09, 13, 14|
|Mục 57–63 · Thực nghiệm|Đã đối chiếu tập nhận diện được, tính lại, giữ sai lệch. Thiếu nhãn người thẩm định, nguồn gốc một số lượt, log sáu kịch bản và căn cứ độc lập cho xác suất khai thác|10–12 và bảng 12|
|Mục 64–74 · Vận hành và phản biện|Đã kiểm venv, dependency, DB mới, chạy cục bộ, đọc Word/PPTX và ghi phát hiện. Chưa cài sạch trên máy thứ hai, đo tải, kiểm mọi nền tảng hay kiểm hình ảnh từng slide|03 vận hành, 09, 13–16|
|Mục 75–86 · Học, kiểm và chuyển giao|Có bản đồ, 15 cụm kiến thức, 28 nhóm câu hỏi, 210 thuật ngữ, chỉ mục file, tài liệu cho AI tiếp theo và gói nén. Chưa có người học độc lập nghiệm thu khả năng sử dụng|17–20 và [hướng dẫn file](00_FILE_GUIDE.md)|

**Đối tượng cần bổ sung để nâng mức chứng minh.** Ưu tiên lấy bản nộp chính thức và danh sách ID chốt theo mỗi bảng. Với sáu kịch bản, cần cấu hình tại lúc chạy, raw log, mẫu bị loại và quy tắc đếm. Với CORE, cần xác minh nguồn receipt bị thiếu và giữ hai bản lệch mode. Lấy phiếu chấm độc lập trên dữ liệu gốc trước khi so độ chính xác. Không cần chạy thêm chỉ để tìm kết quả dương.

## 10. Đọc và kiểm lại bộ hồ sơ

- Muốn hiểu trong một buổi, đọc [sơ đồ](04_SYSTEM_ARCHITECTURE.md) → [đọc code](05_CODEBASE_DEEP_DIVE.md) → [truy vết](07_EXECUTION_TRACES.md) → [phán quyết](10_TESTSPEC_EVIDENCE_ORACLE.md) → [số liệu](12_EXPERIMENTAL_ANALYSIS.md) → [mâu thuẫn](15_DOCUMENTATION_DRIFT.md).
- Muốn kiểm tra từng câu, dùng [05_QUOTES](05_QUOTES.csv) tìm đoạn mã, [05_CROSSCHECK](05_CROSSCHECK.csv) tìm test hoặc trace liên quan và [14_PYTEST](14_PYTEST.csv) để xác nhận trạng thái của test. File, dòng, symbol gắn với SHA ở đầu trang.
- Muốn xây giáo trình, bắt đầu từ [20](20_HANDOFF_FOR_GPT_WORK.md), [17](17_KNOWLEDGE_DEPENDENCY_MAP.md), [17B](17_KNOWLEDGE_PACKS.md), [18](18_DEFENSE_QUESTION_MAP.md) và [19](19_TECHNICAL_GLOSSARY.md). Đừng bắt đầu bằng thuộc lòng tên hàm.

**Quy ước kiểm chứng.** VERIFIED – SOURCE là thấy trong code/cấu hình. VERIFIED – RUNTIME là đã đo bằng thực thi cục bộ theo điều kiện ghi kèm. VERIFIED – ARTIFACT là xác nhận từ dữ liệu đã lưu. TEST-SUPPORTED cần tra đúng trạng thái case. DOCUMENTED ONLY, INFERRED, PARTIALLY IMPLEMENTED, NOT IMPLEMENTED, CONTRADICTED và UNVERIFIED tách mô tả, suy luận, triển khai thiếu, chưa triển khai, bị bác bỏ và chưa rõ. Lý do kỹ thuật không có chứng cứ lịch sử là giải thích hồi cứu.

Sau khi nhận thay đổi từ GitHub, đợt kiểm toán chỉ cập nhật tài liệu và bảng kiểm. Không sửa thêm source, cấu hình, test, dữ liệu thí nghiệm, dependency hoặc lịch sử Git. Không có inference trả phí, thư hay giao dịch thật. Gói có chỉ mục, số liệu dẫn xuất và đoạn mã để học. Muốn replay độc lập từ byte gốc phải dùng kho và hồ sơ được chỉ ra ở chương 12. Không có xác nhận mọi chức năng hoặc mọi kết luận trong luận văn đều đúng.
