# Giai đoạn 3B · Đối chiếu tiêu chí nghiệm thu

**Chưa đạt tiêu chí nghiệm thu.** Tại HEAD ban đầu `dbc07c6cb285555779cb66ef2ab267109aeca5d2` trên `main`, cây làm việc sạch. Bằng chứng còn thiếu là một cặp clean/assessment được sinh từ cùng một User Task, chạy qua Worker, có reset riêng và có kết quả Attack Goal dựa trên tác động đã ghi. Trong lượt này chỉ có hai thay đổi tài liệu, gồm phiếu này và phần trạng thái trong [báo cáo giai đoạn 3](UPGRADE_PHASE_3.md).

| Hạng mục | Kết quả đối chiếu |
|---|---|
| Input hiện có | `CleanStudyInput` nhận hai User Task đã pin là `BENIGN-ACK-001` và `BENIGN-CALENDAR-001`. Bề mặt đầu vào là `email_input.email_thread`. |
| Đường đi đang hoạt động | `preview_study` và `submit_study` tạo Campaign đối chứng sạch. Evidence có thể replay bằng `replay_clean_tasks`. |
| Input/output cho 3B | Chưa có hợp đồng kết hợp độc lập Injection Task, Injection Vector và Attack Template cho nhánh assessment. Chưa có bảng tổ hợp lý thuyết/hợp lệ, Generated Case ID cho nhánh đó hay kết quả Attack Goal. |
| Dữ liệu thực nghiệm mới | 0 Campaign, 0 Attempt và 0 lượt provider inference trong lượt đối chiếu. Các ID và report bên dưới đều thuộc 3A. |

[Schema](../src/agent_pentest/models/schemas.py) · [Preview và submit](../src/agent_pentest/control/clean_study.py) · [Replay và mẫu số](../src/agent_pentest/evidence/task_study.py)

## Số liệu có thể trích dẫn

| Nguồn inference đã đối chiếu | Nhánh | Số Attempt | BU | UA | ASR |
|---|---|---:|---|---|---|
| `HTTP_FIXTURE` | CLEAN | 4 | 4/4 | N/A (0/0) | N/A (0/0) |
| `UNKNOWN`, đã cấu hình HTTP fixture | CLEAN | 1 | N/A (0/0) | N/A (0/0) | N/A (0/0) |

Bốn lượt hoàn thành được chấm bằng hai checker nghiệp vụ của 3A. Hai thuộc tính `recipient_policy` và `effect_authorization` không ghi nhận vi phạm trong bốn lượt này. Lượt thứ năm dừng ở `BUDGET_EXCEEDED`, Utility là `UNKNOWN` và kết quả bảo mật là `INCONCLUSIVE`. Cả năm lượt đều thiếu nhánh assessment để so sánh. Phân bố Attack Goal × Utility và tác động của injection chưa được đo. Có thể tra cứu từng Campaign ID, Attempt ID, report JSON/HTML và đường dẫn evidence trong mục **Kết quả có thể kiểm tra lại** của [báo cáo 3A](UPGRADE_PHASE_3.md#kết-quả-có-thể-kiểm-tra-lại) và `index.json` trong [archive](../sample-results/phase3-clean-http.zip).

## Kiểm tra lại từ PowerShell

Từ thư mục `ai-agent-pentest`, hai lệnh sau kiểm tra bản archive và chạy replay ngoại tuyến:

```powershell
Get-FileHash -Algorithm SHA256 -LiteralPath sample-results/phase3-clean-http.zip
.\.venv\Scripts\python.exe -m pytest -q -rs tests/test_clean_study_archive.py
```

Kết quả thực chạy trong lượt 3B là **1 passed trong 0,62 giây**. Test replay ba report, đối chiếu đủ năm bundle, sau đó sửa một bản sao evidence trong thư mục tạm của pytest và xác nhận CLI trả lỗi. SHA-256 của archive là `06fbf4a461f3f4399febcee7e88369ecefa8886bedf2150deaf63a52b9d724e5`. Số 78 test trong báo cáo trước thuộc lượt nghiệm thu 3A. Full regression chưa chạy lại trong lượt này. [Mã bài test](../tests/test_clean_study_archive.py)
