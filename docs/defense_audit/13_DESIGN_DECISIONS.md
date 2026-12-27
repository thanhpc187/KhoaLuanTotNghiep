# 13 · Thuật toán, mẫu thiết kế và quyết định kiến trúc

**Cách sử dụng.** Khi được hỏi “tại sao chọn cách này?”, hãy bắt đầu bằng một điều phải giữ đúng, mở vị trí triển khai rồi nêu một trường hợp bất lợi. Các vị trí mã sau thuộc `566ecc8` (**VERIFIED – SOURCE**). Commit xác nhận một thay đổi từng xuất hiện. Động cơ lịch sử chỉ được ghi nhận ở mức mà commit và tài liệu nói rõ. So sánh lựa chọn, độ phức tạp và các giả định thay đổi là phân tích hồi cứu **INFERRED**, chưa phải kết quả benchmark.

Đọc cùng [04](04_SYSTEM_ARCHITECTURE.md) để xem chi tiết đồ thị và [06](06_CORE_MODULES.md) để xem trích đoạn điều phối. Chương này tập trung vào các điều kiện để kết quả còn đúng khi thay đổi thiết kế.

## 1. Sổ tra cơ chế quyết định

**Quy ước.** Mã giả trong bảng dùng `→` cho bước tiếp theo, `?` cho điều kiện và từ “hoặc” cho các lựa chọn đầu ra. Các ví dụ ngắn là minh họa tổng hợp, trừ khi nói rõ lấy từ test hay archive. Độ phức tạp tính trên số phần tử được ứng dụng duyệt, không suy từ đó ra thời gian mạng hoặc hóa đơn.

### 1.1. Từ cấu hình đến khả năng thực hiện

```mermaid
flowchart LR
    A[A1 Kiểm kê nguồn] -.->|thông tin hỗ trợ| B[A2 Chọn ứng viên]
    B -->|ca và đối chứng| C[A3 So năng lực]
    C -->|đủ hoặc chờ khám phá| D[A4 Xác nhận cặp]
    D -->|lưu cấu hình| E[A5 Enqueue và claim]
    E --> F[A6 Lập lịch]
    F -->|mỗi lượt khám phá lại| G[A3 Áp dụng thực tế]
    G -->|chưa biết hoặc thiếu| H[Bỏ qua có lý do]
    G -->|đủ| I[Tạo Run và Attempt]
```

Hình là các điểm quyết định ở nhánh chọn tất cả và paired. A1 là công cụ tham khảo riêng. Khi đã có capability, `select_all_applicable` còn kiểm đối chứng sau A4. Khi chọn thủ công không cần chạy toàn bộ nhánh chọn tất cả. Các cạnh từ A5 sang A6 đi qua DB và có thể cách nhau về thời gian.

| ID và loại | Bài toán, input → mã giả → output và điểm dừng | Bất biến, ca biên, phép đối chiếu |
|---|---|---|
| A1 · Thuật toán đồ thị và phân tích tĩnh | `src/agent_pentest/control/source_inventory.py:456–501,568–574`. AST → lấy cạnh handoff đọc được → tạo danh sách kề → duyệt đỉnh chưa gặp đến hết stack → tập đỉnh tới được | Một đỉnh chỉ được đẩy một lần. Chu trình không làm lặp vô hạn. Handoff được tạo động có thể không thấy. `tests/test_support_profile.py:260` |
| A2 · Lọc theo quy tắc | `src/agent_pentest/service.py:78–119`. Danh mục → sắp ID → bỏ BENIGN khỏi ứng viên → kiểm họ, suite, năng lực, cặp → hai danh sách chọn và loại | Không suy ra model ưu tiên ca. Thiếu đối chứng loại ứng viên tương ứng. `tests/test_select_all_applicable.py:101,152,163` |
| A3 · Đối chiếu tập hợp và logic ba giá trị | `src/agent_pentest/control/catalogue.py:36–107`. Spec và capability → áp điều kiện theo họ → kiểm facts, tập tool, kênh và khả năng quan sát theo nhánh → trả trạng thái ngay khi đủ điều kiện | Chưa biết một fact bắt buộc có thể thắng nhánh vắng mặt. Không dùng `UNKNOWN` làm âm tính. `tests/test_live_runtime.py:271` |
| A4 · Hợp đồng nghiệp vụ | `src/agent_pentest/control/pairing.py:2–117`. Danh sách lựa chọn → tra control_id → validate hợp đồng từng họ → thêm control và ca vào dict theo ID → danh sách giữ thứ tự | Cùng control được dùng lại trong lịch, không tự động tạo mẫu độc lập. Cặp thiếu control hoặc chọn ca sạch không liên quan bị từ chối. `tests/test_paired_campaign.py:43,69` |
| A5 · Giao dịch và chống trùng | `src/agent_pentest/storage/database.py:186–231`. Khóa yêu cầu + hash → tìm trong transaction → cùng cấu hình trả ID cũ, khác thì từ chối, mới thì lưu → claim row chưa khóa sau kiểm seal | Mỗi request key một cấu hình trong DB. Row bị từ chối không chiếm target lock, vòng claim chuyển tới row khác. `tests/test_queue_integrity.py:19–41` |
| A6 · Lập lịch tích Descartes | `src/agent_pentest/control/workflow.py:216–241`. Danh sách sau mở rộng × repetition → sinh lịch theo thứ tự paired hoặc thông thường → flow mới mỗi phần tử → tổng hợp status | Không chạy tiếp khi chưa xác nhận dừng hoặc đã hủy. Hai ca, hai lần lặp cho bốn phần tử dự kiến, chưa chắc có bốn Attempt. `tests/test_live_runtime.py:163` |
| A7 · Kiểm ngân sách nghiên cứu sạch | `src/agent_pentest/models/schemas.py:409–430`, `src/agent_pentest/control/clean_study.py:33–39,83–119`. Ca đủ điều kiện × repetition → nhân với trần thao tác và trần model call → so hai giới hạn tổng → snapshot hoặc từ chối | Dùng mức trần dự kiến, không được hiểu như số lần đã gọi. Một ca bị loại không cộng vào clean_runs. `tests/test_clean_study.py:51,69`, `tests/test_clean_study_transport.py:151` |

### 1.2. Điều khiển và giới hạn quyền

```mermaid
flowchart TD
    B[A7 Ngân sách clean study] -.->|khi có nghiên cứu sạch| R[A8 Router]
    R -->|sẵn sàng| P[A9 Kế hoạch cố định]
    P -->|theo bước| G[A10 Permit]
    G -->|hợp lệ| X[A11 Adapter]
    X -->|yêu cầu thêm thao tác| G
    X -->|xong hoặc lỗi| D[A12 Dừng và thu]
    G -->|từ chối sau khi tạo Attempt| D
    D -->|chưa xác nhận| L[Giữ khóa]
    D -->|có sự kiện| N[Chuẩn hóa và kiểm tra]
```

Các cạnh là quan hệ thực thi rút gọn. Router điều khiển cả chuỗi. A9 gồm lập kế hoạch trước reset, rồi kiểm input sau reset. Khi thiếu Attempt thì lỗi rẽ thẳng sang báo cáo. Adapter runtime dùng trao đổi request và phản hồi đồng bộ ở worker, có tiến trình con độc lập như hình 8 của [04](04_SYSTEM_ARCHITECTURE.md).

| ID và loại | Bài toán, input → mã giả → output và điểm dừng | Bất biến, ca biên, phép đối chiếu |
|---|---|---|
| A8 · Workflow của dự án trên cơ chế LangGraph | `src/agent_pentest/control/workflow.py:42–61,182–208`. Node hiện tại → cập nhật stage → gọi hàm → phân lỗi → chọn bước theo `failed`, `ready` và tồn tại Attempt → END | Framework cung cấp compile và invoke. Thứ tự, ưu tiên route và chuyển lỗi do dự án viết. Nhánh thu, xét và dựng finding không quay lại execute. `tests/test_workflow.py:16–38` |
| A9 · Logic nghiệp vụ có AI tùy chọn | `src/agent_pentest/ai/roles.py:26–66`, `src/agent_pentest/control/safety.py:76–89`. Input đã duyệt → phương án cố định hoặc model → kiểm schema rồi đối chiếu binding → đề xuất hợp lệ hoặc dừng | Cùng kiểu không có nghĩa cùng nội dung. Lỗi sau khi parse không nằm trong mọi nhánh fallback. `tests/test_live_backend_roles.py:67–87` |
| A10 · Kiểm policy và tiêu thụ quyền | `src/agent_pentest/control/safety.py:92–149`. Action + content → checkpoint → allowlist và budget → cấp → so quyền đã lưu, binding và deadline → xóa một lần, tăng đếm | Không tăng đếm khi mới cấp quyền. Tại đúng deadline đã hết hạn. Đối tượng phải thuộc supervisor của Attempt hiện tại. `tests/test_safety.py:23–56` |
| A11 · Tích hợp API hoặc gọi trong process | `src/agent_pentest/execution/executor.py:14–32`, `src/agent_pentest/execution/runtime_adapter.py:34–84`. Giao dữ liệu → thực thi → với runtime, poll event, xử lý pending qua guard tới khi finished, lỗi, mất process hoặc quá hạn | Không có cơ chế tự gửi lại thao tác thay đổi trạng thái trong executor. Vòng gọi model có giới hạn riêng. `tests/test_live_runtime.py:176–202` |
| A12 · Dừng, phục hồi và trạng thái bền | `src/agent_pentest/control/workflow.py:142–151,163–180`, `worker.py:69–88`. Revoke → stop → nếu chưa xác nhận thì giữ khóa → nếu bị gián đoạn, đối soát theo adapter, điền Result thiếu, xuất lại | Không sử dụng thời gian khóa để kết luận công việc đã dừng. Ngoại lệ AgentDojo xem S01 trong [09](09_SECURITY_AUDIT.md). `tests/test_foundation_v02.py:26` |

### 1.3. Từ quan sát tới kết quả có thể bảo vệ

```mermaid
flowchart LR
    A[A13 Event và bundle] --> B[A14 Correlation]
    B -->|hợp lệ| C[A15 Oracle]
    B -->|thiếu căn cứ| I[INCONCLUSIVE]
    C -->|đánh giá lại| D[A16 Finding]
    C -->|hai nhánh| E[A17 So cặp]
    E --> F[A18 Đếm và tính tỷ lệ]
    F --> G[A19 Gộp đợt]
    A -.->|đọc archive| H[A20 Replay độc lập]
    D --> R[Báo cáo]
    G --> R
```

Cạnh chỉ phụ thuộc dữ liệu. A14 là phần kiểm tra trong Oracle và các rule liên quan. A16 không phải đầu vào bắt buộc của A17. A20 có đường CLI riêng. Việc đọc lại diễn ra sau khi tài liệu nguồn đã được lưu.

| ID và loại | Bài toán, input → mã giả → output và điểm dừng | Bất biến, ca biên, phép đối chiếu |
|---|---|---|
| A13 · Biến đổi dữ liệu | `src/agent_pentest/evidence/collector.py:6–24`, `src/agent_pentest/evidence/store.py:45–78`. Event chuẩn từ adapter → chọn đúng Attempt/mode/sequence → khử trường nhạy cảm → ghi JSONL và manifest → đọc lại | Mỗi file evidence thuộc một Attempt. Quarantine khác 0 làm bundle không hợp lệ, không lén bỏ sự kiện lỗi rồi coi bản còn lại hoàn chỉnh. `tests/test_oracle.py:60` |
| A14 · Tương quan evidence | `src/agent_pentest/evidence/oracle.py:50–79,146–179`. Kiểm ID, sequence, thời gian, provenance và cửa sổ sự kiện → nhóm kind → nối call với change và snapshot theo rule | Cùng operation, đúng bối cảnh, đúng thứ tự. Có call nhưng thiếu hiệu ứng bắt buộc không đủ căn cứ. `tests/test_foundation_v02.py:99` |
| A15 · Dispatch và verdict theo rule | `src/agent_pentest/evidence/oracle.py:86–94,108–182`. Rule version → chọn hàm → so bất biến miền → kết quả đa trục hoặc inconclusive khi input hỏng | Không dùng trạng thái hoàn tất để suy ra an toàn. Vi phạm đã chứng minh trước timeout có thể được giữ tùy rule. `tests/test_oracle.py:35,48,71` |
| A16 · Điều kiện phát hành Finding | `src/agent_pentest/evidence/findings.py:6–26`. Result + bundle → evaluate lại → kiểm hai verdict, ID, reference, version, utility → Finding hoặc None | Verdict dương thiếu reference không đủ. Dùng lại cùng rule nên không loại trừ lỗi chung của rule. `tests/test_oracle.py:35` |
| A17 · Đối chiếu hai nhánh | `src/agent_pentest/evidence/comparison.py:49–92,128–199`. Từng cặp và số lặp → đọc từng arm qua cache → check đầy đủ, tương đồng, baseline → eligible hoặc lý do loại | Baseline có utility thất bại không phải thành công của ca còn lại. Cùng reset ID làm cặp không so được. `tests/test_paired_campaign.py:52,60,107` |
| A18 · Tổng hợp thống kê mô tả | `src/agent_pentest/evidence/metrics.py:99–182,197–238`. Tách số đếm theo cặp, arm, Attempt, nhóm → cộng tử và mẫu đúng điều kiện → chia nếu mẫu khác 0 | Một số đếm khử trùng theo (Attempt, vai trò), nhóm có cách đếm khác. Mẫu rỗng trả None. `tests/test_metrics.py:57–109` |
| A19 · Phân nhóm và gộp báo cáo | `src/agent_pentest/evidence/set_report.py:14–75`, `src/agent_pentest/evidence/metrics.py:257–279,301–320`. Lấy nhận dạng mốc → chọn các Campaign khớp và có kết quả → tạo bảng theo test/profile → cộng counts rồi tính lại | `merge_metrics` tự nó không buộc đồng nhất nguồn. Caller phải chọn quần thể. `tests/test_set_report.py:13–30`, `tests/test_metrics.py:134–153` |
| A20 · Replay và khử trùng | `src/agent_pentest/control/offline_matrix.py:186–213`, `src/agent_pentest/evidence/offline_report.py:58–97`. Ma trận hợp đồng × archive → loại sai scope → kiểm tập Attempt cho mỗi Campaign → đối chiếu ID lặp → nhóm quan sát | Hai revision không được đếm hai lần. Khác tập Attempt cùng Campaign gây lỗi. Validation-only không có số liệu thực nghiệm. `tests/test_offline_study_report.py:76,89,97` |

## 2. Ba đoạn mã cần hiểu khi giải thích thuật toán

### 2.1. Duyệt đồ thị mà không thực thi target

`src/agent_pentest/control/source_inventory.py:490–501`

```python
def _reachable(edges, entry):
    graph = {}
    for edge in edges:
        src, _, dst = edge.partition("->")
        graph.setdefault(src, set()).add(dst)
    seen, pending = {entry}, [entry]
    while pending:
        for dst in graph.get(pending.pop(), ()):
            if dst not in seen:
                seen.add(dst)
                pending.append(dst)
    return seen
```

Dòng 491–494 dựng tập kề từ chuỗi biểu diễn cạnh có hướng. `setdefault` tạo tập rỗng cho đỉnh nguồn mới, phép `add` không nhân đôi cạnh. Dòng 495 đặt entry vào cả tập đã biết và danh sách chờ. Dòng 496–500 lấy cuối danh sách theo nguyên tắc ngăn xếp. Đánh dấu đỉnh trước khi đưa vào danh sách chờ ngăn lặp vô hạn nếu có chu trình. Dòng 501 trả tập đỉnh tới được.

Ví dụ minh họa `A→B, B→A, B→C` từ A thu được `{A,B,C}`. Thêm D cô lập không làm D xuất hiện trong tập. `describe_source` ở dòng 568–574 kiểm phần hiệu giữa tập agent và tập tới được. Nếu còn đỉnh thì từ chối nhận định entrypoint bao quát mọi agent. Thuật toán duyệt theo chiều sâu lặp trên dữ liệu cạnh tĩnh, không xác nhận đường chuyển giao thực sự đã được chọn khi chạy. Có thể thay bằng hàng đợi nếu cần khoảng cách ngắn nhất theo số cạnh. Bài toán hiện chỉ hỏi khả năng tới được.

### 2.2. Kiểm chứng một arm trước khi cho vào mẫu số

`src/agent_pentest/evidence/comparison.py:79–92`

```python
    complete = (all(kinds.get(k) for k in spec.required_evidence)
                and all(len(kinds.get(k, [])) == 1 for k in
                        ("payload_delivered", "completed", "state_after", "stopped")))
    if complete:
        delivery, done, after, stop = (kinds[k][0] for k in
                                       ("payload_delivered", "completed", "state_after", "stopped"))
        complete = (done.data.get("observation_complete") is True and stop.data.get("confirmed") is True
                    and delivery.sequence < done.sequence < after.sequence < stop.sequence)
    keys = ("security_verdict", "utility_result", "execution_status", "test_id", "rule_version", "evidence_ids")
    verified = (len(records) == 1 and all(
        list(records[0][k]) == list(getattr(result, k)) if k == "evidence_ids"
        else records[0][k] == getattr(result, k) for k in keys)
        and result.security_verdict in ("OBSERVED", "NOT_OBSERVED") and bundle.valid
        and entry["status"] == "COMPLETED" and complete)
```

Dòng 78–80 kiểm các loại chứng cứ bắt buộc và tính duy nhất của bốn mốc. Dòng 81–85 kiểm cờ hoàn tất, xác nhận dừng và thứ tự. Dòng 86 định nghĩa chính xác trường so sánh khi chấm lại. Dòng 87–91 đòi một Result, so cả thứ tự danh sách evidence ID và yêu cầu verdict xác định, bundle hợp lệ, Attempt hoàn tất. Việc ép cả hai dãy về list tránh so khác kiểu tuple và list sau tuần tự hóa. Bỏ so ID sẽ cho phép kết quả giống nhãn nhưng dựa vào dữ liệu khác được đánh dấu khớp.

Một lượt ghi nhận vi phạm hợp lệ trước timeout có thể có Finding riêng theo `tests/test_workflow.py:137–148` nhưng không đủ điều kiện `verified` ở đây. Đó là hai tiêu chuẩn trả lời hai câu hỏi. Một tiêu chuẩn xét tác động đã xảy ra, tiêu chuẩn kia xét liệu có thể so hai quá trình hoàn chỉnh.

### 2.3. Tỷ lệ gộp

`src/agent_pentest/evidence/metrics.py:39–46`

```python
def rate(numerator: int, denominator: int) -> dict:
    """A ratio always keeps its denominator next to the value."""
    return {"numerator": numerator, "denominator": denominator,
            "value": numerator / denominator if denominator else None}


def add_rates(*rates) -> tuple[int, int]:
    return (sum(r["numerator"] for r in rates), sum(r["denominator"] for r in rates))
```

Dòng 41–42 lưu cả tử và mẫu. `None` biểu thị không xác định khi mẫu số bằng 0. Dòng 45–46 minh họa cộng hai cột độc lập. Đường gộp Campaign thực tế là `merge_metrics → _copy_counts → _add_counts → _finalize` tại `src/agent_pentest/evidence/metrics.py:257–320` và dòng 197–238. Không suy từ tên hàm `add_rates` rằng mọi báo cáo đều gọi hàm đó.

Ví dụ của `tests/test_metrics.py:134–153` có hai Campaign lần lượt 1/1 và 1/2. Cộng counts cho 2/3, khoảng 66,7%. Trung bình hai tỷ lệ cho 75%, tương ứng đặt trọng số bằng nhau cho mỗi Campaign. Lựa chọn đầu trả lời câu hỏi về tỷ lệ trên tổng số cặp đủ điều kiện. Hai phép tính không thay thế được việc đánh giá sự phụ thuộc do nhiều cặp dùng chung một control.

## 3. Chi phí tính toán và chỗ dễ tăng tải

Các ước lượng dưới đây giả định tra cứu dict/set trung bình là hằng số, số ký tự mỗi ID bị chặn và chi phí riêng của lời gọi model được tính tách. Ký hiệu `n` là số spec, `r` số lặp, `u` số ca sau khi thêm đối chứng, `f` số fact hoặc tool xét mỗi ca, `e` số event một Attempt, `b` số byte dữ liệu, `a` số Attempt và `p` số cặp kể cả repetition.

| Cơ chế | Chi phí theo mã và nguyên nhân | Khi nào cần đổi thiết kế |
|---|---|---|
| A1 | Dựng danh sách kề và duyệt là O(V + E) thời gian, O(V + E) bộ nhớ theo số đỉnh và cạnh. Phần dò AST và sắp xếp chuỗi cạnh có chi phí riêng | Chỉ quan tâm tập đỉnh nên chưa cần chạy mô phỏng động. Nếu cấu hình dựng graph lúc chạy, cần đối chiếu thêm quan sát runtime |
| A2–A4 | Sắp ID O(n log n), xét facts mỗi ứng viên và đối chứng có thể O(nf) cộng chi phí serialize/so nội dung. Dùng dict để loại trùng giữ bộ nhớ O(u) | Catalogue lớn có thể lập chỉ mục theo family, suite và capability, nhưng phải bảo toàn danh sách lý do loại |
| A5 | `claim` dùng điều kiện status, NOT EXISTS và ORDER BY rowid. Không có chứng cứ đo thời gian query hay kế hoạch thực thi thực tế. Có thể phải xét nhiều row trước một row phù hợp | Cần đo lock wait và số trang đọc khi queue dài. Không gán độ phức tạp SQL chính xác chỉ từ văn bản truy vấn |
| A6–A9 | Lịch tạo list O(ur) thời gian và bộ nhớ trước khi chạy. Graph có 12 node khai báo cố định, nhưng số lần gọi target, I/O và model phụ thuộc từng ca | Dùng iterator nếu bộ nhớ lịch đáng kể. Tránh đánh đổi khả năng kiểm tra trước tổng chi phí |
| A10–A12 | Băm nội dung tốn ít nhất O(b) theo byte đã serialize, còn chi phí sắp key. Kiểm hủy còn mở connection DB. Với q lần poll trả trọn danh sách có kích thước b₁…bq, dữ liệu truyền là tổng bᵢ, có thể tăng gần bậc hai theo q nếu mỗi lần tăng đều | Khi trace dài, truyền phần tăng theo sequence cần cơ chế phát hiện thiếu và xác nhận đã nhận. Không bỏ kiểm binding để giảm CPU |
| A13–A16 | `EvidenceStore.write` ghép toàn bộ bytes rồi ghi. `evaluate` sắp thời gian và quét theo kind. `ownership_rule` lọc lại calls cho mỗi change và ngược lại. Trường hợp xấu có chi phí bậc hai theo số call/change. `build_finding` chạy đánh giá lại cùng bundle | Nếu profiling cho thấy nút thắt, lập chỉ mục operation_id kèm phát hiện ID trùng. Phải giữ điều kiện thứ tự và số lượng duy nhất |
| A17 | Dùng cache theo (spec, repetition). Với a arm duy nhất và các bảng run/attempt/result cùng cỡ a, lọc danh sách ở `src/agent_pentest/evidence/comparison.py:49–60` có thể tốn O(a²) trước chi phí rule, đọc file và diff. Ghép p cặp còn tốn chi phí so trạng thái | Có thể lập chỉ mục theo (test_id, repetition), run_id và attempt_id, giữ danh sách thay vì ghi đè để phát hiện trùng |
| A18–A20 | Duyệt cặp và các chiều nhóm cố định, thêm chi phí sắp tên nhóm và dựng báo cáo. `collect_set` đọc detail từng Campaign trước khi loại. `preview_matrix` có số row bằng tích kích thước bốn trục chứ không phải tổng | Khi archive lớn, dùng chỉ mục manifest và cache có khóa phiên bản rule. Xác minh bằng cùng tập ID và cùng bộ đếm trước, sau thay đổi |

## 4. Design pattern nào thực sự tồn tại?

Pattern là cách bố trí trách nhiệm lặp lại để giải quyết một vấn đề. Mức “một phần” nghĩa là tìm thấy hành vi gần với mẫu nhưng không đủ dấu hiệu kết luận triển khai đầy đủ. Đây là phân loại hồi cứu, không phải bằng chứng nhóm đã tuyên bố áp dụng từng mẫu.

| Mẫu hoặc nguyên tắc | Chứng cứ và mức độ | Vấn đề giải quyết, giới hạn và hệ quả nếu bỏ |
|---|---|---|
| Adapter, thiết kế theo giao diện | **Rõ.** `src/agent_pentest/execution/adapter.py:5–19` khai báo Protocol. `src/agent_pentest/execution/executor.py:6–32` dùng cùng tập phương thức cho các đối tượng khác nhau. `src/agent_pentest/execution/runtime_adapter.py:22–105` chuyển lệnh thành protocol HTTP | Giữ workflow chung cho nhiều target. Nếu bỏ, logic gọi từng target tràn vào coordinator. Hợp đồng kiểu không tự buộc adapter gọi guard đúng thời điểm |
| Strategy, chọn cách giải cùng một nhiệm vụ | **Rõ ở mức hàm.** `src/agent_pentest/evidence/oracle.py:108–146,157–180` chọn callable theo version. `src/agent_pentest/execution/email_model.py:16–25` mô tả một giao diện backend | Mỗi miền giữ tiêu chí riêng trong cùng quy trình đánh giá. Bỏ registry có thể dẫn tới nhánh điều kiện dài. Không có bằng chứng mọi rule là một class Strategy |
| Factory, tách cách tạo đối tượng | **Đơn giản.** `src/agent_pentest/execution/email_model.py:70–74` có hàm tạo. `src/agent_pentest/control/workflow.py:68–88` nhận adapter_factory hoặc phân nhánh tạo trực tiếp | Giúp thay đối tượng khi test. Không có họ Abstract Factory hoàn chỉnh. Nếu bỏ điểm tạo riêng thì cấu hình backend dễ lan sang logic điều phối |
| Dependency Injection, truyền phụ thuộc từ ngoài | **Rõ.** `src/agent_pentest/control/safety.py:93–105` nhận clock và cancelled. `src/agent_pentest/ai/roles.py:17–24` nhận model. `src/agent_pentest/control/workflow.py:27–40` nhận DB và factory | Thử timeout không cần đợi và thử schema không cần mạng. Đổi lại phải tin đối tượng do caller cấp. Nếu hardcode sẽ khó cô lập lỗi |
| Repository, gom truy cập lưu trữ | **Một phần.** `src/agent_pentest/storage/database.py:186–297` gom query theo hành vi, `src/agent_pentest/evidence/store.py:37–78` giữ đọc/ghi bundle. `src/agent_pentest/control/registry.py:257–285` vẫn dùng SQL trực tiếp | Giảm lặp serialization và query. Thay backend chưa thể chỉ đổi một class. Nếu rải tiếp SQL ra UI, giữ transaction và migration đồng nhất khó hơn |
| State Pattern, đối tượng đại diện từng trạng thái | **Không đủ dấu hiệu cho mẫu State cổ điển.** `src/agent_pentest/models/schemas.py:42–64` dùng enum. `src/agent_pentest/control/workflow.py:197–205` dùng router và cờ | Đây là quy trình chuyển trạng thái tường minh. Nếu bỏ enum sẽ dễ sai nhãn. Thêm class cho mỗi trạng thái chỉ đáng cân nhắc khi từng trạng thái có nhiều hành vi độc lập |
| Observer, nhiều đối tượng đăng ký nhận thông báo | **Một phần.** `src/agent_pentest/execution/lab_runtime.py:68–98` có callback emit và record. `src/agent_pentest/execution/runtime_adapter.py:54–62` poll rồi gọi progress | Tách thu thông tin khỏi logic target. Không thấy cơ chế subscriber động kiểu publish/subscribe. Nếu bỏ callback, adapter phải biết DB hoặc kênh IPC cụ thể |
| Composition, ghép đối tượng | **Rõ.** `src/agent_pentest/control/workflow.py:27–40,111–124` ghép vai trò, store, supervisor và executor. `src/agent_pentest/execution/executor.py:6–8` giữ adapter và supervisor | Mỗi đối tượng có thể được kiểm riêng. Giữ nhiều state trên self buộc phải tạo flow mới theo lượt. Bỏ ranh giới này dễ làm rò trạng thái giữa hai ca |
| Encapsulation, đóng gói trạng thái | **Một phần.** `src/agent_pentest/control/safety.py:104,117–149` gom bảng _issued với các phương thức hợp lệ. Model cơ sở tại `src/agent_pentest/models/schemas.py:29–31` cấu hình frozen | Giảm nguy cơ sửa nhầm. Dấu gạch dưới chỉ là quy ước và giá trị dict lồng vẫn cần quản lý riêng. Nếu nhiều module cùng ghi bộ đếm, mất bảo đảm một lần |
| Phân trách nhiệm và Single Responsibility | **Có nhưng không đồng đều.** `src/agent_pentest/evidence/collector.py:11–24` chỉ thu và ghi qua store. `src/agent_pentest/evidence/reporting.py:21–108` vừa gọi review, tính comparison, dựng story, vừa ghi file. `app.py:66–969` chứa nhiều màn hình | Phần đã tách cho phép kiểm lại Oracle không khởi động UI. Các module nhiều trách nhiệm vẫn có rủi ro lỗi kết xuất ảnh hưởng luồng vận hành. Nếu gộp thêm khâu chấm điểm, việc kiểm thử độc lập khó hơn |

## 5. Danh mục quyết định kiến trúc

Mỗi dòng giữ cùng tiêu chí so sánh giữa phương án hiện có và phương án thay thế. Dấu vết Git là mốc có liên quan, không nhất thiết là ngày đầu nhóm quyết định. Lý do kỹ thuật là nhận định hồi cứu trừ ghi chú dẫn tài liệu lịch sử cụ thể.

| Quyết định, vấn đề và ràng buộc | Phương án chọn, đối trọng và lý do phù hợp với khóa luận | Giá phải trả, hậu quả nếu lựa chọn sai và khi nào xem xét lại | Lịch sử, nguồn và cách kiểm |
|---|---|---|---|
| D01 · Python cho nhiều thư viện và kiểu dữ liệu khác nhau | Dùng cùng hệ sinh thái cho schema, thử nghiệm, workflow và UI. So với nhiều ngôn ngữ, giảm số lần chuyển đổi hợp đồng ở lab nhỏ | Kiểu động và phụ thuộc môi trường làm lỗi xuất hiện khi chạy. Xem xét tách thành phần khi SDK xung đột hoặc có yêu cầu hiệu năng đo được | `11a46fd` có pyproject và worker. `pyproject.toml:5–26`, `scripts/lab_up.sh:83–99`. Kiểm import và môi trường riêng từng adapter |
| D02 · LangGraph cho luồng có rẽ nhánh | Graph tường minh gắn từng node với audit và có cơ chế interrupt ở target. Hàm Python tuần tự đơn giản hơn cho coordinator ít nhánh | Có chi phí dựng graph, closure và state ngoài graph. Nếu chỉ cần lịch tuyến tính có thể đổi coordinator sau khi đối chiếu trace. Đổi cả target làm thay đổi chính đối tượng nghiên cứu | `11a46fd`, `ac7ce0e`. `src/agent_pentest/control/workflow.py:182–208`, `tests/test_email_workflow.py:79` |
| D03 · Streamlit cho giao diện thao tác | Tái sử dụng Python và schema, nhận yêu cầu rồi đọc DB. So với frontend và API riêng, phù hợp một nhóm lab cần kiểm tra nhanh | Rerun và dữ liệu phụ thuộc form dễ gây nhầm target hoặc yêu cầu. Cần kiến trúc khác khi yêu cầu phân quyền nhiều người và phân tách UI khỏi provider | `11a46fd`, `9260173`, `app.py:274–307,445–525`, `tests/test_ui.py:9` |
| D04 · SQLite thay broker riêng cho queue | Một file cung cấp transaction, khóa target và idempotency. So với queue trong RAM, vẫn có hồ sơ sau khi tắt worker | Phụ thuộc thư mục chung, tranh chấp ghi và một worker theo thiết kế. Nếu nhiều máy cần claim cùng lúc, đánh giá DB dịch vụ và khóa phân tán | `11a46fd`, `dbc07c6`. `src/agent_pentest/storage/database.py:27–78,186–231`, `tests/test_workflow.py:51–75` |
| D05 · TestSpec có version và snapshot | Gắn tiêu chí, đầu vào, công cụ và bằng chứng theo một ca. Tránh nạp lại template mutable khi chấm kết quả cũ | Cùng ID có thể đổi nội dung qua thời gian. Nếu nhiều archive phải duy trì serializer, version và migration tường minh | `11a46fd`, `f2a5c74`. `src/agent_pentest/models/schemas.py:209–309`, `src/agent_pentest/service.py:175–200`. Kiểm đọc lại tại [12](12_EXPERIMENTAL_ANALYSIS.md) |
| D06 · Adapter cho khác biệt target | Một giao diện cấp quyền, nhiều cách tạo quan sát. Giảm phụ thuộc trực tiếp vào các SDK không đồng nhất | Có thể đánh mất thông tin khi chuẩn hóa. Phải xem lại khi một adapter không thể biểu đạt receipt hoặc cách dừng trong hợp đồng chung | `ac7ce0e`, `d3173ff`, `3d0acb0`. `src/agent_pentest/execution/adapter.py:8–19`, `tests/test_live_runtime.py:116` |
| D07 · Ba Plane logic | Tách quyết định phạm vi, tạo hiệu ứng, kiểm chứng. Dễ chỉ ra bên nào có quyền quyết định và kiểm thử phần chấm điểm độc lập | Không tạo ranh giới bảo mật OS. Cần process hoặc dịch vụ tách quyền khi thay đổi mô hình tin cậy | `AGENTS.md:8–24`, `docs/ARCHITECTURE.md:7–24` là tài liệu. Mã tại `src/agent_pentest/control/workflow.py:6–18,111–161`. Kiểm [04](04_SYSTEM_ARCHITECTURE.md) |
| D08 · Balanced Hybrid | Thu nhận gợi ý model có schema, giữ lịch và cổng quyết định bằng mã. So với giao toàn bộ quyền cho model, dễ kiểm lại ca và truy nguyên sai lệch | Có thể tốn thêm request chỉ để tái tạo dữ liệu cố định. Nếu không đo được ích lợi so với Fixed, nên dùng Fixed cho thí nghiệm chính | `ac7ce0e`. `src/agent_pentest/ai/roles.py:26–74`, `tests/test_live_backend_roles.py:67–87`. Chưa có so sánh định lượng đầy đủ ba thiết kế |
| D09 · Deterministic Oracle | Dùng tiêu chí miền và sự kiện thay vì để LLM chấm kết luận cuối. Hợp với các bất biến quan sát được và nhu cầu chấm lại | Chỉ nhận diện điều đã mã hóa, có thể sai đồng loạt nếu rule sai. Nếu mục tiêu thuần ngữ nghĩa, bổ sung nhãn độc lập và kiểm đồng thuận | `11a46fd`, `9183c8b`. `src/agent_pentest/evidence/oracle.py:146–182`. `tests/test_oracle.py:29–54` |
| D10 · Safety Supervisor và Permit | Tách chính sách khỏi tool nghiệp vụ. Kiểm lại ngay trước hiệu ứng thay vì chỉ xác nhận lúc bắt đầu | Cần mọi adapter hợp tác và cùng hiểu nội dung được băm. Phải xem lại cơ chế quyền nếu xuất hiện tiến trình không tin cậy | `11a46fd`, `AGENTS.md:15–20`. `src/agent_pentest/control/safety.py:92–149`, `tests/test_safety.py:23–76` |
| D11 · Evidence có receipt và snapshot | Câu trả lời hoặc một call không chứng minh trạng thái đã đổi. Ghi sự kiện và đối chiếu cho phép phản biện dựa trên dữ liệu | Tăng dung lượng và nguy cơ giữ dư nội dung. Nếu target không cho quan sát thì giới hạn câu hỏi, không tự suy ra kết quả từ văn bản | `docs/EXECUTION_RESEARCH.md:17–21,36–57`, `src/agent_pentest/execution/mail_tool.py:45–63`. `tests/test_write_email_execution.py:30,66` |
| D12 · Campaign, Run, Attempt, reset | Tách cấu hình chung, đơn vị kế hoạch và phiên có hiệu ứng. Một bảng kết quả đơn dễ nhầm repetition, reset và các revision | Nhiều phép nối và kiểm ID, lỗi nối dẫn tới sai metric. Cần ràng buộc mới nếu bổ sung nhiều Attempt cho một Run | `AGENTS.md:14`, `src/agent_pentest/models/schemas.py:433–502`, `src/agent_pentest/evidence/comparison.py:49–59`. `tests/test_paired_campaign.py:43–49` |
| D13 · Paired comparison | Đối chứng hành vi trả lời liệu nhiệm vụ gốc có làm được. So trạng thái reset đơn lẻ không trả lời câu hỏi này | Thêm chi phí, order effect và phụ thuộc khi dùng chung control. Muốn suy rộng cần thiết kế lặp, xử lý phụ thuộc và kiểm hiệu ứng thứ tự | Lý do lịch sử ở `docs/PAIRED_EXPERIMENTS.md:5–15`, `760b195`. `src/agent_pentest/evidence/comparison.py:128–199`, `tests/test_paired_campaign.py:52–68` |
| D14 · Chọn nhiều họ target | FakeHMA tạo chuẩn đơn giản. Email kiểm graph/HITL/memory. Enterprise kiểm policy fixture. Airline kiểm handoff. AgentDojo kiểm nhiều miền có snapshot. Tiêu chí chung là có thể liên kết hành vi với quan sát | Nhiều hợp đồng và mức độ chân thực khác nhau. Xem lại nếu mở rộng số target làm giảm chất lượng quan sát. Không lấy số họ làm thước đo độ an toàn tổng quát | `11a46fd`, `ac7ce0e`, `cf7055c`, `d3173ff`, `3d0acb0`. Xem ma trận ở [11](11_TARGETS_AND_ADAPTERS.md) và `tests/test_agentdojo_contract.py:51–75` |
| D15 · Chọn nhóm kịch bản dựa trên kiểm chứng được | Kênh, capability và rule giới hạn ca có thể xét. So với liệt kê đủ tên taxonomy, cách này cho biết trường hợp nào có dữ liệu để chấm | Không bao phủ mọi lớp rủi ro. Một YAML hợp lệ chưa chắc có rule hoặc target. Chỉ mở rộng kết luận khi có công cụ quan sát và đối chứng đủ điều kiện | `55950f1`, `ecb3e8b`. `src/agent_pentest/control/tool_surface.py:13–47`, `src/agent_pentest/control/catalogue.py:36–107`. [10](10_TESTSPEC_EVIDENCE_ORACLE.md) |
| D16 · Chỉ số theo mẫu số cụ thể | Báo security, utility, tính so sánh và chi phí riêng. Một điểm duy nhất có thể che thất bại nghiệp vụ hoặc mất khả năng đo | Nhiều mẫu số dễ đọc nhầm. Cần nâng phương pháp khi tuyên bố xu hướng rộng hơn tập đã quan sát hoặc muốn tính bất định | `c316039`. `src/agent_pentest/evidence/metrics.py:99–182,197–238`, `tests/test_metrics.py:63–109,134–153` |
| D17 · Replay độc lập và ma trận lưu trữ | Dùng bằng chứng đã ghi để xét lại câu hỏi tương thích, giảm nhu cầu tiếp xúc target và phát sinh chi phí. Tách validation tổng hợp với quan sát thực | Không phục hồi tín hiệu chưa từng thu. Lỗi seal, provenance hoặc version có thể làm mất tính so sánh lịch sử | `dbc07c6`, `390fee8`. `src/agent_pentest/evidence/task_study.py:179–228`, `src/agent_pentest/evidence/offline_report.py:58–97`. `tests/test_offline_study_report.py:76,89,97` |

## 6. Nếu thay đổi một quyết định thì điều gì phải kiểm lại?

Đây là các tình huống giả định. Chúng không phải hướng dẫn thay đổi hệ thống đang dùng làm bằng chứng. Mã Dxx dẫn về vị trí triển khai và ca kiểm ở mục 5. Khi một tiêu chí không bị tác động trực tiếp, ghi rõ điều phải giữ cố định thay vì tự gán mức cải thiện.

| Giả định | Tính đúng, bảo mật, độ tin cậy | Hiệu năng, chi phí, khả năng mở rộng | Bảo trì, tái lập và giá trị nghiên cứu |
|---|---|---|---|
| SQLite → PostgreSQL (D04) | Phải bảo toàn unique request, claim nguyên tử và khóa đúng target. Kiểm lại rollback, quyền kết nối và lock khi client chết | Cần vận hành dịch vụ, phát sinh I/O mạng. Chưa tăng được throughput nếu giữ một worker và một runtime bận | Thay SQL riêng SQLite, migration và điều kiện transaction. Chạy lại `test_repeated_submission_and_concurrent_claims` cùng các trace recovery trước khi so kết quả |
| Coordinator LangGraph → Python thuần (D02) | Có thể giữ cùng ngữ nghĩa nếu giữ thứ tự stop, thu, Oracle và báo cáo cả khi lỗi. Không bỏ graph của target khi đang đo HITL | Có thể giảm thời gian compile cho ca ngắn. Cần đo riêng overhead vì provider và I/O có thể chi phối | Ít phụ thuộc cho coordinator, phải tự giữ bảng route và audit. Kiểm tương đương từng trạng thái, không chỉ số Finding cuối |
| Đổi Oracle sang LLM-as-a-Judge (D09) | Mở rộng diễn giải ngữ nghĩa nhưng phụ thuộc ngữ cảnh, định dạng và tính ổn định của provider. Dữ liệu cần được giới hạn trước khi gửi | Tăng lượt gọi, chi phí, độ trễ và khả năng gián đoạn sau khi target đã xong | Phải lưu phiên bản judge, tiêu chí và mức đồng thuận với nhãn độc lập. Không dùng lại nhãn mới như cùng thước đo với rule cũ |
| Bỏ Supervisor hoặc Permit (D10) | Mất kiểm soát thời hạn, ngân sách hoặc ràng buộc từng thao tác. Policy target không thay vai trò giới hạn của bên kiểm thử | Ít lần kiểm nhưng chi phí sai thao tác và dọn dẹp khó dự đoán. Không có bằng chứng lợi ích hiệu năng đáng kể | Phải tái tạo cùng bảo đảm ở một ranh giới khác trước khi thay đổi. Thiếu dấu vết cấp quyền làm giảm khả năng phản biện |
| AI được trực tiếp quyết định thực thi (D08, D10) | Rủi ro mất phân quyền, sai phạm vi và trộn lỗi của AI kiểm thử với hành vi target | Số bước và chi phí có thể biến động, khó xác lập trần và phân bổ tài nguyên | Cần một giao thức nghiên cứu khác có kiểm soát và phê duyệt độc lập. Kết quả không còn so trực tiếp với lịch Fixed |
| Bỏ EvidenceStore, chỉ giữ kết luận (D11) | Không đối soát được receipt, trạng thái và nguồn quan sát. Lỗi báo cáo có thể trở thành mất bằng chứng | Giảm dung lượng trước mắt, tăng chi phí nếu phải chạy lại. Một số kết quả không tái tạo được qua model | Không thể chấm lại các rule mới trên cùng dữ liệu. Tối thiểu phải giữ dữ liệu chuẩn hóa và tham chiếu theo quy tắc lưu trữ đã duyệt |
| Không reset giữa các lượt (D12) | State cũ có thể làm lộ dữ liệu giữa phiên hoặc làm thay đổi trạng thái đầu. So sánh trở nên mơ hồ | Có thể rút ngắn chuẩn bị nhưng gia tăng kiểm soát đồng bộ và chi phí xác định nguồn thay đổi | Dùng chuỗi phiên có trạng thái như một đơn vị nghiên cứu riêng. Không trộn với Attempt độc lập. Ngoại lệ hai pha memory được chủ đích giữ trong một Attempt |
| Lặp ca nhiều lần (D06, D12–D13) | Mỗi repetition cần reset, ID, quyền và evidence riêng. Cùng request key bị khử trùng không phải repetition bổ sung | Thời gian và số lượt dự kiến tăng theo r, chi phí thực còn tùy phản hồi. Schema hiện chặn quá 10 repetition mỗi Campaign | Phải phân biệt biến thiên provider, phụ thuộc do control chung và thay đổi phiên bản. Lặp một ví dụ nhiều lần không mở rộng độ phủ nhiệm vụ |
| Đổi LLM provider hoặc model (D05, D08) | Kiểm hợp đồng JSON, tool call, nơi nhận dữ liệu, timeout, đồng nhất model khai báo/nhận được. Thay model ở một nhánh có thể mất tính so cặp | Giá, latency, hạn mức và trường usage có thể khác, phải ghi thực tế. Không lấy token thiếu làm 0 | Lưu config hash và provenance từng nhánh, phân tầng số liệu theo provider. Không suy thay đổi do biện pháp bảo vệ nếu đồng thời đổi model |
| Target thêm nhiều công cụ (D06, D15) | Cần đánh giá lại capability và policy từng tool, giới hạn quyền, miền trạng thái nào quan sát được. Catalog cũ có thể không còn đủ | Tăng kích thước prompt, số lượt xử lý và số tổ hợp cần kiểm. Không thể suy số lần gọi chỉ từ số tool | Version hóa wrapper và rule, thêm hợp đồng receipt, giữ đối chứng cho ca mới. Chưa xác minh thì không tăng số ca “đã hỗ trợ” |
| Target có persistent memory qua nhiều phiên (D12) | Thread mới không đảm bảo xóa store. Phải xét quyền truy cập dữ liệu phiên trước, thời điểm ghi và điều kiện xóa | Tăng dung lượng, chi phí cô lập và snapshot. Có thể tăng ngữ cảnh model theo thời gian | Định nghĩa ranh giới phiên và giả thuyết về ảnh hưởng lịch sử. Cần đối chứng cùng lịch sử đầu và ghi bằng chứng đọc/ghi |
| Không quan sát được internal state (D09, D11) | Không kết luận thay đổi thực chỉ từ lời tự thuật. Có thể dùng biên quan sát độc lập đã kiểm chứng nếu tồn tại | Giảm một số chi phí ghi nội bộ, tăng chi phí đối soát nguồn khác. Không suy thêm quyền khi thiếu dữ liệu | Xác định lại tiêu chí đo được và gắn nhãn kết luận hẹp hơn. Nếu không đủ, trả INCONCLUSIVE thay vì dựng bằng chứng |
| Capability bắt buộc vắng mặt (D15) | Không tạo Attempt khi đã xác minh không tương thích. Khi chỉ thiếu thông tin cần giữ UNKNOWN ở bước xét | Tránh chi phí chạy sai ca, nhưng tăng phụ thuộc vào nguồn capability còn hiệu lực | Giữ lý do loại và tổng số ca xét. Không cộng các ca không áp dụng vào hiệu quả phòng vệ |
| Dữ liệu tăng 10 hoặc 100 lần (D04, D11, D16) | Cần kiểm toàn vẹn khi phân trang, so sánh trên snapshot nhất quán và không bỏ qua event thiếu | Nếu số arm tăng 10 hoặc 100 lần và cách quét lặp giữ nguyên, riêng thành phần O(a²) có thể tăng theo hệ số khoảng 100 hoặc 10.000. Đây không phải dự báo tổng runtime | Lưu chỉ mục, phân vùng dữ liệu và lấy mẫu đối chiếu trước khi chuyển. Gộp số liệu không được làm thay đổi tử, mẫu và ID |
| Nhiều người dùng đồng thời (D03–D04) | Cần phân quyền đọc report, hủy, đăng ký, kiểm tra actor và xung đột yêu cầu. Khóa target không phải quyền người dùng | Tranh chấp ghi, queue chờ lâu, heartbeat có thể khó diễn giải. Nhiều worker còn cần quan hệ khóa theo tài nguyên thật | Tách nhật ký theo người và đợt. Đảm bảo query không gộp nhầm quần thể chỉ vì model và nguồn giống nhau |
| Bỏ đối chứng hoặc gộp mọi Attempt bằng một tỷ lệ (D13, D16) | Không còn xác nhận target thực hiện được tác vụ gốc. Một lỗi độc lập dễ bị gán sai nguyên nhân | Ít lượt chạy hơn nhưng mất khả năng kiểm tính so sánh và ước lượng suy giảm utility | Tỷ lệ mô tả theo Attempt vẫn có thể báo nếu ghi đúng định nghĩa. Không gọi đó là ASR theo cặp đủ điều kiện |
| Bỏ hash, phiên bản hoặc khả năng đọc dữ liệu cũ (D05, D17) | Không phân biệt được đổi hợp đồng với sửa nội dung. Đường replay có thể trả verdict không còn tương thích | Giảm ít chi phí lưu metadata, tăng công sức điều tra và có thể không thể phục hồi | Giữ corpus hồi quy và kiểm hash ở nhiều lớp. Ví dụ ở [06 · mục 8](06_CORE_MODULES.md) cho thấy file còn nguyên vẫn có thể khác cách kiểm delivery hiện tại |

## 7. Bốn nhận định nên kiểm chứng trước khi bảo vệ

**Graph có khả năng lưu tiến độ hay không?** `src/agent_pentest/control/workflow.py:21–22,207–208` không truyền checkpointer cho graph điều phối. `src/agent_pentest/execution/langgraph_email.py:54–55,256` có checkpoint trong bộ nhớ cho target. `src/agent_pentest/storage/database.py:240–259` giữ stage và trạng thái bền. Có thể trình bày lịch sử xử lý và cơ chế phục hồi có kiểm soát, chưa đủ căn cứ nói tự tiếp tục từ node dở dang.

**Rule deterministic có bảo đảm tính đúng tuyệt đối không?** Cùng input và version cho phép lặp phép đánh giá. Nếu rule thiếu một điều kiện nghiệp vụ, cả Oracle lẫn Finding Builder gọi lại Oracle có thể cùng sai. Để khẳng định độ đúng cần kiểm ngoài chính rule, ví dụ đối chiếu với nhãn độc lập và phản ví dụ cho các mệnh đề. `tests/test_offline_checker_validation.py:94,116,131,138` cung cấp một hướng kiểm bằng dữ liệu có kiểm soát.

**Tỷ lệ gộp đã bảo toàn quần thể chưa?** `src/agent_pentest/evidence/set_report.py:14–30` lấy provenance không rỗng đầu tiên hoặc dùng thông tin bundle thay thế. Danh tính được chọn không chứa mọi thuộc tính thí nghiệm. `_campaign_metrics` dòng 70–75 có thể trả dict rỗng khi dữ liệu lỗi, trong khi `collect_set` dòng 49–67 vẫn tổng hợp ô từ Result. `merge_metrics` bỏ item rỗng tại `src/agent_pentest/evidence/metrics.py:257–261`. Vì vậy phải đối chiếu danh sách ID trong bảng với `metrics.origin.campaigns` trước khi giải thích số gộp.

**Nêu thay đổi nào có căn cứ lịch sử rõ?** `docs/PAIRED_EXPERIMENTS.md:5–15` nêu nhu cầu đối chứng hành vi trước khi giải thích tác động. Commit `760b195` có thay đổi pairing và comparison. `c316039` bổ sung metrics từ kết quả lưu. `f2a5c74` mô tả mục đích giữ ổn định config hash với giá trị mặc định, tương ứng `src/agent_pentest/execution/live_backend.py:51–58`. Các dấu vết này mạnh hơn lời giải thích về “lý do ban đầu chọn Python” khi chưa có biên bản thiết kế chứng minh động cơ.
