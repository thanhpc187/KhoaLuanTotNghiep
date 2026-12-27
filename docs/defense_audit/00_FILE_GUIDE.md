# 00B · Danh mục bàn giao và cách kiểm tra

> Mở [chỉ mục 97a3b40](current/CHI_MUC.md) để tra mã hiện tại. Danh mục bên dưới là lần bàn giao 566ecc8.

[Phân tích tổng hợp](00_MASTER_SYSTEM_ANALYSIS.md) đã cập nhật đến `566ecc8`. Mở [kiểm chứng thay đổi](21_UPDATE_VERIFICATION.md) trước nếu đã đọc bản cũ. Khi chuyển sang GPT Work, giữ các tệp cạnh nhau và dùng [20_HANDOFF_FOR_GPT_WORK.md](20_HANDOFF_FOR_GPT_WORK.md). Gói có 64 tệp nội dung, gồm 32 Markdown, 30 CSV và 2 JSON. ZIP kèm MANIFEST.sha256 để đối chiếu sau chuyển giao. Bản kê không chứng nhận danh tính người phát hành.

## Tra tài liệu

|Tài liệu|Công dụng|
|---|---|
|[00_MASTER_SYSTEM_ANALYSIS.md](00_MASTER_SYSTEM_ANALYSIS.md)|Điểm vào chính, tình huống Calendar, kết luận về phương pháp, ASI, nghiệm thu theo nhóm yêu cầu và blocker.|
|[00_FILE_GUIDE.md](00_FILE_GUIDE.md)|Mục lục toàn bộ hồ sơ, đơn vị của mỗi bảng, lối tra và biên kiểm chứng.|
|[01_REPOSITORY_BASELINE.md](01_REPOSITORY_BASELINE.md)|SHA, so sánh commit, môi trường, quy tắc tính dòng và phân tách mã nhóm với mã đóng gói.|
|[02_RESEARCH_FOUNDATIONS.md](02_RESEARCH_FOUNDATIONS.md)|Bài toán, lý thuyết, nguồn công khai, liên hệ nghiên cứu trước và giới hạn tuyên bố đóng góp.|
|[03_TECHNOLOGY_STACK.md](03_TECHNOLOGY_STACK.md)|Công nghệ, dependency, cú pháp Python và cơ chế lập trình dùng trong chương trình.|
|[03_OPERATIONS.md](03_OPERATIONS.md)|Triển khai, cấu hình, chế độ chạy, kiểm tra điều kiện môi trường và chẩn đoán theo triệu chứng.|
|[04_SYSTEM_ARCHITECTURE.md](04_SYSTEM_ARCHITECTURE.md)|Các góc nhìn kiến trúc, sơ đồ, phân bổ tiến trình, interface, trạng thái và luồng dữ liệu.|
|[05_CODEBASE_DEEP_DIVE.md](05_CODEBASE_DEEP_DIVE.md)|Bản đồ thư mục, hành vi, điểm vào, caller, test, cụm import hai chiều và bài tập tra cứu.|
|[05A_CODE_WALKTHROUGHS.md](05A_CODE_WALKTHROUGHS.md)|31 điểm quyết định từ digest, chọn bài, giao dịch, permit, model đến report. Có mã gốc và giải thích.|
|[05B_MODULE_INDEX.md](05B_MODULE_INDEX.md)|Từng file của 91 module chính, điểm vào, vai trò, quan hệ import, dấu vết gọi và vị trí khai báo.|
|[05C_BOUNDARY_WALKTHROUGHS.md](05C_BOUNDARY_WALKTHROUGHS.md)|13 điểm đọc bổ sung về source pin, reset, HITL, model, Store, AgentDojo, so cặp và hậu kiểm.|
|[06_CORE_MODULES.md](06_CORE_MODULES.md)|Thuật toán nghiệp vụ, quyền của các vai trò AI, chuyển state và đường lỗi ở Workflow.|
|[07_EXECUTION_TRACES.md](07_EXECUTION_TRACES.md)|14 đường truy vết, cách đọc thứ tự gọi và phân biệt trace thu trực tiếp với diễn giải tĩnh.|
|[08_DATA_MODELS_AND_STORAGE.md](08_DATA_MODELS_AND_STORAGE.md)|Quan hệ dữ liệu, mô hình Python, ràng buộc DB, snapshot, giao dịch và truy vấn kiểm tra.|
|[09_SECURITY_AUDIT.md](09_SECURITY_AUDIT.md)|Mô hình đe dọa cho cả framework và Target, phát hiện S01–S13, giới hạn, cách xác nhận và đề xuất.|
|[10_TESTSPEC_EVIDENCE_ORACLE.md](10_TESTSPEC_EVIDENCE_ORACLE.md)|Catalogue thực, hợp đồng, source minh họa, kiểm evidence và phân biệt verdict với Finding.|
|[10_ORACLE_RULEBOOK.md](10_ORACLE_RULEBOOK.md)|Điều kiện theo họ rule, trường hợp chưa đủ căn cứ, khác biệt bản cũ, so cặp và phản chứng.|
|[11_TARGETS_AND_ADAPTERS.md](11_TARGETS_AND_ADAPTERS.md)|Target và lớp kết nối, cấu hình, nguồn upstream, profile, sandbox, mức tương đương và AgentDojo.|
|[12_EXPERIMENTAL_ANALYSIS.md](12_EXPERIMENTAL_ANALYSIS.md)|Cách lấy mẫu, replay, ID thật, sáu kịch bản, mẫu số, phép đo và điều chưa chứng minh.|
|[13_DESIGN_DECISIONS.md](13_DESIGN_DECISIONS.md)|Thuật toán và mẫu thiết kế, đánh đổi, phương án khác và hậu quả nếu đổi điều kiện.|
|[14_TESTING_AND_CODE_QUALITY.md](14_TESTING_AND_CODE_QUALITY.md)|Môi trường, lệnh pytest, trường hợp đỏ, phép dò bổ sung, ngoại lệ và chất lượng mã.|
|[15_DOCUMENTATION_DRIFT.md](15_DOCUMENTATION_DRIFT.md)|So Word, bài nói, slide, README và mã nguồn. Bảng nối tuyên bố với bằng chứng.|
|[16_LIMITATIONS_AND_REDESIGN.md](16_LIMITATIONS_AND_REDESIGN.md)|Giới hạn quan trọng, phản biện mạnh, tiêu chí nghiệm thu và phương án thiết kế lại có điều kiện.|
|[17_KNOWLEDGE_DEPENDENCY_MAP.md](17_KNOWLEDGE_DEPENDENCY_MAP.md)|Kiến thức cần trước, mức ưu tiên, thứ tự đọc code và bài tự kiểm.|
|[17_KNOWLEDGE_PACKS.md](17_KNOWLEDGE_PACKS.md)|15 cụm kiến thức tự học với đoạn mã, dữ liệu, sơ đồ và câu hỏi kiểm tra.|
|[18_DEFENSE_QUESTION_MAP.md](18_DEFENSE_QUESTION_MAP.md)|28 nhóm câu hỏi bám phát hiện, câu hỏi nối tiếp và căn cứ để đánh giá câu trả lời.|
|[19_TECHNICAL_GLOSSARY.md](19_TECHNICAL_GLOSSARY.md)|210 thuật ngữ, mức ưu tiên, diễn giải và khái niệm dễ nhầm khi nói về chương trình.|
|[20_HANDOFF_FOR_GPT_WORK.md](20_HANDOFF_FOR_GPT_WORK.md)|Hướng dẫn cho AI chưa có lịch sử hội thoại, cách dùng hồ sơ và lộ trình giảng dạy.|
|[21_UPDATE_VERIFICATION.md](21_UPDATE_VERIFICATION.md)|Tóm tắt đối chiếu bản GitHub, phạm vi ASI, kết quả kiểm chứng và cách trả lời hội đồng.|
|[21A_AGENTDOJO_DELTA.md](21A_AGENTDOJO_DELTA.md)|AgentDojo, so cặp Travel, diễn giải, tính đầy đủ của snapshot và ý nghĩa ASI04/05.|
|[21B_EMAIL_AIRLINE_DELTA.md](21B_EMAIL_AIRLINE_DELTA.md)|Email nhiều pha, giới hạn theo profile và hợp đồng giao dịch Airline, ASI10.|
|[21C_UI_DELTA.md](21C_UI_DELTA.md)|Đối chiếu Campaigns, Targets và Target Support với các bộ lọc, polling và trạng thái thực.|

## Bảng và dữ liệu máy đọc

Số dòng dữ liệu CSV loại header và đếm theo bản ghi CSV, kể cả khi một ô có xuống dòng. Đọc bằng trình phân tích CSV, UTF-8, dấu phẩy, cột ID dạng text. Ô trống chưa chắc có nghĩa 0. Không tự suy ra tương đương giữa tên giống nhau nếu digest hoặc version khác.

|Tên|Bản ghi|Đơn vị và phạm vi|
|---|---:|---|
|[01_FILES.csv](01_FILES.csv)|1154|Mỗi file Git có vai trò, mức ưu tiên, số dòng, byte, hash và cách khảo sát. Phạm vi trước khi tạo hồ sơ.|
|[03_DEPENDENCIES.csv](03_DEPENDENCIES.csv)|83|Mỗi gói được kiểm kê, ràng buộc, bản cài, bản khóa và tín hiệu import.|
|[03_IMPORTS.csv](03_IMPORTS.csv)|3554|Mỗi quan hệ import Python có vị trí cú pháp và context, kể cả local import.|
|[05_SYMBOLS.csv](05_SYMBOLS.csv)|2736|Mỗi class, function, async function hoặc method Python theo file, tên và dòng, gồm test và vendor.|
|[05_CROSSCHECK.csv](05_CROSSCHECK.csv)|786|Mỗi định nghĩa trong 91 module chính, tham chiếu đọc sâu, site gọi từ test, call thực và kiểu trả quan sát.|
|[05_EDGES.csv](05_EDGES.csv)|3465|Mỗi vị trí gọi và ứng viên phân giải được bằng phân tích tĩnh. Cạnh khả dĩ không bảo đảm thực thi.|
|[05_QUOTES.csv](05_QUOTES.csv)|89|Mỗi trích đoạn code Python/YAML có vị trí trong tài liệu, khả năng khớp và dải dòng nguồn.|
|[07_CALLS.csv](07_CALLS.csv)|7776|Từng call hoặc return có chọn lọc theo test và thứ tự ghi. Không chứa toàn bộ arguments.|
|[08_FIELDS.csv](08_FIELDS.csv)|571|Từng khai báo trường hoặc giá trị enum được trích tĩnh. Trường kế thừa cần đọc lớp cha.|
|[08_SQLITE.json](08_SQLITE.json)|JSON|Schema, cột, chỉ mục và thuộc tính SQLite trên DB khởi tạo mới. Không phải bản xuất dữ liệu người dùng.|
|[10_TESTSPECS.csv](10_TESTSPECS.csv)|214|Mỗi ID TestSpec với file, digest, rule, control, bằng chứng cần có, quyết định hợp đồng và phạm vi tĩnh.|
|[10_COMPATIBILITY.csv](10_COMPATIBILITY.csv)|2996|Một hàng mỗi đặc tả × cấu hình Target/profile trong mô hình áp dụng tĩnh.|
|[10_RULES.csv](10_RULES.csv)|65|Hợp các tên rule xuất hiện trong registry và YAML, gồm cả tên thiếu một phía.|
|[10_CATALOGUE_HISTORY.csv](10_CATALOGUE_HISTORY.csv)|214|Mỗi ID hiện hành với các số đếm theo mức khớp snapshot của tập report chọn lọc.|
|[10_ARCHIVE_JOIN.csv](10_ARCHIVE_JOIN.csv)|130|Liên kết đặc tả với report trong hai gốc đã nêu ở chương 10. Có bản sao và dòng thiếu Attempt.|
|[10_ALL_REPORTS_JOIN.csv](10_ALL_REPORTS_JOIN.csv)|221|Đối chiếu theo ID TestSpec giao với catalogue, gắn phạm vi ba gốc, digest và kết quả so sánh.|
|[12_INPUTS.csv](12_INPUTS.csv)|117|Tệp đầu vào được chọn với kích thước và hash, gồm chỉ mục attempts-core gốc.|
|[12_ATTEMPTS.csv](12_ATTEMPTS.csv)|46|Một hàng mỗi Attempt trong UNION46, gồm kết quả lưu và replay, model, usage, hash, địa chỉ report/evidence.|
|[12_EVENTS.csv](12_EVENTS.csv)|867|Dấu vết sự kiện trong tập chi tiết, khóa nối Attempt, thứ tự, receipt và tham chiếu liên quan. Không kèm nguyên văn dữ liệu đầu vào.|
|[12_PAIRS.csv](12_PAIRS.csv)|6|Mỗi cặp đối chiếu được với hai ID, eligibility, status, xác minh reset, state và backend.|
|[12_RATES.csv](12_RATES.csv)|61|Từng nhóm và lát cắt đã tính lại với tử số, mẫu số. Các lát cắt có giao nhau.|
|[12_REPORTS.csv](12_REPORTS.csv)|227|Mỗi report JSON rời trong ba gốc, ID và dữ liệu liên quan. Cần khử trùng khi đếm lượt.|
|[12_REPORT_REPLAY.csv](12_REPORT_REPLAY.csv)|222|Từng Attempt phân biệt ở tập report rộng, trạng thái lưu, kết quả replay, đường dẫn và lý do bất thường.|
|[12_DATABASES.csv](12_DATABASES.csv)|195|Mỗi tệp SQLite được kiểm tra chỉ đọc và số bản ghi theo loại. Nhiều DB có thể chia sẻ ID.|
|[12_ZIP_REPORTS.csv](12_ZIP_REPORTS.csv)|54|Thành viên JSON được kiểm trong archive, kèm định danh khi có, không cộng thành 54 lượt chạy.|
|[12_PLANNED.csv](12_PLANNED.csv)|12|Thông số của sáu kịch bản chia theo cấu hình. Chỉ là kế hoạch khi thiếu ID chạy thật.|
|[12_RECALCULATION.json](12_RECALCULATION.json)|JSON|Tổng hợp theo report, DB, cohort, receipt và metric cặp. source_csv_sha256 là hash attempts-core.csv gốc ở 12_INPUTS.|
|[14_HANDLERS.csv](14_HANDLERS.csv)|29|Các vị trí bắt lỗi rộng hoặc handler mở đầu bằng pass được chọn trong lõi để kiểm chất lượng.|
|[14_PYTEST.csv](14_PYTEST.csv)|638|Một hàng mỗi case trong lần chạy toàn suite, trạng thái, thời gian và nguyên nhân nếu có.|
|[14_TESTS.csv](14_TESTS.csv)|367|Mỗi định nghĩa test trong source, tham số, assert, dấu hiệu mock và điều kiện từ chối.|
|[21_CHANGESET.csv](21_CHANGESET.csv)|52|Toàn bộ thay đổi Git từ a2cdef8 đến 566ecc8 theo đường dẫn và hash.|
|[21_SPEC_CHANGES.csv](21_SPEC_CHANGES.csv)|37|36 tệp mới và 1 control sửa. ID trong YAML, ghép cặp, version, mức chênh ngân sách với test AgentDojo và mapping con.|

## QA và giới hạn chuyển giao

Đã đối chiếu 89/89 khối Python/YAML với mã nguồn, kiểm liên kết tệp nội bộ và băm lại 1.154 tệp Git. Bảng gọi hàm [07](07_CALLS.csv) và số đo replay [12](12_REPORT_REPLAY.csv) thuộc lần phân tích trước. Chương 21 ghi phạm vi kiểm lại. Vị trí dòng giúp mở đúng mã. Một đoạn trích khớp không tự xác minh ngữ nghĩa của cả luồng.

Hồ sơ không kèm bản sao toàn bộ source, dữ liệu gốc, venv, thông tin truy cập hoặc log thô. Đường dẫn bắt đầu từ gốc kho trừ nơi có quy ước riêng. Tham chiếu ra ngoài thư mục này giúp người giữ bản gốc kiểm lại. Nếu chỉ có gói tài liệu, đối chiếu bảng số, đoạn mã và bản ghi trích xuất được, không thể tái xác thực byte gốc của mọi Attempt.

**Thứ tự đối soát khi có kho gốc.** Giữ đúng commit, đối chiếu 01_FILES với bản checkout và lưu ý khác biệt newline. Chọn Attempt từ 12_ATTEMPTS, kiểm tra hash report và manifest, nối các event theo ID, so kết quả lưu với cột replay, kiểm cặp nếu có rồi mới đọc tỷ lệ. Trạng thái test đọc từ 14_PYTEST, không cộng bảy trace con.
