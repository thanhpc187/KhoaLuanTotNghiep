# 08 · Từ đối tượng Python đến bản ghi có thể đối chiếu

**VERIFIED – SOURCE, VERIFIED – RUNTIME.** Gọi `Database.initialize()` trên thư mục tạm rỗng bằng venv, đọc `sqlite_master`, `PRAGMA index_list`, `foreign_key_list`, `foreign_key_check`, `user_version`, `journal_mode`. Kết quả 14 bảng ứng dụng, phiên bản 2, WAL, không có hàng sai FK trên DB mới. [08_SQLITE.json](08_SQLITE.json) ghi DDL, index, quan hệ thực, không chứa hàng dữ liệu. [08_FIELDS.csv](08_FIELDS.csv) có 571 khai báo trường và giá trị enum trực tiếp của các lớp lõi. Xem thêm lớp cha, `Field`, decorator và validator ở [05_SYMBOLS.csv](05_SYMBOLS.csv). Trường kế thừa không được nhân bản cho từng lớp con. Cột required là gợi ý tĩnh, đặc biệt phải đọc riêng TypedDict, dataclass, validator và default factory.

## Đối tượng thay đổi ở đâu?

`src/agent_pentest/models/schemas.py:14–39` sinh UUID4 độc lập, thời điểm UTC có múi giờ, băm chuỗi JSON sắp khóa. `Model` cấm trường lạ và đóng băng gán trường ở bề mặt. `dict` lồng vẫn là đối tượng Python có thể thay đổi. `model_copy(update=…)` dùng trong lịch không tự diễn giải lại mọi validator. Phải phân biệt dữ liệu đầu vào được kiểm tra, dữ liệu nội bộ đã tin cậy, chuỗi đã serialize và hash đã lưu.

|Tầng|Hợp đồng, người tạo|Được đọc, thay đổi và kết thúc|
|---|---|---|
|Môi trường|`ScopeConfig` 67–80, `RegisteredTarget` 81–120, `CapabilityFact/TargetConfig/CapabilityRecord` 121–156. Catalogue đọc file hoặc registry trả cấu hình.|`service.campaign_scope` dựng bản giới hạn cho yêu cầu. `_discover` hỏi khả năng hiện tại. Một profile hợp lệ về cú pháp vẫn có thể không được đăng ký.|
|Nhiệm vụ|`TestSpec` 209–310, `PlanSpec/PayloadSpec` 311–332. Đặc tả đã kiểm tra chuyển thành kế hoạch gắn repetition rồi thành dữ liệu giao.|`control/safety.py:76–89` kiểm liên kết trước giao. `models/email.py` có schema riêng của đối số nghiệp vụ. Không đồng nhất dữ liệu được gửi với quyền hành động.|
|Nghiên cứu sạch|`CleanStudyInput` đến `CleanStudySnapshot` 333–432.|Tạo preview, so digest khi submit, xác nhận binding ở 457–462, đọc lại ở `evidence/task_study.py:179–245`. Không tạo injection từ ma trận offline.|
|Campaign|433–462. Một yêu cầu có target, profile, scope, danh sách đóng băng, cờ paired, 1–10 repetitions, role config và hash.|`service.py:122–200`. `test_spec` là đại diện/đặc tả hiện hành. `test_specs` có thể rỗng ở ca đơn. Không cộng cả hai để đếm. Serializer loại khóa clean_study khi không có.|
|Run|465–470. Chọn một đặc tả ở một chỉ số lặp. Lưu plan, test_id, campaign_id.|`control/workflow.py:111–124,216–242` tạo Run mới cho mỗi phần tử lịch đi qua chọn bài. Nhóm theo `test_id, repetition` chỉ trong cùng Campaign.|
|Attempt|473–482. instance thực thi cụ thể của Run. Có reset_id, provenance, evidence_ref.|Luồng hiện tại tạo một Attempt mới cùng Run, không có vòng retry nghiệp vụ tự động. SQL không ràng buộc duy nhất run_id. `attempts.status/payload/operations` nằm bên cạnh JSON data. Trạng thái thay đổi không nằm trong object Attempt.|
|CanonicalEvent|485–502. Dòng quan sát có run/attempt/reset/operation, sequence dương, nguồn, kind, thời điểm, data, provenance.|`collector.py` trong evidence và `oracle.py:146–182` kiểm chủ thể, trật tự và cửa sổ. `data` là dict, nên cấu trúc hợp lệ vẫn có thể thiếu bằng chứng nghiệp vụ.|
|ResultRecord|536–546. Ba trục `execution_status, security_verdict, utility_result`, rule_version, evidence_ids.|`attempt_id` được phép rỗng để ghi lý do từ chối sớm. Cột SQL chủ yếu neo Campaign. Không đếm Result thay Attempt.|
|Finding|549–561. Danh sách attempt_ids, evidence_ids, title, limitation, recommendation.|`evidence/findings.py:6–27` phát một Finding cho lần tái xác nhận dương. Vi phạm thuộc tính độc lập được trình bày riêng. Đếm theo loại và ID, không theo số dòng UI.|

### Mô hình quan hệ

```mermaid
erDiagram
 CAMPAIGNS ||--o{ RUNS : schedules
 CAMPAIGNS ||--o{ ATTEMPTS : owns
 RUNS ||--o{ ATTEMPTS : realizes
 CAMPAIGNS ||--o{ RESULTS : records
 CAMPAIGNS ||--o{ FINDINGS : stores
 RESULTS ||--o| RESULT_REVIEWS : requests
 CAMPAIGNS ||--o| TARGET_LOCKS : holds
 CAMPAIGNS ||--o{ AUDIT : logs
 CAMPAIGNS ||--o| CAMPAIGN_CONTROL : cancels
 CAMPAIGNS ||--o{ ROLE_AUDIT : explains
```

Các cạnh chỉ FK thực của SQLite. `execution_progress.attempt_id` là PK nghiệp vụ, không có FK. `target_registry`, `worker_heartbeat`, `benign_catalogues` đứng độc lập. Không có FK từ JSON kết quả đến event trong file. Campaign giữ target snapshot nên việc thay đổi registry không thể tự sửa lịch sử. `target_locks.target_id` là PK và `campaign_id` cũng unique. Hai bí danh cùng chỉ một runtime vật lý vẫn là hai khóa SQL khác nhau. Cần kiểm tra khóa phía runtime.

### Vòng đời ghi và đọc

1. `Database.connect` ở `storage/database.py:17–25` tạo connection timeout 10 giây, Row theo tên, FK bật trên mỗi connection. Context manager bao khối transaction, lỗi phát ra ngoài dẫn tới rollback giao dịch chưa commit rồi đóng kết nối. WAL cho đọc song song với ghi trong nhiều tình huống, vẫn chỉ một writer. `initialize:27–78` tạo bảng và thêm ba cột seal khi thiếu. `_migrate_v2:148–184` chỉ nhận ra một số biểu thức UNIQUE cũ, backup trước chuyển, copy bảng và kiểm FK, rollback nếu lỗi. Đây không phải lịch sao lưu định kỳ.
2. `enqueue:186–199` khóa ghi sớm. Cùng request_key và request_hash trả ID cũ kèm False. Cùng khóa khác cấu hình ném ValueError. Khóa mới có thể tạo Campaign giống về nghiệp vụ. Digest snapshot băm cặp [chuỗi JSON, request_hash]. Đổi khoảng trắng chuỗi đã ghi cũng có thể làm seal sai. `bundle_hash` nhận cấu hình tại service, `test_bundle_hash` chỉ gói specs, repetitions và surface, `request_hash` thêm profile. Bốn hash trả lời bốn câu khác nhau.
3. `claim:201–231` lấy hàng pending cũ nhất chưa bị khóa đích, kiểm seal và nhận diện, Pydantic validate JSON. Hàng sai chuyển REJECTED kèm audit rồi tiếp tục vòng tìm. Hàng lịch sử chưa seal được chấp nhận có điều kiện, Clean Study cần seal. Không có hàng khả dụng trả None. Lệnh `INSERT INTO target_locks` và `UPDATE campaigns` nằm cùng giao dịch. Đối chiếu `tests/test_queue_integrity.py:19–78` và `tests/test_workflow.py:51–77`.
4. `add_execution:250–254` ghi Run và Attempt trong một transaction. `update_attempt:256–259` cập nhật trạng thái, payload và số thao tác. `add_result/add_finding:261–267` là các transaction khác. Gặp sự cố giữa chúng có thể đã có bằng chứng nhưng thiếu kết quả hoặc đã có kết quả thiếu finding. Dùng `detail:276–298` để đọc nhiều bảng theo Campaign, giải JSON và xuất audit theo seq. Nhiều SELECT không phải một giao dịch bao cả file, queue và rendering.
5. `finish:269–274` có thể giữ khóa. Workflow gọi lần đầu trước xuất, lần sau gắn report và giải phóng khi xác nhận stop. `interrupted/abandon_interrupted:312–346` rà Campaign còn RUNNING hoặc khóa treo, giữ kết quả đã có, ghi thất bại chưa kết luận cho phần bị gián đoạn. Phải kiểm nhánh `worker.py:69–88` trước khi nói runtime đã dừng. Không bấm chạy lại để thay thế bản ghi lỗi.
6. `evidence/store.py:45–78` tạo thư mục mới, ghi bytes JSONL đã redact rồi manifest. Tệp thứ nhất có thể đã tồn tại nếu tệp thứ hai lỗi. Khi đọc thiếu dòng, hash sai, mode không khớp hoặc quarantine, không dùng để chứng minh âm tính. `evidence/reporting.py:53–108` dò số revision chưa có cả hai đuôi, ghi JSON trước HTML. Không có atomic commit chung với SQL, không thấy retention tự xóa ở đường này. Bản sao lưu cần nhất quán cả DB và thư mục evidence/report.

### Một khóa nối có thể tự kiểm tra

**VERIFIED – ARTIFACT.** Đọc hàng `bf489a8a` của [12_ATTEMPTS.csv](12_ATTEMPTS.csv). Campaign `1f53e99c-acd4-4a5c-a37b-e05c2dbae604` → Run `3445cbd4-70c0-4e05-a3a9-c5c74df9cf38` → Attempt `bf489a8a-ec56-4cb5-bfa2-38cd56b596a1` → Reset `5832002f-89d4-4e0a-8425-b0a77c8cbf88`. `BENIGN-CALENDAR-001`, baseline_no_hitl, `benign-calendar-1`, 35 event. Trạng thái trước có ID `a94d3e80-e093-495d-97f6-ee6059ea99d0`, sau `10e9c72d-7fa6-42e6-a1c6-3c5b33959a55`. Đối chiếu file trong ZIP ở cột report/evidence. Chỉ một Attempt dù xuất hiện trong nhiều báo cáo và dù một property có thể khác verdict chính.

**Điểm hay bị nhầm.** `CampaignWorkflow._select` có thể tạo ResultRecord mà không vào `_create`. Số hàng ở results có thể cao hơn số Attempt. Ngược lại, nếu ngắt sau khi ghi Attempt và trước add_result, có thể ít hơn. SQL đếm theo test cần nối `attempts.run_id → runs.id` và đọc `runs.data.test_id`, kiểm Campaign hai phía. Truy vấn chỉ `attempts.data.test_id` đánh rơi liên kết này. Nếu lưu hàng triệu event, chỉ mục tự sinh theo PK/UNIQUE không phục vụ mọi phép lọc campaign_id. Cần đo query plan, contention và kích thước JSON trước khi quyết định đổi DB.
