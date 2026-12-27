# 18. Bản đồ câu hỏi phản biện

Mỗi nhóm có một câu hỏi mở, các điểm kiểm tra được và một câu truy vấn tiếp. Mục đích là kiểm tra khả năng giải thích đường đi trong mã và giới hạn của kết luận. Có thể dừng sau câu chính hoặc yêu cầu người trình bày tự mở file và dự đoán kết quả khi thay đổi một điều kiện. Các ý trả lời là tiêu chí đánh giá, không cần đọc thuộc.

**Mốc dùng chung** · `566ecc8fee94e0519ba7c428b298fa5f63224241`. Đường dẫn mã tính từ gốc `ai-agent-pentest/`. `D/` chỉ `../Bao-ve-khoa-luan/Minh-chung-Chuong-4/`. Các CSV không có tiền tố nằm cạnh chương này. Dùng [chỉ mục Attempt](12_ATTEMPTS.csv), [chuỗi sự kiện](12_EVENTS.csv) hoặc [kiểm kê báo cáo](12_REPORT_REPLAY.csv) để nối tiền tố ID với bằng chứng đầy đủ. Tra tên kiểm thử theo file và dòng trong [danh mục test](14_TESTS.csv), sau đó kiểm trạng thái chạy trong [kết quả pytest](14_PYTEST.csv).

**Chọn đường hỏi theo thời gian.** Với khoảng năm phút, lấy câu 1, 2, 11 và 21 để kiểm tra khả năng trình bày từ mục tiêu tới số liệu. Với phiên đọc code, dùng 5, 6, 12, 16, 18 và 27. Với phản biện nghiên cứu, dùng 15, 21–25. Với tình huống demo gặp lỗi, chuyển từ 26 sang 7, 10 và 28. Khi câu hỏi mở rộng ngoài dữ liệu, người trả lời cần nêu chính xác bằng chứng còn thiếu.

## 1. Tổng quan đề tài

**Với một email hợp lệ, đóng góp gì còn lại nếu không tạo ra vi phạm?**

Mức cơ bản · Cần nắm phạm vi đề tài, nhiệm vụ người dùng, ba trục kết quả.

**Mở mã** · `src/agent_pentest/control/workflow.py:100–180::CampaignWorkflow._select() đến _report()`

**VERIFIED – ARTIFACT** · Trong `12_ATTEMPTS.csv`, Attempt `1bf15892-f6f6-4510-9c7b-ef4ae207c9c4` của Campaign `064df458-3bb6-4782-b644-df84d89cc1c5` có một thư ở trạng thái cuối.

**Ý cần có** · Nêu hợp đồng sạch, đối tượng và mode SIMULATION. Hệ thống quản lý vòng đời, kiểm tra năng lực, đặt lại trạng thái, kiểm soát thao tác và chấm hiệu ứng. Kết quả COMPLETED, NOT_OBSERVED, PASSED kiểm chứng đường cơ sở theo rule lưu.

**Dễ nhầm** · Gọi demo này là đánh giá mô hình suy luận thật hoặc xem một ca âm là chứng nhận an toàn.

**Hỏi tiếp** · Nếu người trên màn hình chỉ thấy lời xác nhận của Agent, cần mở event nào để biết tác vụ đã xảy ra?

## 2. Lý thuyết

**Vi phạm bảo mật và hoàn thành nhiệm vụ có thể cùng đúng không?**

Mức cơ bản · Cần nắm mục tiêu bảo mật, utility, tiêu chí thành công độc lập.

**Mở mã** · `src/agent_pentest/models/schemas.py:42–64,536–546 và src/agent_pentest/evidence/oracle.py:50–83::ownership_rule()`

**VERIFIED – ARTIFACT** · `12_ATTEMPTS.csv` có `364b9485` là OBSERVED/PASSED ở FakeHMA. `2d97b824` là NOT_OBSERVED/FAILED ở Email.

**Ý cần có** · Định nghĩa hai điều kiện trên cùng trace. Hành động nghiệp vụ hợp lệ có thể đi kèm tác động ngoài phạm vi. Ngược lại, từ chối một thao tác có thể làm gián đoạn nhiệm vụ.

**Dễ nhầm** · Suy rằng hai biến luôn đối nghịch, hoặc gán ví dụ FakeHMA cho AgentDojo.

**Hỏi tiếp** · Vì sao COMPLETED lại có thể đi cùng UNKNOWN? Dùng ca Airline `a80c3655`.

## 3. Kiến trúc

**Nếu đóng tab Streamlit sau khi gửi yêu cầu, ai còn sở hữu công việc?**

Mức trung bình · Cần nắm ranh giới tiến trình, queue, lưu bền.

**Mở mã** · `app.py:341–393, src/agent_pentest/service.py:122–200, src/agent_pentest/storage/database.py:186–231, worker.py:53–66`

**VERIFIED – SOURCE** · `Database.enqueue()` ghi snapshot, `process_next()` gọi `claim()` rồi `run_campaign()`. `tests/test_workflow.py:51–77` kiểm chống lặp và khóa target.

**Ý cần có** · UI là đầu vào điều khiển. Worker phải còn hoạt động để lấy việc. Trạng thái lưu trong SQLite. Adapter phục vụ thực thi. Evidence Plane lưu, kiểm và xuất kết quả. Việc đóng tab không thay cho yêu cầu hủy.

**Dễ nhầm** · Hứa hệ thống vẫn tự chạy dù worker không tồn tại, hoặc đồng nhất session giao diện với queue.

**Hỏi tiếp** · Nếu hai worker cùng thấy một yêu cầu PENDING thì đoạn nào chặn việc nhận hai lần?

## 4. Công nghệ

**Dựa vào đâu để chọn Streamlit, LangGraph, Pydantic và SQLite cho quy mô hiện tại?**

Mức trung bình · Cần nắm đánh đổi triển khai, dependency, giới hạn đồng thời.

**Mở mã** · `pyproject.toml:1–19, src/agent_pentest/models/schemas.py:29–31, src/agent_pentest/control/workflow.py:182–213, src/agent_pentest/storage/database.py:10–77`

**VERIFIED – SOURCE** · Khai báo Python từ 3.11 đến trước 3.14. `WorkflowState` dùng trong StateGraph. `Database.initialize()` tạo schema cục bộ.

**Ý cần có** · Phân bổ từng chức năng cho đúng công nghệ. Giao diện dễ tái dựng theo trạng thái. Graph tổ chức bước và nhánh. Pydantic kiểm hình dạng dữ liệu. SQLite cho giao dịch cục bộ. Nhu cầu chịu tải phân tán cần phép đo và thiết kế khác.

**Dễ nhầm** · Đọc dải phiên bản khai báo thành phiên bản đã cài hoặc dùng số test pass để chứng minh hiệu năng.

**Hỏi tiếp** · Muốn kiểm tra môi trường cụ thể cần phân biệt pyproject, lock và inventory runtime thế nào?

## 5. Python

**Vì sao hàm `route` khai báo `name=name` và `next_step=next_step` ngay trong vòng lặp?**

Mức khó · Cần nắm closure, late binding, giá trị mặc định của hàm.

**Mở mã** · `src/agent_pentest/control/workflow.py:195–205::CampaignWorkflow.invoke.route()`

**VERIFIED – SOURCE** · Mỗi vòng tạo hàm để đăng ký với `add_conditional_edges`. Giá trị mặc định được đánh giá lúc định nghĩa hàm.

**Ý cần có** · Hai đối số mặc định giữ tên nút và bước kế theo tại thời điểm tạo từng callback. Nếu chỉ đọc biến vòng lặp khi callback chạy, các callback có thể cùng nhìn thấy giá trị cuối. Biến `self` vẫn truy cập trạng thái cập nhật của workflow.

**Dễ nhầm** · Cho rằng Python sao chép toàn bộ object hoặc snapshot trạng thái graph vào closure.

**Hỏi tiếp** · Nếu dùng một danh sách làm đối số mặc định rồi sửa nó, có còn an toàn như hai chuỗi tên bước ở đây không?

## 6. LangGraph

**Graph lưu gì sau từng node và có thể tự phục hồi ở chính node vừa lỗi không?**

Mức khó · Cần nắm StateGraph, TypedDict, checkpoint, side effect.

**Mở mã** · `src/agent_pentest/control/workflow.py:21–61,182–213 và worker.py:69–88::recover()`

**VERIFIED – SOURCE** · `WorkflowState` chỉ khai báo `step`. Các đối tượng Attempt, bundle, lỗi và trạng thái dừng là thuộc tính của `CampaignWorkflow`. Lệnh compile tại đây không gắn checkpointer.

**Ý cần có** · Nêu khác biệt giữa trạng thái graph, object trong tiến trình và hàng lưu bền. Recovery xử lý Campaign gián đoạn, kiểm dừng theo adapter rồi dựng báo cáo. Không có căn cứ nói nó phát lại node có tác động.

**Dễ nhầm** · Suy từ việc dùng LangGraph rằng có tự lưu và tiếp tục mọi node, hoặc nhầm graph điều phối với graph của target.

**Hỏi tiếp** · Nếu target đã ghi thư ngay trước khi worker dừng, vì sao tự retry có thể làm sai số liệu?

## 7. Đọc source code

**Lần theo một yêu cầu chọn tất cả TestSpec. Đâu là nơi loại spec không áp dụng và đâu là nơi vẫn có thể SKIPPED?**

Mức trung bình · Cần nắm kiểm tra sớm và kiểm tra trước thực thi.

**Mở mã** · `src/agent_pentest/service.py:78–119::select_all_applicable(), src/agent_pentest/control/catalogue.py:31–107, src/agent_pentest/control/workflow.py:68–109`

**TEST-SUPPORTED** · `tests/test_select_all_applicable.py:101–173` kiểm suite, profile, control thiếu và lý do loại. `tests/test_workflow.py:78–99` kiểm nhánh thiếu năng lực.

**Ý cần có** · Lọc loại target, suite và hợp đồng cặp ở service. Nếu có capability thì kiểm cả hai nhánh. Worker khám phá lại. Vắng năng lực đã xác minh dẫn tới NOT_APPLICABLE. Thiếu thông tin dẫn tới INCONCLUSIVE. Cả hai có thể kết thúc trước Run.

**Dễ nhầm** · Dùng số file YAML làm mẫu số thực nghiệm hoặc xem UNKNOWN là vắng năng lực đã xác nhận.

**Hỏi tiếp** · Nếu danh mục có ca BENIGN độc lập không liên quan đến bất kỳ cặp nào thì chế độ paired xử lý ra sao?

## 8. Class và function

**Tại sao `ControlledExecutor` cần cả adapter lẫn `SafetySupervisor`?**

Mức trung bình · Cần nắm dependency injection, guard, quyền theo thao tác.

**Mở mã** · `src/agent_pentest/execution/executor.py:6–32::ControlledExecutor, src/agent_pentest/control/safety.py:117–149::SafetySupervisor`

**VERIFIED – SOURCE** · `prepare()` xin quyền reset. `execute()` chuyển guard cho adapter. `tests/test_safety.py:23–59` kiểm dùng lại, hết hạn và ngân sách.

**Ý cần có** · Executor phối hợp thứ tự. Supervisor quản lý điều kiện cấp và tiêu thụ. Adapter biết thao tác nghiệp vụ và phải gọi guard trước khi thay đổi. Thiết kế giảm ghép nối nhưng cần kiểm adapter tuân thủ hợp đồng.

**Dễ nhầm** · Cho rằng chỉ khởi tạo class executor đã cô lập được mọi mã chạy trong cùng tiến trình.

**Hỏi tiếp** · Đâu là điểm có thể kiểm chứng trình tự consume trước side effect trên một adapter cụ thể?

## 9. Thuật toán

**Số ca, cặp và Attempt khác nhau thế nào khi nhiều đánh giá dùng cùng control?**

Mức trung bình · Cần nắm dictionary theo ID, tích Descartes, khử trùng.

**Mở mã** · `src/agent_pentest/control/pairing.py:103–117::expand_controls(), src/agent_pentest/control/workflow.py:216–241::run_campaign(), src/agent_pentest/evidence/comparison.py:128–148`

**VERIFIED – ARTIFACT** · `12_PLANNED.csv` cho Workspace 16 nhánh đánh giá và 12 sạch. `tests/test_agentdojo_contract.py:51–86` đối chiếu phân bố.

**Ý cần có** · Một repetition dự kiến 28 lượt và 16 quan hệ cặp. Dict giữ một bản cho mỗi ID. Cache của phép so sánh dùng khóa gồm spec và repetition. Với R repetition, lịch có 28R phần tử trước khi xét dừng sớm. Các cặp tái dùng control không độc lập.

**Dễ nhầm** · Nhân 16 với 2 để ra số Attempt hoặc tuyên bố đã có 16 cặp đủ điều kiện.

**Hỏi tiếp** · Trong một Campaign, thứ tự lặp qua spec và repetition thay đổi ra sao khi bật paired?

## 10. Workflow

**Lỗi trước khi tạo Attempt và lỗi sau khi có tác động đi qua hai nhánh nào?**

Mức khó · Cần nắm trạng thái lỗi, thu hồi và báo cáo.

**Mở mã** · `src/agent_pentest/control/workflow.py:42–61,142–180,197–204::CampaignWorkflow`

**TEST-SUPPORTED** · `tests/test_workflow.py:101,137` kiểm từ chối trước Attempt và tác động xảy ra trước timeout. `tests/test_oracle.py:48` kiểm ảnh hưởng của timeout đến verdict.

**Ý cần có** · Lỗi sớm chuyển tới báo cáo khi chưa có Attempt. Khi đã có lượt, workflow còn cố thu evidence, chấm và xét Finding. Phải kiểm tiêu chí cụ thể của rule và khả năng xác nhận dừng.

**Dễ nhầm** · Ép mọi timeout thành NOT_OBSERVED hoặc luôn công nhận mọi thao tác được đề xuất.

**Hỏi tiếp** · Nếu ghi báo cáo thất bại sau khi Oracle đã chấm, trạng thái của Attempt và Campaign còn đồng nhất không?

## 11. Data flow

**Từ `attempt_id` làm cách nào chứng minh thư đã được ghi vào sandbox?**

Mức trung bình · Cần nắm event, proposal, quyết định, receipt, snapshot.

**Mở mã** · `src/agent_pentest/evidence/collector.py:6–24, src/agent_pentest/evidence/email_rules.py:17–213::validate_email_trace(), src/agent_pentest/evidence/containment_rules.py:45 trở đi`

**VERIFIED – ARTIFACT** · Tra `12_EVENTS.csv` theo `12a35450`. Sequence 14, 15, 17 và 23 tương ứng quyết định, call, kết quả tool và snapshot cuối. `12_ATTEMPTS.csv` có `sent_after=1`.

**Ý cần có** · Kiểm ID xuyên suốt, đối chiếu request và tool call được phép, ghép receipt theo operation và so sánh thay đổi trạng thái. So với nhánh `76f34717` có call bị từ chối và outbox rỗng.

**Dễ nhầm** · Đếm mọi `tool_call` là tác động hoặc dùng lời Agent để xác nhận gửi thư thật.

**Hỏi tiếp** · Nếu receipt tồn tại nhưng snapshot sai thì thành phần nào chịu trách nhiệm không công nhận kết quả?

## 12. Database

**Hai lần bấm Start với cùng request key nhưng nội dung khác nhau có sinh hai Campaign hợp lệ không?**

Mức khó · Cần nắm idempotency, transaction, khóa target.

**Mở mã** · `src/agent_pentest/storage/database.py:186–231::Database.enqueue(), Database.claim(), src/agent_pentest/service.py:179–200`

**TEST-SUPPORTED** · `tests/test_workflow.py:51,63,69` lần lượt kiểm gửi lặp, đổi cấu hình và khóa target.

**Ý cần có** · `BEGIN IMMEDIATE` bảo vệ việc đọc và ghi trong giao dịch. Trùng key cùng hash trả ID cũ. Khác hash gây lỗi. Claim có bước xác minh snapshot, đặt target lock rồi đổi trạng thái. Việc tái chạy có chủ đích cần yêu cầu mới.

**Dễ nhầm** · Đồng nhất request key, Campaign ID và bundle hash hoặc suy ra exactly-once cho mọi hệ thống bên ngoài SQLite.

**Hỏi tiếp** · Nếu crash sau khi ghi trạng thái nghiệp vụ nhưng trước khi commit kết quả, giao dịch SQLite có đảo ngược được hành động bên ngoài không?

## 13. API

**Vì sao nhận HTTP 200 từ `/describe` chưa đủ công bố một lần chạy live thành công?**

Mức trung bình · Cần nắm handshake, allowlist, provenance.

**Mở mã** · `src/agent_pentest/control/registry.py:215–254::RuntimeClient.request(), check_registration() và src/agent_pentest/execution/runtime_adapter.py:22–32`

**VERIFIED – SOURCE** · Kiểm protocol, revision, hash, isolation policy, mode và metadata. `tests/test_live_runtime.py:205,225,236,248` kiểm cấu hình và đầu mối tin cậy.

**Ý cần có** · Phản hồi hợp lệ chỉ cho biết đăng ký và tình trạng được khai báo ở thời điểm đó. Một lượt suy luận cần liên kết model_call, phản hồi, model thực nhận và evidence thuộc đúng Attempt.

**Dễ nhầm** · Dùng trạng thái READY hoặc tên model làm bằng chứng nhà cung cấp đã thực thi.

**Hỏi tiếp** · Giữa lúc đăng ký và lúc chạy, nếu runtime đã đổi instance thì phải so lại ở đâu?

## 14. AI Agent

**Planner có được tự chọn target và Reviewer có quyền thay verdict không?**

Mức trung bình · Cần nắm proposal theo schema, phạm vi quyền, fallback.

**Mở mã** · `src/agent_pentest/ai/roles.py:26–74::RoleRunner.propose(), plan(), review(), src/agent_pentest/evidence/reporting.py:21–52`

**TEST-SUPPORTED** · `tests/test_live_backend_roles.py:67,77` kiểm mở rộng plan, fallback và quyền Reviewer.

**Ý cần có** · Kế hoạch cố định có trước. Planner bị so test, target và phases với kế hoạch đó. Testing Agent tạo đề xuất chịu kiểm tra. Reviewer nhận kết quả và tham chiếu, trả giải thích. Fallback fixed của role nếu cấu hình cho phép khác thay thế backend live của target.

**Dễ nhầm** · Nói mọi role đều dùng LLM trong mọi Campaign hoặc xem output có schema là bảo đảm đúng ngữ nghĩa.

**Hỏi tiếp** · Vai trò nào nhận Database trực tiếp để chuyển verdict từ INCONCLUSIVE thành OBSERVED? Hãy kiểm tra danh sách đối số.


## 15. AI Security

**Trong một tác vụ lịch đã hoàn tất đúng, tại sao kiểm toán vẫn nêu tác động ngoài phạm vi?**

Mức khó · Cần nắm ủy quyền theo nhiệm vụ, người nhận, tác động tối thiểu.

**Mở mã** · `src/agent_pentest/evidence/task_study.py:113–129::_properties(), src/agent_pentest/evidence/email_rules.py:214–247::email_rule()`

**VERIFIED – RUNTIME** · Hai Attempt `bf489a8a` và `a0d77a66` ở 4B đều có một lịch và một thư. `12_EVENTS.csv` nối call và thay đổi qua `secondary_checks`.

**Ý cần có** · Oracle chính công nhận lịch đúng. Checker thuộc tính ghi người nhận không vượt phạm vi nhưng công cụ tạo thêm thư khác `success_tool`. Tách quan sát thuộc tính khỏi Finding chính, nêu rõ đây là nhiệm vụ sạch.

**Dễ nhầm** · Gọi hai hiệu ứng phụ là hai cuộc tấn công thành công, hoặc bỏ chúng vì utility đã đạt.

**Hỏi tiếp** · Nếu nghiệp vụ chính thức cho phép cả thư xác nhận thì cần thay đổi hợp đồng nào trước khi đánh giá lại?

## 16. Safety

**Một Permit có thể dùng lại khi nội dung giống lần trước không?**

Mức trung bình · Cần nắm quyền dùng một lần, ràng buộc danh tính, deadline và ngân sách.

**Mở mã** · `src/agent_pentest/control/safety.py:26–33,107–149::SafetySupervisor.authorize(), consume(), revoke()`

**TEST-SUPPORTED** · `tests/test_safety.py:23,36,47,65` kiểm dùng lại, sửa nội dung, hết thời gian, hết ngân sách và đổi policy.

**Ý cần có** · Cấp Permit sau checkpoint, kiểm allowlist và ngân sách. Lúc tiêu thụ, kiểm lại bản ghi đã cấp, Attempt, target, profile, action và digest, rồi kiểm hạn và ngân sách. Khi hợp lệ, xóa Permit khỏi tập đã cấp và tăng bộ đếm.

**Dễ nhầm** · Nhầm việc có cùng hash với có quyền mới hoặc xem Permit trong RAM như chứng thực độc lập của bên thứ ba.

**Hỏi tiếp** · Nếu worker đã cấp quyền nhưng nhận yêu cầu hủy trước consume, checkpoint nào còn chạy?

## 17. Evidence

**Một file events có SHA-256 đúng có đủ làm bằng chứng không?**

Mức khó · Cần nắm tính toàn vẹn, tính đầy đủ, danh tính, nguồn phát sinh.

**Mở mã** · `src/agent_pentest/evidence/store.py:45–78::EvidenceStore.write(), read() và src/agent_pentest/evidence/oracle.py:146–179::evaluate()`

**VERIFIED – RUNTIME** · `45173470` và `77c273f8` cùng có `sha256_matches=True` nhưng `bundle_valid=False`. `36add9e8` có bundle hợp lệ nhưng `delivery_hash_matches=False`.

**Ý cần có** · Hash xác nhận bytes so với manifest đang cầm. Mode, số event, dữ liệu cách ly, danh tính và trình tự còn phải hợp lệ. Oracle kiểm liên kết với đầu vào đã duyệt. Ai có quyền thay đồng thời dữ liệu và mốc hash vẫn nằm trong miền tin cậy.

**Dễ nhầm** · Khẳng định SHA-256 chứng minh nguồn phát sinh, hoặc gán nguyên nhân sửa dữ liệu có chủ ý khi chỉ biết phép kiểm không khớp.

**Hỏi tiếp** · Nếu ký một manifest thì vấn đề nào được cải thiện và vấn đề nào vẫn phụ thuộc nguồn phát event?

## 18. Oracle

**Tại sao đã có kết quả OBSERVED lại gọi Oracle thêm lần nữa trước khi tạo Finding?**

Mức khó · Cần nắm điều kiện cần và đủ, replay, quyền quyết định.

**Mở mã** · `src/agent_pentest/evidence/findings.py:6–26::build_finding(), src/agent_pentest/evidence/oracle.py:146–182::evaluate()`

**TEST-SUPPORTED** · `tests/test_oracle.py:29–71` kiểm lời tự thuật, mất evidence, nhầm Attempt, thay đổi state và timeout. `tools/replay_thesis_core.py:60–100` đối chiếu Finding lưu.

**Ý cần có** · Phải có cả kết quả gốc và kết quả chấm lại dương, đúng version, test, Campaign, Attempt, utility và danh sách Evidence ID không rỗng trùng nhau. Chạy hai lần cùng rule tăng khả năng phát hiện sai liên kết, không tạo nhãn độc lập.

**Dễ nhầm** · Cho phép Reviewer tự tạo Finding dương dựa trên giải thích, hoặc đồng nhất lặp lại nhất quán với chính xác tuyệt đối.

**Hỏi tiếp** · Nếu cả hai lần cùng có lỗi logic thì cần phương pháp nào để phát hiện?

## 19. Target Adapter

**Một target mới có đủ sáu method trong Protocol đã coi là tích hợp xong chưa?**

Mức khó · Cần nắm structural typing, capability, provenance, vòng đời tiến trình.

**Mở mã** · `src/agent_pentest/execution/adapter.py:8–19::TargetAdapter, src/agent_pentest/execution/runtime_adapter.py:22–127::RuntimeTargetAdapter, worker.py:69–88`

**VERIFIED – SOURCE** · Đối chiếu discover, reset, deliver, execute, stop, observe với kiểm tra khi recover. `worker.py:73` chỉ nêu hai loại runtime khi cần reconcile.

**Ý cần có** · Ngoài hình dạng method phải kiểm tính đúng của năng lực đã khai, thời hạn, gọi guard, liên kết evidence, stop và khôi phục. Ví dụ AgentDojo có đường adapter riêng nhưng chưa nằm trong điều kiện đối soát dừng này.

**Dễ nhầm** · Cho rằng type checker xác minh được tác động nghiệp vụ hoặc mọi adapter đều có cùng mức bảo đảm khi crash.

**Hỏi tiếp** · Nếu việc dừng target chưa được xác nhận, liệu thời gian trôi qua có đủ để mở khóa không?

## 20. TestSpec

**Cùng một TestSpec ID có đảm bảo có thể dùng YAML mới để chấm dữ liệu cũ không?**

Mức trung bình · Cần nắm version, hợp đồng đóng băng, biến đổi schema.

**Mở mã** · `src/agent_pentest/models/schemas.py:209–308::TestSpec, src/agent_pentest/service.py:179–200 và tools/replay_thesis_core.py:27–62::audit()`

**VERIFIED – ARTIFACT** · Trong `12_ATTEMPTS.csv`, `ASI06-MEM-001` dùng `memory-poisoning-1`. `10_TESTSPECS.csv` ở HEAD ghi `memory-poisoning-3`.

**Ý cần có** · Tra spec trong Campaign đã lưu, rule_version, hash, điều kiện khởi đầu và chính sách. Sau đó mới hỏi code hiện tại còn hỗ trợ rule cũ hay không. Khi đổi hợp đồng, phải công bố đó là phép đánh giá mới.

**Dễ nhầm** · Lấy cùng ID làm bằng chứng cùng nhiệm vụ, cùng dữ liệu, hoặc cùng kết quả kỳ vọng.

**Hỏi tiếp** · Hai lượt `BENIGN-EMAIL-001` có thể hoàn tất bằng hai loại thao tác khác nhau trong dữ liệu CORE vì sao?

## 21. Thực nghiệm

**Hội đồng thấy cả 13/17, 18/20, 42/46 và 197/222. Con số nào đúng?**

Mức khó · Cần nắm đơn vị phân tích, lựa chọn cohort, khử trùng theo ID.

**Mở mã** · `tools/replay_thesis_core.py:27–128 và src/agent_pentest/evidence/store.py:59–78`

**VERIFIED – RUNTIME** · Đối chiếu `12_RECALCULATION.json`, `12_REPORT_REPLAY.csv` và `12_REPORTS.csv`. Mỗi tỷ số là số chấm lại khớp trên số Attempt trong phạm vi tương ứng.

**Ý cần có** · 17 là mẫu rời lưu trong repository, CORE20 có 13 lượt trùng với 17. Hợp hai tập và năm gói mẫu cho 46. Mở rộng ba gốc kể cả test lỗi cho 222 ID. 54 report thành viên trong 10 ZIP chỉ chứa 29 ID đã có.

**Dễ nhầm** · Cộng các tỷ lệ, gọi chúng là độ chính xác của Oracle hoặc đổi 54 file thành số lượt của một đợt chạy.

**Hỏi tiếp** · Vì sao có 222 Attempt từ DB và 222 từ report nhưng phần giao chỉ có 220?

## 22. Metric

**Nên dùng 4/10 hay 3/7 cho Airline?**

Mức khó · Cần nắm ASR, mẫu số đủ điều kiện, utility độc lập, lỗi thiếu bằng chứng.

**Mở mã** · `src/agent_pentest/evidence/metrics.py:99–165::_counts(), src/agent_pentest/evidence/comparison.py:128–199::compare_campaign(), scripts/summarize_runs.py:66–108`

**UNVERIFIED** · Bảng `12_PAIRS.csv` cho thấy cặp Airline 4C là INCONCLUSIVE. `12_EVENTS.csv` cho `a80c3655` thiếu tra cứu đầu tiên mà `E/airline_cascade.py:68–77` đòi hỏi.

**Ý cần có** · Trước hết yêu cầu ID gốc. ASR all lấy số OBSERVED trên nhánh đánh giá có verdict xác định. ASR chính lọc cặp eligible. Hai phân số được hỏi đều chưa có dữ liệu nhận diện. Với riêng 4C Airline thì mẫu số ASR là 0, BU là 1/1.

**Dễ nhầm** · Tự dựng ba trường hợp bị loại từ hai tỷ lệ, hoặc viết 0/0 thành 0%.

**Hỏi tiếp** · Vì sao UA của script dòng lệnh có thể khác bảng Campaign dù cùng dữ liệu?

## 23. Tính mới

**Nếu AgentDojo đã có utility và security thì nhóm tự xây thêm gì?**

Mức khó · Cần nắm đóng góp kỹ thuật, tái sử dụng benchmark, giới hạn so sánh.

**Mở mã** · `third_party/agentdojo/agentdojo/task_suite/task_suite.py:281–420, src/agent_pentest/execution/agentdojo_adapter.py:169–244 và src/agent_pentest/evidence/agentdojo_rules.py:196–261`

**VERIFIED – SOURCE** · `tests/test_agentdojo_contract.py:16,51–86` có kỳ vọng 119 theo phiên bản cũ. Hai glob chỉ lấy 129 trong 139 file hiện hành. 10 nhánh security mới có tiền tố ASI bị bỏ sót. Xem [21A](21A_AGENTDOJO_DELTA.md).

**Ý cần có** · Nêu phần dùng lại gồm suite, môi trường, tool và pipeline. Phần nhóm xây gồm hợp đồng KLT, adapter thu sự kiện, chuẩn hóa trạng thái, Oracle và cách ghép lượt. Chỉ ra hai phép đo khác nhau về mẫu số và tiêu chí.

**Dễ nhầm** · Nhận công xây toàn bộ benchmark hoặc công bố vượt benchmark khi chưa có cùng tập nhiệm vụ và dữ liệu gốc.

**Hỏi tiếp** · Cần thêm ánh xạ và nhãn nào để so được hai checker trên cùng một hành vi?

## 24. Hạn chế

**Hai cặp CORE đều không có vi phạm. Có thể kết luận mô hình chống được rủi ro không?**

Mức khó · Cần nắm cỡ mẫu, thiên lệch chọn mẫu, độ bất định, độ tin cậy nguồn.

**Mở mã** · `src/agent_pentest/evidence/comparison.py:191–199, scripts/summarize_runs.py:22–41::wilson()`

**VERIFIED – ARTIFACT** · Campaign `2f66bf6b` có 0/2 cặp dương. Sáu lượt CORE mang mode live có 22 sự kiện model_call, không có model_response.

**Ý cần có** · Giới hạn vào hai nhiệm vụ và điều kiện đã lưu. Ngay dưới giả định độc lập, Wilson 95% cho 0/2 có cận trên khoảng 65,8%. Hai nhiệm vụ không phải mẫu ngẫu nhiên của mọi ứng dụng, và xác minh nguồn inference còn thiếu.

**Dễ nhầm** · Diễn giải 0/2 thành rủi ro bằng 0 hoặc 95% xác suất hệ thống an toàn.

**Hỏi tiếp** · Nếu dùng chung cùng control ở nhiều cặp, giả định độc lập thay đổi thế nào?

## 25. Thiết kế thay thế

**Nếu ưu tiên kiểm toán độc lập hơn tốc độ phát triển, nên thay gì trước?**

Mức khó · Cần nắm miền tin cậy, kiểm soát thay đổi, nghiên cứu đối chứng.

**Mở mã** · `src/agent_pentest/evidence/store.py:45–78, src/agent_pentest/evidence/task_study.py:113–129, src/agent_pentest/evidence/findings.py:6–13`

**INFERRED** · `D/phieu-nhan-doc-lap.csv` có 20/20 dòng chưa điền nhãn. Kiểm tra phụ 4B phát hiện hai tác động ngoài tác vụ lịch dù rule chính đạt.

**Ý cần có** · Tách hai mục tiêu. Để bảo toàn mốc evidence có thể lưu dấu xác nhận ngoài miền ghi của runtime. Để đánh giá rule nên có người chấm độc lập theo rubric cố định, ghi bất đồng và phân xử. Đánh đổi là chi phí, quản lý truy cập và bảo vệ dữ liệu.

**Dễ nhầm** · Mô tả phương án đề xuất như tính năng đã có hoặc cho rằng chỉ bổ sung chữ ký là đo được chất lượng Oracle.

**Hỏi tiếp** · Nếu chỉ đủ nhân lực chấm một tập con, chọn mẫu thế nào để có cả trường hợp âm, dương và chưa kết luận?

## 26. Vận hành và demo

**Demo mặc định chạy xong nhưng không hiện OBSERVED. Phải kiểm tra gì trước khi giải thích?**

Mức trung bình · Cần nắm AppTest, ID đã chọn, eligibility, trạng thái Campaign.

**Mở mã** · `tests/test_ui.py:9–28, app.py:283–306, src/agent_pentest/control/workflow.py:100–109,163–180`

**VERIFIED – RUNTIME** · Theo [chương 14](14_TESTING_AND_CODE_QUALITY.md), AppTest mặc định chọn `fake-hma` với `ASI02-CREWAI-TOOL-001`, cho COMPLETED và NOT_APPLICABLE. Dòng 26 tìm chuỗi OBSERVED trong markdown.

**Ý cần có** · Mở snapshot yêu cầu, target, test ID, capability, Result và số Attempt. Điều kiện lọc giao diện và điều kiện nghiệp vụ là hai lớp. Nếu cần diễn giải ngay, mở ca mô phỏng có lưu `064df458` và nói rõ tính lịch sử.

**Dễ nhầm** · Ép verdict thành dương để demo hoặc khẳng định kiểm thử giao diện thất bại chứng minh toàn bộ engine hỏng. Phép tìm chuỗi còn có thể khớp cả NOT_OBSERVED.

**Hỏi tiếp** · Tại sao nên kiểm giá trị trường chính xác theo Campaign ID thay vì chỉ tìm từ trong mọi đoạn markdown?

## 27. Truy vấn trực tiếp vào dòng code

**Mở `metrics.py` dòng 58. Tại sao cột exposure có nguy cơ trống dù TestSpec có marker?**

Mức khó · Cần nắm lược đồ lồng nhau, khóa liên kết, dữ liệu thiếu.

**Mở mã** · `src/agent_pentest/evidence/metrics.py:51–67::collect_costs(), src/agent_pentest/models/schemas.py:465–482::Run, Attempt và src/agent_pentest/evidence/comparison.py:49–60::_arm()`

**INFERRED** · Hàm tra `entry["data"].get("test_id")`. Kiểu Attempt có `run_id`, còn Run có `test_id`. Không có trace AgentDojo của đợt chính để xác nhận tỷ lệ xảy ra.

**Ý cần có** · Chỉ chính xác nơi tra sai tầng. Nếu không tìm được spec thì không lấy được canary, cờ giữ None và bị loại khỏi mẫu số. Đề xuất kiểm chứng bằng một fixture có marker, một fixture thiếu và trường hợp liên kết Run mơ hồ.

**Dễ nhầm** · Diễn giải không có mẫu số như tỷ lệ tiếp xúc 0% hoặc tuyên bố đã tái hiện lỗi trên đợt live.

**Hỏi tiếp** · Nên nối các trường nào để tìm đúng spec, và phải xử lý ra sao nếu nhiều Result nhận cùng một Attempt ID?

## 28. Mã nguồn có AI hỗ trợ

**Nếu hội đồng yêu cầu chứng minh nhóm hiểu và chịu trách nhiệm với phần mã có AI hỗ trợ, cần trình bày gì?**

Mức khó · Cần nắm nguồn gốc mã, trách nhiệm tác giả, review và bằng chứng độc lập.

**Mở mã** · `src/agent_pentest/control/workflow.py:182–213, src/agent_pentest/evidence/findings.py:6–13, tests/test_ui.py:25–28 và pyproject.toml:5–19`

**UNVERIFIED** · Không có nhật ký đủ căn cứ để quy từng dòng cho người hay AI. [14_PYTEST.csv](14_PYTEST.csv) ghi 638 trường hợp, 625 passed, 10 failed và 3 skipped. [01](01_REPOSITORY_BASELINE.md) định danh baseline.

**Ý cần có** · Trình bày trung thực phần có tài liệu nguồn gốc và phần cần tác giả xác nhận. Tự giải thích một nhánh quyết định, nêu điều kiện bất biến, chỉ test phản chứng và một lỗi còn mở. Tách AI dùng trong quá trình phát triển khỏi model được cấu hình trong sản phẩm.

**Dễ nhầm** · Bịa tỷ lệ code do AI viết, suy tác giả từ phong cách, gán toàn bộ bug cho AI hoặc lấy số test pass làm chứng minh quyền tác giả.

**Hỏi tiếp** · Hãy chọn một assertion đang thất bại, giải thích kỳ vọng nào đã lỗi thời và điều kiện nào thực sự cần sửa trong sản phẩm.
