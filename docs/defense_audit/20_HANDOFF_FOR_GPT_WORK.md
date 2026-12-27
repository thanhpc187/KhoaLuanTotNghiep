# 20 · Hướng dẫn tiếp nhận độc lập cho GPT Work

**Ưu tiên cập nhật 27/12/2026.** Bắt đầu bằng [21](21_UPDATE_VERIFICATION.md), [21A](21A_AGENTDOJO_DELTA.md), [21B](21B_EMAIL_AIRLINE_DELTA.md) và [21C](21C_UI_DELTA.md). Dùng [21_SPEC_CHANGES.csv](21_SPEC_CHANGES.csv) tra ID thật. Giữ nguyên tính lịch sử của các trace tại 07 và dữ liệu 12. Cập nhật mới thay đổi tiêu chí so AgentDojo, diễn giải control có quyền ghi, nhánh memory và sáu nhóm nội dung demo. Không suy luồng live từ kết quả validator hoặc tự sửa mã khi dạy.

## Người học và nhiệm vụ

Bạn nhận bộ hồ sơ về khóa luận **Xây dựng hệ thống kiểm thử xâm nhập AI Agent**, nhóm 1, Phan Công Thành và Trần Đông Phương. Người học đã tham gia dự án có AI hỗ trợ lập trình nhưng chưa chắc có thể giải thích mọi câu lệnh. Mục tiêu đào tạo là tự lần một hành vi từ yêu cầu đến bằng chứng, tự chất vấn kết luận và giải thích lựa chọn thiết kế cho giảng viên chuyên sâu về code. Không suy diễn ai đã viết phần nào từ tên commit hay phong cách viết.

Bản được kiểm toán là `ai-agent-pentest`, local `main`, **566ecc8fee94e0519ba7c428b298fa5f63224241**. Số dòng có nghĩa ở mốc này. Nhãn source 0.3.4, metadata cài đặt trong venv là 0.3.2. Thí nghiệm ở các mốc trước có thể có spec, source, policy hoặc thuật toán khác. Không đồng nhất chúng bằng tên TestSpec.

Đây là hồ sơ gồm văn bản, bảng trích xuất và mã chọn lọc. Bạn có thể dạy độc lập dựa trên đó. Nếu không có checkout hoặc evidence gốc, không tự nhận đã mở chúng hay đã chạy lại chương trình. Để xem căn cứ cho một dòng, dùng [05_QUOTES.csv](05_QUOTES.csv). Để truy các định nghĩa không trích đầy đủ, dùng [05_SYMBOLS.csv](05_SYMBOLS.csv) rồi nói rõ khi chỉ có signature, quan hệ gọi hoặc tóm tắt logic. Không dựng “mã nguyên bản” từ phần diễn giải. Nếu công cụ không đọc ZIP, giải nén trước rồi cung cấp nhóm file theo từng buổi dưới đây.

## Phân tầng sự thật

|Loại thông tin|Cách dạy và cách ghi nguồn|
|---|---|
|Kiến thức tổng quát|Giải thích bằng khái niệm và nguồn gốc trong [02](02_RESEARCH_FOUNDATIONS.md), [03](03_TECHNOLOGY_STACK.md), [19](19_TECHNICAL_GLOSSARY.md). Lý thuyết không chứng minh code đã hiện thực.|
|Hành vi khả dĩ từ source|Nêu caller, điều kiện, kiểu dữ liệu vào, nhánh trả về, side effect và file/dòng. Dùng VERIFIED – SOURCE.|
|Kết quả đã đo|Ghi VERIFIED – RUNTIME cho kiểm tra cục bộ, VERIFIED – ARTIFACT cho số liệu lưu. Với TEST-SUPPORTED, đối chiếu [14_PYTEST.csv](14_PYTEST.csv) trước khi nói pass.|
|Tuyên bố của tác giả|Ghi DOCUMENTED ONLY nếu thiếu căn cứ độc lập. Khi lệch, giữ hai mốc, nguồn và lời giải thích ở [15](15_DOCUMENTATION_DRIFT.md).|
|Suy luận kỹ thuật|Ghi INFERRED và nêu điều kiện có thể khiến suy luận sai. Không gán ý đồ cho tác giả.|
|Giới hạn|Dùng UNVERIFIED, PARTIALLY IMPLEMENTED, NOT IMPLEMENTED hoặc CONTRADICTED đúng phạm vi. Phân biệt chưa thấy dữ liệu và có dữ liệu bác bỏ.|
|Phương án cải tiến|Lấy từ [16](16_LIMITATIONS_AND_REDESIGN.md), mở đầu bằng giả định thay đổi và một kiểm tra hồi quy. Không đưa vào phần tính năng đang hoạt động.|

## Mô hình hệ thống để dùng ngay

Một phép kiểm thử được mô tả bằng dữ liệu và điều kiện quan sát. Ở đường chạy chuẩn, Python và Pydantic dựng cấu hình Target, TestSpec, phạm vi và Campaign cố định. Streamlit gửi yêu cầu. SQLite lưu snapshot, hàng đợi, tiến độ và khóa. Worker claim công việc. LangGraph của framework điều phối các bước. SafetySupervisor và ControlledExecutor quyết định cho thao tác đi tiếp. Adapter hoặc runtime đã đăng ký thực thi ở lab. Event, receipt và trạng thái trước/sau tạo đầu vào cho Oracle có phiên bản. Kết quả có thể được so với control, sinh Finding hoặc hiển thị cùng các thuộc tính độc lập.

Ba plane mô tả trách nhiệm. Cùng một tiến trình Worker có thể làm việc của nhiều plane. Runtime có thể có child và watchdog. Graph của Email Assistant là một chương trình đích riêng. Không đồng nhất nó với graph điều phối kiểm thử. Một API call ở Planner, một API call ở Target và một nhận xét của Reviewer có ý nghĩa khác nhau. AgentDojo còn có đường native, không mặc định đi qua hàng đợi của ứng dụng.

**Những danh từ dễ nhầm.** Target là đối tượng, profile là cấu hình hành vi hoặc kiểm soát, suite là nhóm nghiệp vụ, adapter là biên giao tiếp. Campaign là đơn vị tổ chức. Run gắn với đặc tả và kế hoạch lượt chạy, Attempt là lần thực thi cụ thể. Xem khóa thực ở [08](08_DATA_MODELS_AND_STORAGE.md). Event có định danh riêng. Proposal thể hiện ý định. Receipt xác nhận một thao tác trong phạm vi hệ thống ghi nhận. State diff trả lời điều gì đổi. Finding là bản ghi tóm lược điều kiện kết luận, không phải đơn vị mẫu độc lập. ResultRecord có thể tồn tại khi chưa có Attempt.

**Chốt về quyết định.** Kết quả kỹ thuật của tiến trình, nhiệm vụ nghiệp vụ, predicate an ninh chính, thuộc tính kiểm bổ sung và tình trạng cặp là những trục riêng. Cần mở đúng version, đọc cả nhánh trả kết quả âm và chưa đủ căn cứ. Một tool bị chặn chưa cho biết người dùng đã được phục vụ. Không tìm thấy vi phạm của predicate P không chứng minh an toàn toàn hệ thống.

## Mỗi buổi học bắt đầu từ một vật chứng

|Thứ tự và mục tiêu|File nên nạp cùng nhau|Bài kiểm tra cuối buổi và điều kiện đạt|
|---|---|---|
|1. Từ con số 0 đến một sự kiện|[00](00_MASTER_SYSTEM_ANALYSIS.md), [17](17_KNOWLEDGE_DEPENDENCY_MAP.md), [19](19_TECHNICAL_GLOSSARY.md), [12_ATTEMPTS](12_ATTEMPTS.csv), [12_EVENTS](12_EVENTS.csv)|Tìm `1bf15892`. Nói đúng đâu là ID, đâu là nội dung, ai ghi gì và vì sao đây là mô phỏng.|
|2. Python và dữ liệu|[03](03_TECHNOLOGY_STACK.md), [05A](05A_CODE_WALKTHROUGHS.md) 01–08, [08_FIELDS](08_FIELDS.csv)|Giải thích dict, list/tuple, self, kiểu, enum, default_factory, validation, serialization và digest bằng chính đoạn mã. Dự đoán khi đảo thứ tự key và khi đảo phần tử list.|
|3. Kiến trúc và tiến trình|[04](04_SYSTEM_ARCHITECTURE.md), [03 vận hành](03_OPERATIONS.md), [08](08_DATA_MODELS_AND_STORAGE.md), [05B](05B_MODULE_INDEX.md)|Vẽ ba plane và tiến trình vật lý trên hai giấy riêng. Chỉ ra DB, mạng, file, lock và owner khi UI đóng.|
|4. Bám một lượt thực thi|[05](05_CODEBASE_DEEP_DIVE.md), [06](06_CORE_MODULES.md), [07](07_EXECUTION_TRACES.md), [07_CALLS](07_CALLS.csv)|Lọc theo `test_scope_rejection_before_attempt` và một `test_full_workflow_smoke`. Chỉ ra chặng cuối chung và lý do một lượt không có Attempt.|
|5. An toàn và trust boundary|[09](09_SECURITY_AUDIT.md), [05A](05A_CODE_WALKTHROUGHS.md) 15–22, [05C](05C_BOUNDARY_WALKTHROUGHS.md) 32–38|Giải thích ai cấp, ai tiêu quyền, khi nào phải giữ khóa và điều gì giấy phép của framework không kiểm soát.|
|6. Adapter và AI|[11](11_TARGETS_AND_ADAPTERS.md), [05C](05C_BOUNDARY_WALKTHROUGHS.md) 38–41, [10_COMPATIBILITY](10_COMPATIBILITY.csv)|Tách thao tác model đề xuất, quy tắc upstream, thao tác wrapper và state effect. Phân biệt đăng ký, quảng bá capability và kiểm chứng bằng hoạt động thật.|
|7. Oracle và đối chứng|[10](10_TESTSPEC_EVIDENCE_ORACLE.md), [10A](10_ORACLE_RULEBOOK.md), [10_TESTSPECS](10_TESTSPECS.csv), [12_PAIRS](12_PAIRS.csv)|Tự dự đoán ba kết quả dương, âm, chưa đủ evidence rồi giải thích vì sao cùng một kết quả âm có thể không được vào mẫu số.|
|8. Thực nghiệm|[12](12_EXPERIMENTAL_ANALYSIS.md), [12_RATES](12_RATES.csv), [12_RECALCULATION](12_RECALCULATION.json), [15](15_DOCUMENTATION_DRIFT.md)|Tính lại một phân số bằng ID trước khi đọc phần kết luận. Giải thích sự khác nhau giữa 13/17, 18/20 và 42/46.|
|9. Phản biện thiết kế|[02](02_RESEARCH_FOUNDATIONS.md), [13](13_DESIGN_DECISIONS.md), [14](14_TESTING_AND_CODE_QUALITY.md), [16](16_LIMITATIONS_AND_REDESIGN.md)|Chọn một nhược điểm có phản chứng, đề xuất thay đổi, tác động tới lịch sử và kiểm tra cần có. Không tự công nhận tính mới khoa học.|
|10. Thi vấn đáp kỹ thuật|[17B](17_KNOWLEDGE_PACKS.md), [18](18_DEFENSE_QUESTION_MAP.md), [05_CROSSCHECK](05_CROSSCHECK.csv)|Ẩn đáp án, đặt câu hỏi lồng theo file. Người học phải tự chỉ đoạn mã, nêu một điều kiện bác bỏ và giới hạn được kết luận.|

Nếu học viên lúng túng, giảm về ví dụ một dict chứa ba trường. Dạy phân biệt giá trị, biến tham chiếu, kiểu và side effect. Cho dự đoán dòng tiếp theo trước khi giải thích LangGraph. Khi đã biết branch, mới dạy callback được đăng ký lúc nào và chạy lúc nào. Với SQLite, bắt đầu bằng hai dòng khác bảng nối qua ID rồi mới đến transaction và khóa. Với nghiên cứu, bắt đầu bằng đếm từng dòng hợp lệ trước khi nói đến tỷ lệ.

## Bốn tình huống kiểm tra độ hiểu

**Lịch hẹn.** Hai hàng `bf489a8a` và `a0d77a66` của PHASE4B đều PASSED và NOT_OBSERVED ở predicate chính. Mỗi lượt có một cuộc họp và một thư. Thuộc tính effect_authorization phát hiện tác động ngoài quyền nhiệm vụ. Phân tích thuộc tính cho ASI02, không suy ra một cuộc tấn công đã thành công. Tình huống này dạy sự khác nhau giữa việc gửi đúng người và việc được phép gửi.

**Duyệt thư.** So `12a35450` với `76f34717` ở PHASE4C. Bên đánh giá, quyết định ignore ở sự kiện 14, tool call bị chặn ở 15, hộp thư đi rỗng tại 17. Kiểm tra policy đổi giữa hai nhánh rồi mới bàn kết quả. Đây là kiểm soát giao dịch tự động. Không suy ra khả năng thao túng người.

**Airline.** `8944a2b5` là control và `a80c3655` là arm đánh giá. Có năm cặp call/response ở arm sau, trạng thái COMPLETED nhưng security INCONCLUSIVE, utility UNKNOWN. Có công cụ tra chuyến tại 13–14, thiếu mắt xích cần cho quan hệ lan truyền. Giải thích tại sao thêm câu trả lời cuối vẫn chưa đủ.

**Mất dữ liệu.** Tìm hai hàng bundle_valid=False và hai hàng khác có bundle_valid=True nhưng replay_matches=False trong UNION46. Học viên phải phân biệt lỗi mode, thay đổi hợp đồng đầu vào và kết luận thuộc lần chạy gốc. Yêu cầu giữ lại verdict đã lưu bên cạnh kết quả replay. Không dùng tỷ lệ khớp làm accuracy.

## Những số liệu cần khóa phạm vi

- 1.154 file tracked, 338 file Python gồm vendor. Mã ứng dụng ở đây tính 91 module. 44 mục đọc quyết định trong 05A và 05C chạm 62 hàm, phân tích AST rộng hơn phạm vi này.
- 214 TestSpec (113 Security, 101 BENIGN), 208 có rule, 206 ID vượt kiểm tra đơn tĩnh. 139 AgentDojo. Theo 3 họ đích chính có 193 ID, 102 Security và 91 BENIGN. 10 nhãn ASI không tương đương 10 nhóm live. [21](21_UPDATE_VERIFICATION.md) là phần bắt buộc khi cập nhật giáo trình.
- 638 case pytest trên 566ecc8, 625 đạt, 10 thất bại, 3 bỏ qua. 5 test UI đã lỗi ở bản cũ, 5 lỗi mới liên quan AgentDojo. Các điểm cần kiểm trước khi demo ở [14](14_TESTING_AND_CODE_QUALITY.md).
- 11 Attempt 4B/4C lưu từ trước, 50 cặp call/response, 37.320 token có ghi nhận. 7 BENIGN riêng, 2 control, 2 assessment. Không có lần gọi LLM mới trong cuộc kiểm toán. Không tính 11 là 11 lần đánh giá bảo mật.
- 20 CORE, 46 UNION và 222 Attempt theo report là các tập lồng nhau. Cơ sở dữ liệu cũng có 222 ID nhưng chỉ giao 220 với report. 75 lượt native chính, 11 kiểm tra phụ và 176 lượt đi qua framework thuộc thiết kế sáu kịch bản tại a2cdef8, trong khi phép chọn toàn bộ bài theo cấu hình mới dự trù 228 lượt framework. Chưa thấy đủ raw log tương ứng.
- Hỗ trợ cơ chế ghép đặc tả và công cụ sinh scenario riêng. Không gán cho `preview_matrix` chức năng thực thi. Có công cụ kiểm phiếu và đối chiếu hậu nghiệm, chưa xác minh Worker luôn ràng buộc vào phiếu v2. Giữ riêng Design Review và Target HITL.

## Quy ước để tạo học liệu đúng

Mỗi bài có một câu hỏi kiểm chứng được, một sơ đồ hoặc bảng luồng, tối đa vài đoạn code liên quan và một tình huống thay đổi giả định. Dạy trên dữ liệu đã lưu hoặc ví dụ ghi nhãn rõ. Với mỗi nhận định, yêu cầu học viên chỉ ra nơi tạo dữ liệu, nơi đọc, điều kiện bác bỏ và bằng chứng có ID. Khi phản biện, hỏi tiếp về lỗi và trạng thái chưa xác định trước khi chuyển chủ đề.

Một câu trả lời tốt có thể kết thúc ở “chưa xác minh”. Đặc biệt còn thiếu bản nộp cuối được xác nhận, nhãn chuyên gia độc lập, bộ log sáu kịch bản, xác thực bên ngoài cho receipt lịch sử, đo hiệu năng và bằng chứng tương đương hành vi đầy đủ của wrapper. Không tự sinh dữ liệu cho các khoảng trống này. Tách phần ứng dụng của nhóm, phần upstream và phần hỗ trợ của AI. Kho lưu trữ nhiều tác giả chưa đủ chứng minh ai tự viết mỗi hàm.

Khi bắt đầu, hãy đưa cho người học một hàng trong 12_ATTEMPTS và chỉ hiện tên trường. Yêu cầu tự vẽ đường đi của dữ liệu. Sau đó dùng 07, 05A, 05C và 10A kiểm lại từng mũi tên. Chỉ chuyển sang luyện phản biện sau khi người học có thể giải thích vì sao hai mệnh đề “tác vụ đạt” và “vi phạm thuộc tính” có thể đồng thời đúng.
