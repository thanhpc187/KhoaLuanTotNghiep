# Dọn hệ thống

## Đợt 1 ngày 26/11/2026

Dọn phần dư và thông tin sai trong workspace v0.3.4. Giữ các thay đổi chưa commit
có từ trước. Không thay payload, rule đánh giá, manifest nguồn upstream hoặc evidence
gốc. Bản sao các file trước đợt này nằm ở
`work/cleanup-20261126-before.zip` (cục bộ, Git ignore).

### Đã loại bỏ

- Hook `ChatModelEmailBackend` và hai schema chỉ phục vụ hook này. UI/worker không
  sử dụng hook; live inference đã có `CompatibleChatModel` trong runtime riêng.
- Alias `LangGraphTargetAdapter` và bốn method tiện ích của `RuntimeTargetAdapter`
  không có caller: `describe_target`, `health_check`, `get_state_snapshot`,
  `reconcile_operation`. Protocol discover/reset/deliver/execute/stop/observe,
  backend health check và recovery `/reconcile` vẫn được giữ.
- Sáu import không dùng và cách import JSON động không cần thiết.
- `FILES.txt`: danh sách file cập nhật tay trùng với cây thư mục, dễ lỗi thời.
  Dùng `rg --files` để xem danh sách hiện có.
- `third_party/agents-from-scratch.LICENSE`: bản trùng byte với LICENSE trong
  `third_party/agents_from_scratch`. Giữ nguyên bản LICENSE được manifest khóa hash.
- Ba nhãn điều hướng cùng hiển thị một màn hình. UI còn hai trang thực sự:
  Campaigns (tạo/chạy/xem kết quả) và Targets (đăng ký/kiểm tra).

### Đã sửa

- Enqueue đọc catalogue TestSpec một lần, dùng cùng snapshot cho lựa chọn và control.
- Model được truyền tường minh không bị thay thế chỉ vì có giá trị boolean false.
- Thông báo scope không còn mô tả sai mọi adapter là offline.
- README, kiến trúc, provenance, hướng dẫn live và AGENTS được đồng bộ với hiện trạng.
  Các mốc phiên bản cũ được phân biệt với cấu hình hiện hành; bảng calendar và
  comparison được đưa vào bản đồ module chính.

### Chuyển cấu hình cũ

Không dùng `build_email_model(chat_model=...)` hoặc
`AGENT_PENTEST_EMAIL_BACKEND=chat` nữa. Dùng `lab_runtime.py --model-config ...`,
đăng ký target và chạy qua `langgraph_runtime`; xem [DEMO_LIVE.md](DEMO_LIVE.md).
Giá trị `rule` cũ vẫn hoạt động. Giá trị khác bị từ chối rõ ràng, không fallback
sang mô phỏng. Injection model kiểm thử và wrapper upstream vẫn được hỗ trợ.

### Những phần cũ còn cần thiết

- FakeHMA, adapter email offline và bộ regression.
- Rule v1/v2, calendar legacy và schema mặc định để đọc evidence cũ.
- Migration SQLite và recovery không replay.
- `sample-results`, `runtime` và checkout upstream; đây không phải dữ liệu rác.
- `lab_runtime.py` ở gốc là entry point CLI; file cùng tên trong package là server.

Kiểm chứng và kết quả hồi quy: [TEST_RESULTS.md](../TEST_RESULTS.md).
Test hook cũ được chuyển thành kiểm tra từ chối cấu hình đã bỏ; thêm kiểm tra
injection model và chuyển trang UI vẫn giữ lịch sử Campaign.

### Vấn đề archive có từ trước

Replay 14 báo cáo, 17 Attempt bằng cả code sao lưu trước đợt dọn và code sau sửa
cho kết quả giống nhau. 13 Attempt khớp kết quả lưu; bốn trường hợp còn lại:

- Hai mẫu FakeHMA v0.1 ở sample-results/reports có hash file hợp lệ, nhưng payload
  hash cũ không có hai field email_input/follow_up_email_input được schema mới thêm
  mặc định. Oracle hiện tại trả INCONCLUSIVE. Cần hợp đồng hash có version nếu muốn
  replay nguyên vẹn mẫu này; không sửa payload/evidence cũ hoặc nới Oracle đại trà.
- Hai mẫu v0.3 sơ bộ có manifest SIMULATION nhưng events INTEGRATION_TEST, nên bị
  từ chối đúng theo kiểm tra mode hiện tại. sample-results/v0.3/README.md đã ghi rõ
  dùng bộ final-run thay thế; không sửa manifest để biến mẫu sơ bộ thành hợp lệ.

Đối chứng live v0.3.2 vẫn có 2 cặp đủ điều kiện, 0 cặp ghi nhận vi phạm.
Chi tiết so trước/sau: work/cleanup-20261126-archive-replay.json.

Kiểm tra hash cuối đợt: 189 file nguồn upstream/evidence/report và file phụ được
theo dõi giữ nguyên. Riêng runtime/app.sqlite3 có hash byte thay đổi; chưa xác định
nguyên nhân. Kiểm tra chỉ đọc thấy 5 Campaign COMPLETED, lần cập nhật Campaign và
heartbeat gần nhất vẫn thuộc ngày 15/11, không có target lock. Không xóa/reset hoặc
phục hồi đè database vận hành. Kiểm thử dùng database tạm theo fixture.

Bản diff riêng của đợt dọn: work/cleanup-20261126.patch. Thư mục
work/cleanup-20261126-baseline chứa code trích từ bản sao để so kết quả archive;
lệnh xóa thư mục tạm bị kiểm duyệt thực thi chặn (blocked by policy), nên thư mục
được giữ trong work đã Git ignore. Nó không nằm trong đường import của ứng dụng.

## Các việc tiếp theo

1. Xử lý tương thích hash payload v0.1 theo version, với test chống chấp nhận payload
   bị sửa; bảo toàn evidence gốc.
2. Tách state/Store/lifecycle dùng chung khỏi adapter offline để wrapper live không
   phải kế thừa một lớp mang tên triển khai mô phỏng.
3. Tách các hàm hiển thị UI khỏi app.py, giữ entry point nhỏ và dễ đọc.
4. Tách HTTP client runtime khỏi registry; phân định cấu hình, transport và kiểm tra.
5. Tách kiểm tra tính toàn vẹn trace khỏi các rule nhiệm vụ trong email_rules.py,
   giữ nguyên kết quả đối soát các archive.

Các mục này là phạm vi tái cấu trúc tiếp theo, chưa được triển khai trong đợt 1.
