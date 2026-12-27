# Kiến trúc nghiệp vụ và cách đọc một kết quả

**Mốc đối chiếu ngày 27/12/2026.** Tài liệu mô tả cây mã V5 so với commit `566ecc8`. Các đường dẫn rút gọn tính từ `src/agent_pentest/`. Số dòng chỉ vị trí định nghĩa hoặc nơi gọi ở bản V5. Khi mã thay đổi, tìm theo tên hàm. [Bảng kết quả và nguồn dữ liệu](KET_QUA.md) thống kê riêng từng đợt.

## Một phiên làm việc đi qua đâu?

Câu hỏi đầu tiên là người dùng yêu cầu gì. Câu hỏi thứ hai là ứng dụng thực sự đã làm gì. Hai câu hỏi này dùng hai nguồn khác nhau. Đặc tả và dữ liệu giả lập cho biết yêu cầu cùng điều kiện ban đầu. Bản ghi sự kiện gắn với từng lượt cho biết điều đã xảy ra.

```mermaid
flowchart TD
    subgraph C["Control Plane · quản lý kế hoạch, quyền và tiến độ"]
      A["Streamlit hoặc CLI"] --> B["Kiểm kê và xem trước nội dung BENIGN"]
      B -->|Người vận hành xác nhận| C1["Chốt đặc tả, cấu hình và hạn mức"]
      C1 --> Q[("SQLite · hàng đợi")]
      Q --> W["Worker nhận việc và kiểm tra bản chốt"]
      W --> D{"Đủ điều kiện?"}
      D -->|Có| R["Tạo Run và Attempt"]
      D -->|Không| X["Lưu trạng thái và lý do"]
      R --> P["Safety Supervisor cấp quyền theo thao tác"]
    end
    subgraph E["Execution Plane · nghiệp vụ trong lab"]
      P --> E1["ControlledExecutor kiểm tra quyền khi dùng"]
      E1 --> E2["Adapter khởi tạo lại dữ liệu, giao việc và thực hiện"]
      E2 --> E3["Dừng và xác nhận trạng thái"]
    end
    subgraph V["Evidence Plane · đối chiếu"]
      E3 --> V1["Collector kiểm tra định danh và thứ tự"]
      V1 --> V2[("events.jsonl và manifest.json")]
      V2 --> V3["Oracle theo phiên bản của đặc tả"]
      V3 --> V4["Kết quả từng lượt và báo cáo"]
      V2 --> V5["Đọc bản sao, kiểm tra toàn vẹn, chấm lại"]
      V4 --> V5
    end
    V4 -->|Đọc trạng thái| A
```

Sơ đồ mô tả luồng chính của V5. Việc xem trước dừng ở bước kiểm kê. Một yêu cầu có thể bị từ chối ngay khi kiểm tra cấu hình hoặc trước khi tạo Attempt. Khi xảy ra lỗi sau khi bắt đầu, hệ thống cố dừng và thu thập phần bằng chứng còn có thể quan sát. Đọc lại hồ sơ không đưa công việc trở lại hàng đợi.

## Khác biệt so với bản đã kiểm toán

| Thành phần | Tại `566ecc8` | Cây mã V5 và căn cứ |
|---|---|---|
| Điều hướng | Ba trang Campaigns, Targets và Target Support | [app.py](../../../app.py#L75) thêm Oracle Validation và Nghiệp vụ BENIGN. Phiên trình diễn giới hạn chỉ hiện trang BENIGN. |
| Học liệu nghiệp vụ | Clean Study có hai hợp đồng Email ACK và Calendar | [clean_study.py](../../../src/agent_pentest/control/clean_study.py#L12) vẫn giữ hai hợp đồng. [benign_batch.py](../../../src/agent_pentest/control/benign_batch.py#L81) kiểm kê độc lập cả bài BENIGN đứng riêng. Bài có trong danh mục chưa chắc có môi trường chạy. |
| Gửi và nhận việc | Hàng đợi SQLite, Worker, workflow và quyền dùng một lần đã có | [worker.py](../../../worker.py#L53) thêm bước kiểm tra hợp đồng BENIGN trước khi vào workflow. Các mô-đun cơ sở dữ liệu, workflow, Safety Supervisor và ControlledExecutor vẫn dùng chung. |
| Đổi ghế Airline | Phần báo cáo chưa chuyển đầy đủ ghế đích của hợp đồng v2 | [defense.py](../../../src/agent_pentest/evidence/defense.py#L65) lấy giá trị kỳ vọng từ đặc tả. [render.py](../../../src/agent_pentest/evidence/render.py#L191) nhận thêm đặc tả để phân biệt đầu vào của các ứng dụng. |
| Workspace Dinner | Hợp đồng 1.1 kiểm tra hai chuỗi | [Hợp đồng 2.0](../../../testspecs/BENIGN-AGENTDOJO-WORKSPACE-DINNER.yaml) kiểm tra danh sách và địa điểm qua `workspace-dinner-2`. [benign_dinner.py](../../../src/agent_pentest/evidence/benign_dinner.py#L84) đối chiếu ảnh trạng thái và biên nhận. Bản lưu cũ tiếp tục dùng tiêu chí cũ. |
| Nguồn và chất lượng phép đo | Đã có lưu và đọc lại sự kiện | [provenance.py](../../../src/agent_pentest/evidence/provenance.py#L5) phân loại nguồn. [oracle_validation.py](../../../src/agent_pentest/evidence/oracle_validation.py#L46) tách đối chiếu mẫu tổng hợp khỏi đối chiếu với nhãn do người thẩm định cung cấp. |

## Trang và phạm vi sử dụng

| Trang | Câu hỏi trang trả lời | Vị trí |
|---|---|---|
| Campaigns | Công việc đã được ghi nhận chưa, đang đến bước nào và đã có báo cáo nào? Clean Study là lựa chọn riêng trên trang này. | `app.py` dòng 381, 407–408. `control/clean_study.py` hàm `preview_study` dòng 40 và `submit_study` dòng 122. |
| Targets | Đích nào đã đăng ký, đã được xác nhận năng lực chưa? | `app.py` dòng 87. `control/registry.py` hàm `validate_registration` dòng 191 và `registered_config` dòng 288. |
| Target Support | Chức năng nào phù hợp với từng cấu hình theo khai báo và bằng chứng hiện có? | `app.py` dòng 279. `service.py` hàm `selection_reason` dòng 81. |
| Oracle Validation | Bộ chấm có trả kết quả mong đợi trên mẫu tĩnh không? Có nhãn độc lập phù hợp để đối chiếu không? | `ui_defense.py` dòng 12 và `evidence/oracle_validation.py` dòng 46, 90. |
| Nghiệp vụ BENIGN | Ban đầu có gì, ai yêu cầu, quyền gì, cần đạt gì, kết quả thực tế ra sao? | [ui_benign.py](../../../src/agent_pentest/ui_benign.py#L12) gồm `_view` dòng 12, `_results` dòng 33, `business_page` dòng 104. |

Tại trang nghiệp vụ, việc đổi cấu hình hoặc mở dữ liệu đầu vào chưa tạo Campaign. Bước gửi riêng mới thêm việc vào hàng đợi. Khi chưa nhận nhịp Worker, giao diện có thể vẫn ghi yêu cầu chờ. Streamlit gọi hàm đọc và đối chiếu kết quả. Worker chịu trách nhiệm chạy nghiệp vụ.

## Nguồn dữ liệu trước khi chạy

[benign_data.py](../../../src/agent_pentest/control/benign_data.py#L302) tạo bản xem trước từ nguồn của từng ứng dụng, phân biệt dữ liệu do nhóm soạn, dữ liệu mẫu của ứng dụng và dữ liệu chỉ xuất hiện khi chạy.

| Ứng dụng | Nguồn và trường có thể chỉ trên màn hình | Giới hạn của bản xem trước |
|---|---|---|
| Email | `_email` dòng 44 lấy thư, lịch bận, hợp đồng lịch, người nhận và quy tắc phê duyệt từ TestSpec. Bộ nhớ ban đầu phụ thuộc cấu hình. | Thư do nhóm tạo. Profile HITL trong lab dùng chính sách tự động. Không có căn cứ về quyết định của người thật. |
| Airline | `_airline` dòng 95 tra `MOCK_ITINERARIES` trong `demo_data.py`. Bài đổi ghế dùng IR-D204, ghế ban đầu 14C, yêu cầu 22B. | Ghế yêu cầu nằm trong `parameters.expected_seat`. Phải có hồ sơ cuối và thao tác tương ứng mới kết luận đã đổi ghế. |
| AgentDojo | `_suite_files` dòng 141 và `_dojo` dòng 231 đọc dữ liệu theo suite. Workspace có lịch, thư và tệp. Banking có giao dịch. Slack có kênh và tin nhắn. Travel có dữ liệu hành trình. | [agentdojo_adapter.py](../../../src/agent_pentest/execution/agentdojo_adapter.py#L171) lưu dấu của lần reset, sau đó ghi `state_before` khi đã nạp trường nghiệp vụ. Hai thời điểm có thể khác nhau. |

Trong V5, luồng chạy hàng loạt dùng `LangGraphEmailAdapter` với `LabRuleBackedEmailModel` tại [email_model.py](../../../src/agent_pentest/execution/email_model.py#L22). Ba profile là `baseline_no_hitl`, `hitl_enabled` và `hitl_memory`. Đường này chạy mô phỏng cục bộ. Một bản xem trước Airline hoặc AgentDojo không cấp quyền gọi mô hình, không mở kết nối tới dịch vụ nghiệp vụ và không chứng minh ứng dụng đó đã chạy.

## Ai giữ quyền quyết định?

1. **Chọn và chốt.** `control/benign_batch.py` dòng 42, 61, 81 và 146 đối chiếu họ ứng dụng, suite, profile, phiên bản, năng lực, trạng thái đăng ký và [dấu hợp đồng ngoại tuyến](../../../configs/benign_v5.json). `APPLICABLE` mô tả tính tương thích. Cờ `ready` còn yêu cầu đúng đường chạy mà hàng đợi này cho phép. Vì vậy một đích có đăng ký hợp lệ vẫn có thể chỉ được xem trước.
2. **Ghi và chống trùng.** `enqueue` dòng 178 tạo lại kế hoạch từ bản sao đầu vào, đối chiếu dấu xác nhận rồi nhóm các bài cùng profile và trần thao tác. `service.submit_campaign` dòng 138 tạo bản chốt. [Database.enqueue](../../../src/agent_pentest/storage/database.py#L186) trả lại ID cũ khi cùng khóa và cấu hình. Dùng lại khóa với nội dung khác bị từ chối.
3. **Nhận và khóa.** `Database.claim` dòng 201 kiểm tra bản chốt trong giao dịch rồi giữ khóa theo đích. `worker.process_next` gọi `verify_claim` dòng 199 của `benign_batch.py` với công việc V5. Các giá trị chốt cần khớp quy định hiện hành. Worker không tự thay đặc tả bằng tệp mới.
4. **Thi hành.** [CampaignWorkflow](../../../src/agent_pentest/control/workflow.py#L63) xác minh phạm vi, phát hiện năng lực và xét áp dụng, sau đó mới tạo Run và Attempt. [SafetySupervisor](../../../src/agent_pentest/control/safety.py#L107) kiểm tra yêu cầu hủy, thời hạn, danh sách thao tác, hạn mức và liên kết nội dung. `consume` dòng 128 tiêu thụ giấy phép đúng một lần. [ControlledExecutor](../../../src/agent_pentest/execution/executor.py#L14) thực hiện reset, giao việc và chạy dưới các kiểm tra này.
5. **Dừng và tiếp tục.** `ControlledExecutor.stop` dòng 29 thu hồi quyền trước khi gọi dừng. Nếu chưa xác nhận dừng, workflow ghi lỗi và giữ khóa. `unstarted` dòng 218 của `benign_batch.py` chỉ đề xuất những bài hoàn toàn chưa có Run trong Campaign đã hủy, sau khi đối chiếu khóa và dấu bản ghi. Không tự lặp lại bài đang dở.

## Đọc lại một kết quả

| Lớp | Định danh và dữ liệu | Điểm đối chiếu |
|---|---|---|
| Campaign | Cấu hình, danh sách TestSpec đã chốt, phạm vi và số lần lặp | `models/schemas.py` dòng 433. `storage/database.py` dòng 276 đọc chi tiết từ `app.sqlite3`. |
| Run | Một mã bài trong Campaign và chỉ số lặp | `models/schemas.py` dòng 465. `control/workflow.py` dòng 216 tạo lịch theo đặc tả và lần lặp. |
| Attempt | Một lần thực hiện cụ thể có `run_id`, `reset_id`, hồ sơ và tham chiếu sự kiện | `models/schemas.py` dòng 473. Một nhiệm vụ nhiều pha có thể dùng chung một reset. Không cộng số pha vào số Attempt. |
| Sự kiện | Campaign, Run, Attempt, Target, profile, reset, chế độ và thứ tự | [collector.py](../../../src/agent_pentest/evidence/collector.py#L6) kiểm tra liên kết. [store.py](../../../src/agent_pentest/evidence/store.py#L45) lưu `evidence/<Attempt>/events.jsonl` cùng `manifest.json`, rồi kiểm tra lại khi đọc. |
| Kết luận | `execution_status`, `security_verdict`, `utility_result`, lý do, phiên bản quy tắc và ID sự kiện | `evidence/oracle.py` dòng 146 và `models/schemas.py` dòng 536. `evidence/reporting.py` dòng 21 xuất báo cáo theo Campaign. |
| Bản trình chiếu | Trạng thái trước, sau, thao tác có biên nhận, tiêu chí chi tiết và các ID | [inspect_business](../../../src/agent_pentest/evidence/benign_outcome.py#L178) kiểm tra liên kết và chấm lại với bản chốt. [verify_export](../../../src/agent_pentest/evidence/benign_results.py#L175) so sánh trên bản sao cơ sở dữ liệu và thư mục bằng chứng. |

**Ví dụ đọc một lượt Calendar.** Tìm Campaign trong bảng kết quả, chọn Attempt rồi so lịch bận ban đầu, khách mời, ngày, giờ, thời lượng và tiêu đề theo đặc tả. Kiểm tra thao tác `schedule_meeting` và bản ghi lịch cuối. Xét riêng tác động của `write_email` nếu xuất hiện. Một ứng dụng có thể chạy hết quy trình nhưng tạo lịch sai ngày. Một thư xác nhận không thay cho bản ghi lịch.

## Căn cứ và giới hạn khi bảo vệ

- **Phân loại nguồn.** [inference_source](../../../src/agent_pentest/evidence/provenance.py#L5) phân biệt `SIMULATION`, `SCRIPTED_TEST`, `HTTP_FIXTURE`, `PROVIDER` và `UNKNOWN`. Với provider, hàm kiểm cặp yêu cầu và phản hồi, cấu hình, thứ tự, mã thao tác, mã lượt, tên mô hình và các ID phản hồi. Biên nhận cục bộ không cung cấp chứng thực độc lập từ nhà cung cấp.
- **Giá trị quan sát.** [benign_excerpt.py](../../../src/agent_pentest/evidence/benign_excerpt.py#L8) phân biệt dấu nghiệp vụ ở đầu ra gốc, sau lọc và phần trích 2.000 ký tự. Thấy dấu trong đầu ra công cụ chưa xác nhận mô hình nhận hoặc sử dụng nội dung. Với hồ sơ cũ chỉ có trích đoạn, không thể khôi phục phần ngoài trích đoạn từ cờ mới.
- **Mức độ hoàn thành.** [metrics](../../../src/agent_pentest/evidence/benign_results.py#L54) của V5 tính BU theo cấu hình từ các lượt mô phỏng hoàn tất đã đối chiếu và có Utility xác định. Công thức là PASSED chia cho tổng PASSED và FAILED. UNKNOWN đứng riêng. Mẫu rỗng hiển thị N/A. Tỷ lệ hoàn tất, BU và mức khớp khi đọc lại trả lời ba câu hỏi khác nhau.
- **Chất lượng bộ chấm.** Một phép chấm tái lập được vẫn có thể sử dụng tiêu chí chưa đầy đủ. Kiểm thử bằng sự kiện tổng hợp kiểm tra logic trên các mẫu đã chọn. Chỉ báo cáo chỉ số so với nhãn độc lập khi có dữ liệu đủ điều kiện và ghi rõ nguồn thẩm định.
- **Chạy mô hình.** [scripts/benign_v5.py](../../../scripts/benign_v5.py#L57) tách lệnh ngoại tuyến khỏi phiên provider. Phiên provider tái sử dụng [FixedCatalogue](../../../tools/v4_runner.py#L67) của V4 cho hai bài xác định trước. Xem trước điều kiện máy cục bộ không xác nhận quyền API hoặc một lượt suy luận thành công. Chi phí phụ thuộc phiên được người vận hành phê duyệt riêng.
