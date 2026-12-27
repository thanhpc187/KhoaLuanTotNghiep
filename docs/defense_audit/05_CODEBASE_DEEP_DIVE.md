# 05 · Đọc mã từ một thao tác đến kết luận nghiên cứu

**Mốc 566ecc8.** Các đường dẫn như `service.py`, `control/`, `models/` nằm dưới `src/agent_pentest/`. Ba điểm vào `app.py`, `worker.py`, `lab_runtime.py`, cấu hình, TestSpec, script và test nằm ở gốc. Các dòng và quan hệ trực tiếp ở đây là **VERIFIED – SOURCE**. Cột kiểm tra chỉ đến chứng cứ bổ sung. Xem từng node ở [14_PYTEST.csv](14_PYTEST.csv) để biết trạng thái chạy. Quyết định thiết kế được lý giải hồi cứu, trừ nơi có dẫn chứng lịch sử.

## 1. Tìm đúng chỗ khi giảng viên mở một file bất kỳ

Một file có thể tham gia từ lúc import, lúc validate model, khi Worker claim, khi Agent phản hồi, hoặc chỉ khi xuất báo cáo. Trước khi giải thích tên hàm, hãy xác định **ai đang giữ quyền thay đổi cái gì**. Ví dụ cùng một trường tool trong YAML, sự kiện đề xuất, receipt và Finding lần lượt là yêu cầu, ý định, dấu vết thực thi và kết luận. Chúng không thể thay thế lẫn nhau.

|Muốn biết|Tra theo khóa nào|Giới hạn của câu trả lời|
|---|---|---|
|File này thuộc nhóm nào, nội dung nào đã được xem|[01_FILES.csv](01_FILES.csv) theo đường dẫn, [05B](05B_MODULE_INDEX.md) theo module|Dùng SHA-256 của working tree để nhận diện bản, chú ý chuyển đổi dòng khi checkout|
|Hàm này có tham số gì, có trả giá trị, xử lý ngoại lệ hay gán lại state không|[05_SYMBOLS.csv](05_SYMBOLS.csv) theo file, symbol, start|Chữ ký và dấu vết AST. Mục purpose có thể là docstring hoặc tóm tắt cú pháp. Không đọc tên biến như bằng chứng dữ liệu đã được ghi bền|
|Có gọi được không|[03_IMPORTS.csv](03_IMPORTS.csv), [05_EDGES.csv](05_EDGES.csv)|Một edge là điểm gọi phân giải được, có thể nằm trong nhánh chưa chạy. Factory, callback và dispatch theo chuỗi cần mở registry|
|Đã thấy chạy chưa|[05_CROSSCHECK.csv](05_CROSSCHECK.csv), [07_CALLS.csv](07_CALLS.csv)|Đối chiếu module, tên định nghĩa, qualified name bỏ phần <locals>. Chỉ chỉ ra các test đã thu trace|
|Câu nào quyết định kết quả|[05A](05A_CODE_WALKTHROUGHS.md) mục 01–31, [05C](05C_BOUNDARY_WALKTHROUGHS.md) mục 32–44, [06](06_CORE_MODULES.md)|Đọc điều kiện và nhánh ngược, giữ kiểu dữ liệu, kiểm tra đường lỗi và gọi tiếp|
|Đây là trích dẫn hay minh họa|[05_QUOTES.csv](05_QUOTES.csv) theo tên tài liệu và dòng mở code fence|Đối chiếu từng khối Python/YAML với một dải liên tiếp trong Git working tree. Bỏ thụt lề chung và khoảng trắng cuối dòng. Đoạn trùng có thể có nhiều vị trí|
|Đã xảy ra với đối tượng nghiên cứu nào|[12_ATTEMPTS.csv](12_ATTEMPTS.csv) → [12_EVENTS.csv](12_EVENTS.csv) → [12_PAIRS.csv](12_PAIRS.csv)|Nối Attempt ID, Campaign, phiên bản, reset và mode. Một test pass không sinh ra một mẫu nghiên cứu hợp lệ|

Bảng chéo có 786 định nghĩa của 91 module chính. Trong đó **62 định nghĩa hàm/phương thức có mã nằm trong các dải đọc sâu của 44 mục**, tính cả constructor, hàm lồng và phần thân được trích một phần. Đây là cách đếm phạm vi đọc có thể tái kiểm, không khẳng định đã chú giải mọi dòng của 62 hàm. Cột walkthrough chỉ đến dòng mở khối, chẳng hạn 05A@13 là dòng 13 của 05A. Có 156 định nghĩa có ít nhất một điểm gọi tĩnh từ test phân giải được, 178 định nghĩa hàm có call quan sát ở bản a2cdef8 trong bảy test gắn profiler. Hai tập có giao nhau và khác mẫu số. Không gọi các con số này là độ bao phủ dòng, nhánh hoặc tính đúng.

## 2. Cấu trúc thư mục là câu trả lời cho các câu hỏi khác nhau

|Vị trí|Nội dung có thẩm quyền|Cạm bẫy khi lần code|
|---|---|---|
|`app.py`|Widgets, chọn đích, biểu mẫu, đọc lịch sử, render và download|Streamlit chạy lại script. Có callback, dữ liệu session và code ở cấp module. Lưu DB và render là hai thời điểm|
|`worker.py`|Nhận việc, giữ lock, xử lý lệnh vận hành, phục hồi|Khóa Worker theo thư mục khác khóa Target ở DB. Có kết quả không chứng minh đã dừng đích|
|`lab_runtime.py`|Import `execution.lab_runtime.main` và gọi khi chạy trực tiếp|Là đầu vào mỏng. Mã mạng, session, tiến trình con, watchdog nằm trong package|
|`configs/` và `testspecs/`|Định nghĩa đích, giới hạn và bài thử đóng gói|YAML qua schema vẫn có thể thiếu rule hay không phù hợp profile|
|`data/emails/`, `control/composition.py`, `models/generation.py`|Corpus được gán kiểu và hàm dựng đặc tả|Hàm dựng cặp chịu validate_pair. Phải kiểm ai gọi nó và nội dung snapshot trước khi quy nguồn cho một Campaign|
|`models/`|Ràng buộc dữ liệu, cấu trúc miền, giá trị mặc định và serializer|model_copy với update không thay thế mọi bước validation. Validator có thể import muộn module nghiệp vụ|
|`service.py` và `control/`|Chọn, chuẩn hóa, đối chiếu, kiểm quyền, quyết định chuyển chặng|Có nhiều tầng từ chối. Chưa có Attempt chưa chắc là crash|
|`ai/`|Hợp đồng vai trò, cơ chế đề xuất và nhận xét|Model của Target có thể khác backend dùng cho vai trò của framework|
|`execution/`|Lớp gọi, proxy, wrapper, SDK, graph và trạng thái trong lab|Đối chiếu chính xác bằng adapter, lớp và mode. Một method tên execute không phân biệt được model thật hay scripted|
|`evidence/`|Chuẩn hóa, lưu, đánh giá, dựng finding, paired, thống kê và trình bày|Cùng evidence có thể được đánh giá nhiều lần theo nhiều predicate. Mỗi quan sát độc lập phải có định danh phù hợp|
|`storage/`|SQL, transaction, lưu snapshot, status, lock và quan hệ dữ liệu|SQLite không tự ghi nội dung events.jsonl cùng giao dịch với ResultRecord|
|`third_party/`, `upstream/`|Mã được giữ theo nguồn gốc của đích và thư viện|Phải tách cái có trong cây, cái wrapper thực sự nạp và thao tác được thay bằng sandbox|
|`scripts/`, `tools/`|Đường đo, tổng hợp, đọc lại, batch và thao tác ngoài ứng dụng chính|Nguồn native và nguồn qua Worker khác nhau về quyền và định dạng. Không tự động gộp vào cùng mẫu|
|`tests/`, `sample-results/`, `runtime/`, `work/`|Hợp đồng kiểm thử, ví dụ lưu và dữ liệu cục bộ|Nhiều bản sao cùng ID, cả trace hỏng có chủ ý. Cần dedup, kiểm provenance và nhận diện version trước khi dùng|

## 3. Bản đồ tính năng → điểm vào → hàm kế tiếp → kiểm chứng

|Câu hỏi cần trả lời|Điểm bắt đầu và dữ liệu|Chỗ quyết định hoặc đổi trạng thái|Phản chứng để thử khi đọc|
|---|---|---|---|
|Đích nào được phép đăng ký|`control/registry.py:140–214` kiểm endpoint, source và chính sách|`register_target:249` → `process_registry_checks:260` → `check_registration:224`, chuyển cấu hình đã xác nhận qua `registered_config:280`|`tests/test_phase2_source_integrity.py`. Hash đúng chưa thay cho runtime handshake|
|Ai chọn bài|`app.py:280–415`, `control/catalogue.py:24–49`|`service.py:46–121` có bộ chọn khác form, `CampaignWorkflow._select:100–109` dùng capabilities thật của adapter tại bước đó|`tests/test_foundation_v02.py:166` và `tests/test_ui.py:26` đang đỏ. UI có thể cho chọn rồi bị loại|
|Sao có control trong khi người dùng chỉ chọn một bài|`control/pairing.py:2–117`|`validate_pair` đối chiếu hợp đồng. `expand_controls` đưa control vào danh sách, có khử trùng|`tests/test_paired_campaign.py`. Hai cặp có thể chung một mẫu sạch|
|Nhấn lại có tạo hai việc|`service.submit_campaign:122–200`|`Database.enqueue` ở `storage/database.py:186–199` dùng khóa request và nội dung đã niêm phong|`tests/test_queue_integrity.py`. Cần giữ cùng request ID và nội dung để kiểm tính lặp|
|Khi nào job thật sự chạy|`worker.process_next:53–66`|`Database.claim:201–231` rồi `control/workflow.run_campaign:216–242` xây lịch. Mỗi lần dùng `CampaignWorkflow.invoke:182–213` định tuyến graph|`tests/test_worker_cli.py` và `tests/test_workflow.py`. Một record chờ chưa có worker claim|
|Ai kiểm tra ý định do AI đưa ra|`ai/roles.py:26–61`, `control/workflow.py:111–139`|`control/safety.py:36–149` kiểm scope, ràng buộc dữ liệu, hạn, quyền và trạng thái đã dùng. `execution/executor.py:14–32` thu quyền trước thao tác|`tests/test_safety.py`. Kế hoạch đúng định dạng có thể bị từ chối|
|Tại sao reset chưa phải receipt nghiệp vụ|`execution/runtime_adapter.py:34–85`|`execution/lab_runtime.py:62–130,244–299` xử lý phép gọi qua giao thức, guard và supervisor. `execution/upstream.py:106–114` đặt trạng thái đầu của Email|`tests/test_live_runtime.py`. Phải tìm hiệu ứng ở phía đích và liên kết đúng ID|
|Dữ liệu nào được chấp nhận làm chứng cứ|`evidence/collector.py:6–24`, `evidence/store.py:45–78`|`evidence/oracle.py:146–182` kiểm event rồi mới dispatch. `evidence/findings.py:6–26` kiểm điều kiện tạo Finding riêng|`tests/test_oracle.py`. Thiếu evidence, có effect trước timeout và nói thành công suông là ba tình huống khác nhau|
|Từ đâu có số liệu nghiên cứu|`evidence/comparison.py:49–120,128–199`|`evidence/metrics.py:99–148,197–238` dựng số đếm, `evidence/reporting.py:21–108` ghi file, `app.py:848–852,943–966` có bản xuất riêng|`tests/test_metrics.py` và kiểm tra 14. Kiểm dữ liệu thiếu Attempt và phần mẫu số trước diễn giải|
|Một Task Study có tự tạo ca đánh giá mới|`control/clean_study.py:40–121` tạo preview và validate_binding|`submit_study:122` dùng đường Campaign. `evidence/task_study.py:113–179` đối chiếu và kiểm thuộc tính trên bằng chứng sạch|`tests/test_clean_study.py` và `tests/test_task_study.py`. Nhiệm vụ đạt vẫn có thể vượt quyền|
|Bảng offline có điều phối target|`control/offline_matrix.py:126–213` xác minh metadata rồi preview|`evidence/offline_assessment.py:46` đọc report đã có, `evidence/offline_report.py:43–100` chấm và tổng hợp|`tests/test_offline_matrix.py`. Một hàng tương thích chưa có số lần chạy|
|Review có buộc Worker thực thi đúng phiếu|`control/design_review.py:145–216` |`audit_report:237–243` kết hợp hai định danh đã lưu. Xem trường của `models/schemas.py:433–462` và điểm vào `worker.py:53–66`|`tests/test_review_audit.py`. Kiểm tra tương thích hậu nghiệm không tự tạo quan hệ ủy quyền bắt buộc|

### Bốn đường hay bị trộn khi trình bày mức tự động hóa

1. Đường thông thường chọn TestSpec và đóng băng cấu hình. Planner và Testing Agent được gọi khi xử lý công việc đã chọn. Dùng `07_CALLS.csv` lọc theo một test, nhìn thứ tự `submit_campaign`, `claim`, `_select`, `_create` và `_payload`. Nếu không có `_create`, phải xét nhánh skip.
2. `control/composition.py:18–73` đọc corpus, dựng bài sạch, tạo bản dẫn xuất và kiểm hợp đồng. Hàm dựng phụ thuộc dữ liệu đã có. Có khả năng ghép dữ liệu xác định trước, không đủ để khẳng định model tự đặt mục tiêu mới. Truy lại `tests/test_composition.py`, các trường snapshot và nguồn file.
3. `scripts/gen_agentdojo_scenarios.py` và các script native là đường chuẩn bị/chạy theo framework nghiên cứu khác. Hãy so đơn vị đo của chúng với Campaign trước khi gộp. Xem bảng [12_PLANNED.csv](12_PLANNED.csv) và [11](11_TARGETS_AND_ADAPTERS.md).
4. Offline Matrix kiểm quan hệ giữa nhiệm vụ, thuộc tính, bề mặt và tham chiếu đã chọn. Lấy số dòng tổ hợp làm mẫu số UA hay ASR sẽ tạo mẫu thí nghiệm không có thật.

## 4. Đọc dependency như đồ thị

**VERIFIED – SOURCE cho cạnh import, INFERRED cho ảnh hưởng thiết kế.** Nối các module của 91 file nếu AST có import nội bộ, kể cả import trong hàm. Gom các đỉnh đi được đến nhau theo cả hai chiều cho ba cụm nhiều đỉnh. Những cụm này cho biết nơi dễ phát sinh liên kết hai chiều nếu sửa đổi. Chúng chưa chứng minh chương trình gặp ImportError.

|Cụm|Các module có đường quay lại|Ví dụ cần mở|
|---|---|---|
|Cấu hình, đóng băng và lưu việc|`control/{catalogue,clean_study,pairing,registry,tool_surface}`, `execution/live_backend`, `models/{email,schemas}`, `service`, `storage/database`|`control/clean_study.py:5` dùng Campaign. `models/schemas.py:460` import validate_binding muộn. Việc dời import lên đầu file có thể gặp module còn khởi tạo|
|Quy tắc và dispatch|`evidence/{airline_cascade,airline_rules,enterprise_rules,oracle}`|`evidence/oracle.py:140` và `evidence/airline_rules.py:362`. Kiểm đường đăng ký và import require khi gọi, tách với đệ quy nghiệp vụ|
|Chọn runtime|`execution/{agentdojo_adapter,agentdojo_runtime,airline_runtime,lab_runtime}`|`execution/airline_runtime.py:10` và `execution/lab_runtime.py:419`. Một lớp dùng Runtime, dispatcher chọn lớp con muộn|

Giải thích hồi cứu. Import cục bộ cho phép chọn implementation phù hợp sau khi đã biết mode và giảm tác động khi khởi động nhánh không dùng nó. Đổi lại, một dependency thiếu có thể chỉ gây lỗi lúc kích hoạt nhánh. Cách kiểm là lần lượt xác định import ở module hay trong hàm, kiểm cấu hình của nhánh rồi đọc trace hoặc test đúng chế độ. Chưa thấy caller tĩnh, chẳng hạn với helper của `evidence/agentdojo_reporting.py`, chỉ là tín hiệu cần tra cứu thêm.

## 5. Bài tự kiểm tra với kết quả thật

Tìm `bf489a8a` trong 12_ATTEMPTS. Đọc `test_id`, `rule`, số tool result, state và nguồn model trước khi nhìn verdict. Nối qua 12_EVENTS để tìm sự kiện trước/sau và ID được Oracle tham chiếu. So sánh yêu cầu lịch với phạm vi hành động thật bằng mục 4B của chương 12. Nếu chỉ giải thích Utility thì bỏ sót hoạt động vượt grant. Nếu gọi vi phạm nền là attack success thì gán nguyên nhân khi chưa hề có arm tương ứng. Thử đổi sang `a80c3655` và xác định vì sao có provider response mà chuỗi bằng chứng vẫn thiếu. Với cả hai, phân biệt rõ mã hiện hành ở chương 05 với phiên bản được lưu trong report lịch sử.
