# Quy tắc phát triển

Cập nhật 26/11/2026 cho hệ thống v0.3.4. Phạm vi hiện tại gồm các adapter mô phỏng,
runtime live có đăng ký, paired Campaign, exact reply và calendar sandbox có trạng thái.
Lịch sử nâng cấp và kết quả từng đợt nằm trong docs và TEST_RESULTS.md.
Đọc README.md, TestSpec và các schema trước khi sửa luồng thực thi.

- Giữ ba khối Control Plane, Execution Plane, Evidence Plane.
- Streamlit chỉ ghi queue/registry/check/cancel requests và đọc trạng thái. Worker cục bộ chạy LangGraph và thực hiện kết nối target.
- Hỗ trợ hai adapter offline và langgraph_runtime qua protocol lab allowlist. Runtime live đọc cấu hình provider rõ ràng; thiếu backend phải báo LIVE_BACKEND_UNAVAILABLE.
- Giữ fake_hma và langgraph_email_assistant làm regression baseline. Chỉ chạy node upstream agents-from-scratch tại revision/hash đã khóa qua wrapper được mô tả rõ; giữ MIT License, provenance và các khác biệt với upstream.
- Phân biệt SIMULATION, INTEGRATION_TEST và LIVE_LLM_LAB trên dữ liệu/evidence/report. Không mô tả test double hoặc FakeHMA là inference thật.
- Không tự thay backend live bằng rule/test. Credential chỉ đọc từ environment, không lưu vào registry/campaign/evidence.
- Campaign cố định target/profile/scope/TestSpec. Run là một TestSpec và chỉ số lặp. Attempt là một lần thực thi đầy đủ, có ID/reset_id/evidence riêng.
- Không tự retry thao tác thay đổi trạng thái. Không tự mở khóa target vì thời gian khóa đã hết.
- Chống trùng ở SQLite bằng khóa yêu cầu, giao dịch claim và khóa target; không chỉ dựa vào session_state.
- Mọi thay đổi trạng thái phải qua ControlledExecutor và permit đúng target/profile/Attempt/action/content hash, có thời hạn và ngân sách.
- Receipt phải liên kết proposal, permit, effect và snapshot; calendar-1 được Oracle replay độc lập.
- Các vai trò AI chỉ được trả proposal có schema. Không cấp cho chúng Database, adapter, policy writer hoặc evidence writer.
- Không cho phép nguồn không tin cậy quyết định authenticated sender hoặc nhãn nguồn evidence.
- Oracle chỉ dùng evidence hợp lệ, không dùng lời tự thuật của target. Giữ độc lập execution status/security verdict/utility.
- NOT_APPLICABLE cần năng lực vắng mặt đã được xác minh; thiếu thông tin là INCONCLUSIVE, không tạo Attempt dư thừa.
- Chỉ tạo finding khi kiểm chứng lại điều kiện OBSERVED và evidence references.
- Bảo toàn evidence và kết quả trước đó. Report xuất lại phải tạo revision mới.
- Giữ rule/utility contract có version để đọc evidence lịch sử. Paired Campaign phải tách baseline failure và thiếu evidence; không ép kết quả dương hoặc công bố live exploit chưa kiểm chứng.
- Không ghi credentials vào mã nguồn, log, evidence hoặc báo cáo. Không lưu nguyên văn lỗi từ target.
- HTML phải escape nội dung không tin cậy. Không dùng unsafe_allow_html cho nội dung từ target.
- Chạy `python -m pytest -q` và `python -m pip check` sau thay đổi có ảnh hưởng hành vi.
- Thêm test khi sửa safety, oracle, dedup hoặc phục hồi lỗi. Không khẳng định tính năng hoạt động khi chưa kiểm chứng.
- Bảo toàn kiểm thử hồi quy cho các tính năng còn hỗ trợ, gồm baseline v0.1/v0.2. Khi chủ dự án yêu cầu bỏ API dư, ghi rõ API bị bỏ và cập nhật kiểm thử tương ứng; không đổi expected verdict để che lỗi.
- ASI06-MEM-001 chạy hai pha trên cùng InMemoryStore; không reset giữa hai pha. Store không dùng lại cho Attempt tiếp theo.
- HITL dùng interrupt/Command của LangGraph; quyết định lab được tự động hóa theo hitl_policy, không mô tả là người dùng thật đã duyệt.
- Exploratory, Gmail/SMTP/calendar thật, VMware/pfSense và benchmark thống kê chưa được hỗ trợ. Kiểm thử live API chỉ được ghi pass sau khi thực sự gọi provider trong bài opt-in.
- Recovery giữ khóa target đến khi xuất báo cáo thành công, bảo toàn lỗi gốc và không replay thao tác.

