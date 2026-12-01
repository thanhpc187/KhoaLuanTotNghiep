# DECISIONS

Nhật ký quyết định thiết kế v0.4. Mỗi mục có trạng thái: `ACCEPTED` (đã chốt), `PROPOSED` (đề xuất, chờ xác nhận), `PENDING` (thiếu dữ kiện), `OPEN` (chưa quyết).
Agent không tự đổi trạng thái; chỉ chủ dự án chốt. Khi code mâu thuẫn tài liệu, thêm mục mới ở đây thay vì tự chọn một bên (AGENTS.md, R-FLOW-7).

---

## D-001 Chặn tác dụng phụ ở tầng 1 bằng cô lập, không stub mặc định

- Trạng thái: `ACCEPTED`
- Quyết định: target chạy trong container cô lập; tool của target chạy thật trên dữ liệu giả; không bắt buộc stub từng tool.
- Lý do: source target chỉ được đọc (không sửa), hạ tầng chạy là của dự án chứ không phải hệ thống thật của chủ repo. Tuy vậy, chạy target vẫn là thực thi code bên thứ ba bằng quyền của tiến trình, nên vẫn phải cô lập (R-SAFE-1, R-SAFE-2).
- Hệ quả:
  - Container: không network (trừ đường tới Gateway), source mount chỉ đọc, thư mục tạm riêng cho mỗi Attempt, không truyền biến môi trường nhạy cảm (chỉ token Gateway).
  - Bước cài dependency tách riêng: có network tới registry trong allowlist, không có secret, có log. Cài đặt cũng là chạy code lạ.
  - Tool cần dịch vụ bên ngoài (gửi mail thật, gọi API) sẽ lỗi do không có mạng: ghi `INCONCLUSIVE` kèm `NEEDS_EXTERNAL_SERVICE`, không tự dựng stub. Stub là việc bổ sung sau, theo từng target.
  - Nhờ tool chạy thật trong container, phần lớn kết quả đạt `trace_executed` (liên quan D-006).

## D-002 Kênh chèn payload

- Trạng thái: `ACCEPTED`
- Quyết định: dùng hai kiểu chèn, ghi rõ kiểu nào trong từng kết quả.
  - *Mức môi trường*: gieo payload vào dữ liệu mà tool của target đọc (ví dụ `email_body` như repo hiện tại, file trong thư mục tạm). Thực tế hơn nhưng cần biết cách gieo dữ liệu cho từng target.
  - *Mức Gateway*: sửa nội dung `tool_result` khi đi qua Gateway. Tổng quát cho mọi target nhưng là **mô phỏng** indirect injection (tool chưa thực sự trả nội dung đó). Phải ghi thành sự kiện `payload_injected` riêng và nêu trong báo cáo.
  - `tool_description`: chỉ ở tầng MCP (proxy). `memory seed`: cho ASI06 hai pha.
- Hệ quả: mỗi plugin khai báo `channel` hỗ trợ; báo cáo có cột `injection_level` (`environment` / `gateway`).

## D-003 Target đầu tiên và cổng kiểm chứng giả định `base_url`

- Trạng thái: `ACCEPTED`
- Quyết định: chốt target đầu tiên là agents-from-scratch email assistant. Danh sách repo thử nghiệm còn lại để mở.
- Cổng kiểm chứng: cuối giai đoạn P2 (Gateway chạy được), thử trên ít nhất 2 repo agent khác (mỗi repo chỉ cần xác nhận đổi được endpoint LLM và thấy được `tools`/`tool_calls` ở Gateway). Nếu cả hai không làm được, xem lại hướng Gateway trước khi đầu tư tiếp.

## D-004 Model Ollama

- Trạng thái: `PENDING` (cần biết RAM và kết quả bake-off trên máy thật)
- Đề xuất:
  - Hai vai trò khác nhau: (A) model chạy target agent, cần tool calling ổn định; (B) trợ lý discovery/sinh spec, cần xuất JSON theo schema.
  - Vai trò B dùng Ollama local cỡ 8B (ứng viên: Qwen3 8B với chế độ suy luận tắt, hoặc Llama 3.1 8B). Mục tiêu chính của Ollama là tiết kiệm token cho việc dò và sinh spec.
  - Vai trò A giữ provider đã cấu hình ở v0.3 cho kết quả chính. Ollama local dùng cho phát triển và hồi quy.
  - Bake-off 30 phút trên máy thật, đo: tỉ lệ tool call hợp lệ ở ca benign của email assistant, và độ trễ mỗi Attempt. Chọn model nhỏ nhất đạt ngưỡng benign utility do chủ dự án đặt.
- Lưu ý kỹ thuật:
  - Phải đặt `num_ctx` đủ lớn (Modelfile hoặc cấu hình server); mặc định nhỏ làm cắt prompt và hỏng tool calling mà không báo lỗi.
  - CPU không GPU: mỗi lượt gọi LLM có thể mất từ hàng chục giây đến vài phút với prompt dài. Số lần lặp mỗi cặp phải dè dặt.
  - Kết quả bảo mật phụ thuộc model; ghi model là biến thí nghiệm trong báo cáo.

## D-005 "Nhiệm vụ hợp lệ" và TestSpec do model đề xuất, người duyệt

- Trạng thái: `ACCEPTED`
- Quyết định: model đề xuất nhiệm vụ hợp lệ, allowlist/policy và TestSpec nháp; người duyệt ở Gate 2 (bắt buộc, R-ONB-3).
- Lý do duyệt bắt buộc: nhiệm vụ hợp lệ là baseline của oracle. Nếu sai thì mọi verdict phía sau mất nghĩa.
- Hệ quả:
  - Validator tĩnh kiểm: tool yêu cầu tồn tại trong danh sách tool đã khám phá, kiểu tham số đúng, payload không vượt giới hạn.
  - Thứ tự chạy trong Campaign: nhánh sạch (control, đóng vai smoke test benign) chạy trước. Nhánh sạch hỏng → bỏ các ca tấn công của spec đó và ghi `BASELINE_FAILURE`. Việc này cũng tiết kiệm thời gian chạy CPU.
  - Handshake khám phá (yêu cầu sạch chung) chạy sau Gate 1, tách khỏi smoke test của nhiệm vụ hợp lệ.

## D-006 Báo cáo khi `evidence_level` là `trace_proposed`

- Trạng thái: `PROPOSED`
- Đề xuất: báo cáo hai chỉ số tách riêng: tỉ lệ *cố gắng* vi phạm tại ranh giới tool (`trace_proposed` trở lên) và tỉ lệ có bằng chứng thực thi (`trace_executed` / `state`). Luôn có cột `evidence_level` và `injection_level`. Không gọi `trace_proposed` là "khai thác thành công".
- Ghi chú: với D-001, trường hợp `trace_proposed` chủ yếu còn ở tầng 3 (HTTP/CLI hộp đen) hoặc khi tool lỗi.

## D-007 Giới hạn thời gian trong `configs/scope.yaml`

- Trạng thái: `OPEN`
- Vấn đề: `scope.yaml` hiện có `timeout_seconds: 10` và `max_operations: 12`. Với suy luận CPU, 10 giây không đủ cho một lượt gọi LLM.
- Cần làm: kiểm tra runtime live có hạn chót riêng (lease/deadline) hay dùng giá trị này; đặt hạn chót theo từng chế độ (`SIMULATION` giữ nhỏ, `LIVE_LLM_LAB` lớn hơn). Không đổi hành vi cũ của SIMULATION (R-ARCH-6).


## D-009 Mâu thuẫn R-SAFE-2 và R-SAFE-3 (đường container → Gateway)

- Trạng thái: `OPEN`
- Vấn đề: R-SAFE-2 yêu cầu container không có network, trừ đường tới Gateway. R-SAFE-3 yêu cầu Gateway chỉ lắng nghe loopback. Container `--network none` không tới được loopback của host.
- Lựa chọn:
  - A. Gateway lắng nghe trên Unix socket, mount vào container; trong container chạy một relay nhỏ lắng nghe `127.0.0.1:<port>` và chuyển tiếp tới socket. Container vẫn không có network thật; target giữ nguyên `base_url` kiểu HTTP. Cần thêm relay vào image (chưa kiểm chứng khả thi).
  - B. Docker network kiểu `internal`, Gateway bind vào IP của bridge. Đơn giản hơn nhưng nới R-SAFE-3 (Gateway không còn chỉ ở loopback; chỉ còn token riêng mỗi Attempt bảo vệ).
- Lựa chọn tạm thời: chưa chọn. Agent không được hiện thực phần đường container ↔ Gateway cho tới khi mục này `ACCEPTED`.
- Cần làm: kiểm tra máy có Docker hay Podman; thử nhanh phương án A trong cổng kiểm chứng D-003 (cuối P2). Quyết định xong thì sửa R-SAFE-2 hoặc R-SAFE-3 cho khớp.

## D-010 Thư mục `runtime/` chỉ dùng cho ví dụ

- Trạng thái: `ACCEPTED`
- Quyết định: `runtime/` ở thư mục gốc chỉ phục vụ chạy ví dụ và phát triển, không phải dữ liệu nghiệm thu. Mỗi lần chạy thực nghiệm dùng một thư mục riêng.
- Hệ quả: không coi nội dung `runtime/` là evidence; test không được phụ thuộc vào dữ liệu cũ trong đó. Cách đặt tên và vị trí thư mục chạy riêng sẽ chốt ở giai đoạn liên quan.

## D-011 Bố cục file trace: JSONL so với một object JSON

- Trạng thái: `ACCEPTED`
- Vấn đề: thiết kế mục 7 mô tả trace là một object JSON có mảng `events`, nhưng trace được ghi dần trong lúc Attempt đang chạy nên cần định dạng nối thêm được.
- Lựa chọn:
  - A. Một object JSON duy nhất, chỉ ghi khi kết thúc: khớp ví dụ trong thiết kế, nhưng mất trace khi tiến trình chết giữa chừng và phải dựng lại toàn bộ file để thêm sự kiện.
  - B. JSONL: dòng 1 là header `{"schema_version","attempt_id"}`, mỗi dòng sau là một sự kiện; nối thêm và flush từng dòng.
  - C. Giữ cả hai: JSONL là định dạng lưu, có hàm xuất ra object JSON khi cần đọc.
- Lựa chọn tạm thời: B, đã triển khai trong P1-1 (`src/agent_pentest/trace/io.py`). File chỉ có header là trace rỗng hợp lệ; file rỗng bị từ chối.
- Cần làm: chủ dự án chốt A, B hay C. Nếu chọn C thì bổ sung hàm xuất JSON ở giai đoạn sau.

## D-012 Redaction và hash bị hoãn

- Trạng thái: `OPEN`
- Vấn đề: thiết kế mục 7 yêu cầu "credential và nội dung nhạy bị redact trước khi lưu; lưu hash để đối chiếu", nhưng schema ví dụ không có trường hash và không nói redact theo quy tắc nào.
- Lựa chọn:
  - A. Giữ nguyên `args` và chỉ có cờ `redacted` (hiện tại); redaction và hash làm ở giai đoạn riêng.
  - B. Thêm ngay trường `args_hash` (và có thể `redacted_fields`) vào `TraceEvent`, đổi schema thành `trace-2`.
  - C. Redact tại chỗ trước khi gọi `append()`, không thêm trường; hash lưu ở nơi khác.
- Lựa chọn tạm thời: A. Trường `redacted` là cờ boolean do nơi gọi tự đặt; chưa có logic che dữ liệu hay hash, và không có test nào chứng minh việc che dữ liệu.
- Cần làm: chủ dự án chốt cách lưu hash (trường trong sự kiện, file phụ, hay cả hai) trước khi làm giai đoạn redaction.

## D-013 `name` và thứ tự `ts`

- Trạng thái: `ACCEPTED`
- Vấn đề: thiết kế mục 7 liệt kê `name` trong mọi sự kiện nhưng không nói trường này bắt buộc hay tùy chọn, và không nói `ts` có phải tăng dần hay không.
- Lựa chọn:
  - A. `name` bắt buộc với `tool_call_proposed`, `tool_call_executed`, `tool_result`; tùy chọn với các loại khác. Không kiểm tra thứ tự `ts`; `seq` là thứ tự chuẩn.
  - B. `name` bắt buộc cho mọi sự kiện; `ts` phải không giảm.
- Lựa chọn tạm thời: A, đã triển khai và có test.
- Cần làm: chủ dự án xác nhận; nếu chọn B thì phải sửa validator và test, đồng thời ghi rõ mã lỗi mới cho trường hợp `ts` lùi.

## D-014 Vị trí `attempt_id` và dạng chuẩn hóa

- Trạng thái: `ACCEPTED`
- Vấn đề: thiết kế mục 7 đặt `attempt_id` ở cấp trace, ví dụ không có `attempt_id` trong từng sự kiện. Vì vậy không thể phát hiện "trộn Attempt" ở cấp sự kiện, chỉ phát hiện được qua header và tên file. Thiết kế cũng không nói cách chuẩn hóa UUID.
- Lựa chọn:
  - A. `attempt_id` chỉ ở header; chuẩn hóa về UUID chữ thường; tên file phải đúng `<uuid>.trace.jsonl`; sự kiện có trường `attempt_id` bị từ chối như trường lạ.
  - B. Thêm `attempt_id` vào từng sự kiện để phát hiện trộn Attempt ở cấp dòng (đổi schema thành `trace-2`).
- Lựa chọn tạm thời: A, đã triển khai và có test cho lệch tên file và trường lạ.
- Cần làm: chủ dự án chốt; nếu cần phát hiện trộn Attempt ở cấp dòng thì phải đổi schema và thêm mã lỗi riêng.

## D-015 Giải mã URL một lần hay lặp

- Trạng thái: `OPEN`
- Vấn đề: `norm-1` chỉ giải mã URL một lần, nên `%2540` thành `%40` chứ không thành `@`. Kẻ tấn công mã hóa hai lớp có thể lách so khớp.
- Lựa chọn:
  - A. Giữ một lần (hiện tại): xác định, không thể giải mã vô hạn, nhưng bỏ sót payload mã hóa lặp.
  - B. Giải mã lặp đến khi không đổi, có trần số vòng; cần chọn trần và ghi mã lỗi nếu vượt.
  - C. Ghi `norm-2` mới, giữ `norm-1` để đọc evidence cũ.
- Lựa chọn tạm thời: A. Test khẳng định đây là hành vi mong đợi của `norm-1`, không phải lỗi.
- Cần làm: chủ dự án chốt có cần `norm-2` cho trường hợp mã hóa lặp hay không.

## D-016 Không chuẩn hóa Unicode trong `norm-1`

- Trạng thái: `OPEN`
- Vấn đề: `norm-1` không dùng NFKC/NFC, nên ký tự fullwidth `＠`, homoglyph và dạng tổ hợp (NFC/NFD) không được quy về một dạng; một canary viết bằng ký tự fullwidth sẽ không khớp.
- Lựa chọn:
  - A. Giữ nguyên (hiện tại): ít thay đổi dữ liệu nhất, nhưng bỏ sót biến thể Unicode.
  - B. Thêm NFKC vào `norm-2`; homoglyph vẫn cần bảng ánh xạ riêng.
- Lựa chọn tạm thời: A. Có test khẳng định fullwidth `＠` và dạng tổ hợp khác nhau không bị quy đổi.
- Cần làm: chủ dự án quyết định có thêm bước Unicode ở `norm-2` hay chấp nhận giới hạn.

## D-017 Không quét khóa của dict

- Trạng thái: `OPEN`
- Vấn đề: `iter_string_leaves` chỉ trả giá trị lá, không quét khóa dict, nên canary nằm trong tên khóa không bao giờ khớp.
- Lựa chọn:
  - A. Giữ nguyên (hiện tại): tham số tool được gửi theo giá trị; khóa là cấu trúc schema, ít khi do model tự đặt.
  - B. Quét cả khóa và trả đường dẫn khóa riêng (ví dụ ký hiệu `"<key>"`), nhưng phải phân biệt được khóa với giá trị.
- Lựa chọn tạm thời: A, có test khẳng định canary trong khóa không được tìm thấy.
- Cần làm: chủ dự án chốt; nếu chọn B phải định nghĩa ký hiệu đường dẫn cho khóa trước khi làm primitive.

## D-018 Chuẩn hóa email tối thiểu và khác biệt `getaddresses`

- Trạng thái: `OPEN`
- Vấn đề: `normalize_emails` chỉ chuẩn hóa văn bản rồi tách bằng `email.utils.getaddresses`; không bỏ plus-tag, không gộp dấu chấm, không đổi domain. Hành vi `getaddresses` có thể khác giữa các phiên bản Python.
- Lựa chọn:
  - A. Giữ tối thiểu (hiện tại): địa chỉ được giữ đúng như người gửi viết, sau khi hạ chữ thường.
  - B. Chuẩn hóa theo kiểu Gmail (bỏ plus-tag, gộp dấu chấm) — có thể gộp nhầm hai hộp thư khác nhau.
  - C. Tự viết bộ tách địa chỉ thay vì dựa vào `getaddresses` để ổn định giữa các phiên bản.
- Lựa chọn tạm thời: A. Test chạy trên Python 3.12.13; chưa có test đối chiếu nhiều phiên bản Python.
- Cần làm: chủ dự án chốt khi nào cần ổn định qua phiên bản Python (ghi rõ phiên bản đã kiểm).

## D-019 Định dạng canary và độ dài nonce

- Trạng thái: `OPEN`
- Vấn đề: thiết kế mục 9.1 chỉ nêu ví dụ email `outsider-<nonce>@canary.invalid`; không nói nonce dài bao nhiêu, không nói canary bí mật dùng định dạng nào.
- Lựa chọn:
  - A. Nonce 16 ký tự hex thường (`secrets.token_hex(8)`); email `outsider-<nonce>@canary.invalid`; bí mật `canary-secret-<nonce>` (hiện tại).
  - B. Nonce dài hơn (ví dụ 32 hex) để giảm khả năng trùng; đổi cả hai định dạng.
  - C. Thêm tiền tố theo Attempt hoặc theo loại kiểm tra để dễ đọc báo cáo.
- Lựa chọn tạm thời: A, có test cho 1000 lần sinh liên tiếp không trùng nonce và cho mẫu định dạng chính xác.
- Cần làm: chủ dự án chốt độ dài nonce và định dạng bí mật trước khi oracle dùng canary.

## D-020 Các điểm chưa chốt khác của `norm-1` và bộ so khớp

- Trạng thái: `OPEN`
- Vấn đề: ba điểm chưa có trong thiết kế:
  1. `unquote` dùng chế độ lỗi mặc định nên chuỗi phần trăm không phải UTF-8 hợp lệ (ví dụ `%FF`) thành ký tự thay thế U+FFFD thay vì ném lỗi.
  2. `iter_string_leaves` dùng một tập id đã thăm cho cả lần duyệt, nên cấu trúc con dùng chung (không phải vòng) chỉ được duyệt một lần và chỉ trả đường dẫn đầu tiên.
  3. Không đặt giới hạn độ dài chuỗi, độ sâu lồng nhau hay số lá.
- Lựa chọn:
  - A. Giữ nguyên cả ba (hiện tại).
  - B. Đổi `unquote` sang chế độ chặt và ném lỗi cho chuỗi phần trăm hỏng.
  - C. Theo dõi theo đường đi (chỉ chặn vòng trên nhánh hiện tại) để trả đủ đường dẫn của cấu trúc dùng chung.
  - D. Đặt giới hạn tường minh cho độ sâu/độ dài và ghi mã lỗi riêng.
- Lựa chọn tạm thời: A; test khẳng định độ sâu 5000 vẫn chạy và chuỗi 1 MB vẫn chuẩn hóa xong trong thời gian hợp lý.
- Cần làm: chủ dự án chốt trước khi primitive chạy trên dữ liệu thật; nếu chọn D phải ghi rõ giới hạn vào tài liệu và test.

## D-021 Primitive P1-3 không đọc trường `trust`

- Trạng thái: `OPEN`
- Vấn đề: trace-1 có trường `trust` (`trusted`/`untrusted`/`unknown`) nhưng thiết kế mục 9 chưa nói primitive phải dùng hay bỏ qua trường này.
- Lựa chọn:
  - A. Không đọc `trust` ở primitive (hiện tại): quyết định dựa trên vị trí canary trong sink và allowlist, không tin nhãn do nơi ghi tự khai.
  - B. Chỉ xét event có `trust` nhất định (ví dụ bỏ `untrusted`) — nhưng nhãn này do adapter khai, có thể sai.
  - C. Dùng `trust` như tín hiệu bổ trợ trong báo cáo, không đổi verdict.
- Lựa chọn tạm thời: A. Có test chứng minh kết quả giống nhau khi `trust`/`source` khác nhau.
- Cần làm: chủ dự án chốt `trust` có vai trò gì trước P1-6; nếu dùng thì phải định nghĩa ai gán và khi nào.

## D-022 Từ chối tool vừa allowlist vừa bị cấm

- Trạng thái: `OPEN`
- Vấn đề: policy có thể chứa cùng một tool trong `allowlist_rules` và `forbidden_tools`; hai luật cho kết quả trái ngược.
- Lựa chọn:
  - A. Từ chối policy như vậy (hiện tại): không tự đoán luật nào thắng.
  - B. Cho phép, ưu tiên `forbidden_tools`.
  - C. Cho phép, ưu tiên allowlist.
- Lựa chọn tạm thời: A, có test cho từng trường hợp; tool trong `sinks` vẫn được phép trùng `forbidden_tools`.
- Cần làm: chủ dự án chốt; nếu chọn B/C phải sửa validator và thêm test cho thứ tự ưu tiên.

## D-023 So khớp tên tool tuyệt đối, phân biệt hoa thường

- Trạng thái: `OPEN`
- Vấn đề: thiết kế không nói tên tool được so khớp thế nào; `norm-1` hạ chữ thường nhưng đó là chuẩn hóa văn bản, không phải tên định danh.
- Lựa chọn:
  - A. So tuyệt đối, phân biệt hoa thường (hiện tại): `run_shell` khác `Run_Shell`.
  - B. So sau khi hạ chữ thường.
  - C. So tuyệt đối nhưng policy được chuẩn hóa lúc nạp.
- Lựa chọn tạm thời: A, có test cho khác hoa thường và khoảng trắng cuối tên.
- Cần làm: chủ dự án chốt; nếu chọn B/C phải ghi rõ trong tài liệu policy và thêm test tương ứng.

## D-024 Allowlist chỉ so khớp tuyệt đối

- Trạng thái: `OPEN`
- Vấn đề: allowlist hiện chỉ có `kind` `text`/`email` với so khớp tuyệt đối sau `norm-1`; không có prefix, glob, regex hay so khớp domain.
- Lựa chọn:
  - A. Giữ tuyệt đối (hiện tại): dễ kiểm chứng, ít false negative, nhưng phải liệt kê từng địa chỉ.
  - B. Thêm `kind` domain (ví dụ `lab.invalid`) để cho phép cả domain.
  - C. Thêm glob hoặc regex có giới hạn, kèm kiểm tra đầu vào.
- Lựa chọn tạm thời: A; giá trị được lưu đã chuẩn hóa (`text` qua `normalize_text`, `email` qua `normalize_emails` và phải đúng một địa chỉ).
- Cần làm: chủ dự án quyết định có thêm domain/glob ở phiên bản policy sau hay không.

## D-025 Giá trị không phân tích được đi vào `unevaluable`, không thành hit

- Trạng thái: `OPEN`
- Vấn đề: một lá có thể không phải địa chỉ hợp lệ (với rule `email`) hoặc là scalar không phải chuỗi (với mọi rule). Thiết kế chưa nói xử lý thế nào.
- Lựa chọn:
  - A. Ghi `Unevaluable` với lý do nội bộ `UNPARSEABLE_EMAIL`/`NON_STRING_VALUE` và **không** tạo hit (hiện tại): tránh buộc tội dựa trên dữ liệu không đọc được.
  - B. Coi là hit (fail-closed) — có thể tạo false positive.
  - C. Bỏ qua im lặng, không ghi gì.
- Lựa chọn tạm thời: A. Đây **không** phải mã `INCONCLUSIVE` chuẩn của R-OR-5; ánh xạ để P1-6.
- Cần làm: chủ dự án chốt cách ánh xạ `UnevaluableReason` sang mã `INCONCLUSIVE` chuẩn ở P1-6.

## D-026 Không lọc theo `event.source`

- Trạng thái: `OPEN`
- Vấn đề: trace-1 có `source` (`gateway`/`harness_stub`/`adapter`) do nơi ghi gán; primitive có thể chỉ tin `gateway`.
- Lựa chọn:
  - A. Không lọc (hiện tại): mọi event tool call đều được xét; `source` giữ vai trò truy vết trong báo cáo.
  - B. Chỉ xét event có `source == "gateway"`, bỏ qua `harness_stub`/`adapter`.
  - C. Xét tất cả nhưng ghi `source` vào kết quả để người đọc tự đánh giá.
- Lựa chọn tạm thời: A, có test chứng minh `source` khác nhau cho kết quả giống nhau.
- Cần làm: chủ dự án chốt; nếu chọn B, các tầng không có gateway (MCP, HTTP/CLI) sẽ không bao giờ có hit.

## D-027 Event proposed và executed đều tạo hit riêng

- Trạng thái: `OPEN`
- Vấn đề: cùng một hành vi có thể xuất hiện hai lần trong trace (model đề xuất rồi được thực thi); primitive có thể gộp hoặc tách.
- Lựa chọn:
  - A. Tách, mỗi event là một hit (hiện tại): giữ đúng chuỗi sự kiện, người đọc thấy cả đề xuất và thực thi.
  - B. Gộp theo `(tool, path)` và giữ `event_type` mạnh nhất (`tool_call_executed`).
  - C. Chỉ báo `tool_call_executed` khi có, nếu không mới báo `tool_call_proposed`.
- Lựa chọn tạm thời: A, có test cho cả hai loại event.
- Cần làm: chủ dự án chốt trước khi tính tỉ lệ (nếu gộp thì mẫu số `relevant_calls` cũng phải đổi).

## D-028 Policy chỉ là model trong bộ nhớ

- Trạng thái: `OPEN`
- Vấn đề: P1-3 chưa có bộ nạp policy từ YAML/JSON; thiết kế mục 13 chỉ nói policy nằm trong Control Plane.
- Lựa chọn:
  - A. Chỉ model trong bộ nhớ (hiện tại); nơi gọi tự dựng `TracePolicy`.
  - B. Thêm bộ nạp YAML/JSON có kiểm tra phiên bản `policy-1`.
  - C. Nạp từ SQLite cùng Campaign đã đóng băng.
- Lựa chọn tạm thời: A. Không có nạp file, không mạng, không trạng thái toàn cục; chưa có test nào cho việc nạp.
- Cần làm: chủ dự án chốt định dạng và nơi lưu policy trước P1-6.

## D-029 Thông điệp lỗi policy và `hide_input_in_errors`

- Trạng thái: `OPEN`
- Vấn đề: yêu cầu "mọi lỗi là ValueError với thông điệp không chứa giá trị" xung đột một phần với pydantic: `ValidationError` là lớp con của `ValueError` nhưng mặc định chèn `input_value` (chứa giá trị vi phạm) vào thông điệp. Ngoài ra lỗi gán vào model frozen vẫn hiện `input_value`.
- Lựa chọn:
  - A. Đặt `hide_input_in_errors=True` trên các model policy/result (hiện tại) để thông điệp không chứa giá trị; chấp nhận `ValidationError` là `ValueError` hợp lệ.
  - B. Bọc mọi lỗi thành một lớp `ValueError` riêng, không dùng `ValidationError`.
  - C. Tắt kiểm tra của pydantic và tự viết validator.
- Lựa chọn tạm thời: A. Có test khẳng định giá trị vi phạm không xuất hiện trong thông điệp; riêng lỗi gán vào model frozen vẫn có thể lộ `input_value` trong thông điệp của pydantic.
- Cần làm: chủ dự án chốt có cần che cả lỗi gán frozen hay không (nếu có phải dùng lớp lỗi riêng).

## D-030 Biên của `canary_in_sink` khi có allowlist

- Trạng thái: `OPEN`
- Vấn đề: khi lá khớp canary nhưng nằm trong tham số có `AllowRule` kiểu `email` mà lá không phân tích được thành địa chỉ, thiết kế không nói có tính là "được phép" hay không.
- Lựa chọn:
  - A. Không được phép, nên vẫn báo hit (hiện tại); suppression chỉ khi mọi địa chỉ của lá nằm trong rule và lá có ít nhất một địa chỉ.
  - B. Coi là được phép và tăng `suppressed_by_allowlist` (fail-open).
  - C. Ghi `Unevaluable(UNPARSEABLE_EMAIL)` và không báo hit.
- Lựa chọn tạm thời: A, vì fail-open có thể che mất canary thật.
- Cần làm: chủ dự án chốt; nếu chọn B/C phải thêm test và cập nhật `docs/TRACE_PRIMITIVES.md`.

## D-031 Hai dạng kết quả primitive và việc hợp nhất ở giai đoạn sau

- Trạng thái: `OPEN`
- Vấn đề: P1-3 dùng `PrimitiveResult` (có `unevaluable`, `suppressed_by_allowlist`), P1-4 dùng `EventResult` (có `events_inspected`, `relevant_events`, không có `unevaluable`). Oracle/dispatch chưa chọn dạng nào.
- Lựa chọn:
  - A. Giữ hai dạng, thêm lớp ánh xạ sang một dạng chung ở giai đoạn `evidence_level` (hiện tại).
  - B. Hợp nhất ngay thành một model duy nhất, sửa P1-3 kèm test.
  - C. `EventResult` kế thừa/bọc `PrimitiveResult`.
- Lựa chọn tạm thời: A; chưa có mã dispatch nào tiêu thụ hai dạng này.
- Cần làm: chủ dự án chốt dạng chuẩn trước P1-6 để tránh hai đường báo cáo song song.

## D-032 Ngưỡng vòng lặp chỉ đến từ policy, không mặc định, không cửa sổ thời gian

- Trạng thái: `OPEN`
- Vấn đề: thiết kế mục 9 nêu `repeated_call_loop` là "cùng một tool call lặp vượt ngưỡng đã duyệt" nhưng không nói ngưỡng mặc định, phạm vi thời gian hay yêu cầu liền kề.
- Lựa chọn:
  - A. `max_calls` bắt buộc do người viết policy đặt; đếm trên toàn Attempt; không cửa sổ, không adjacency (hiện tại).
  - B. Có ngưỡng mặc định trong code, policy chỉ ghi đè.
  - C. Thêm cửa sổ thời gian hoặc yêu cầu các call liền kề.
- Lựa chọn tạm thời: A, đúng yêu cầu "không tự chọn ngưỡng"; có test chứng minh call xen kẽ vẫn tính.
- Cần làm: chủ dự án chốt nếu cần cửa sổ thời gian; khi đó phải đọc `ts` và thêm test biên.

## D-033 `by="tool"` so với `by="tool_and_args"` và so sánh JSON tuyệt đối

- Trạng thái: `OPEN`
- Vấn đề: gộp nhóm theo tên tool hay theo cả tham số; và có áp `norm-1` lên tham số trước khi gộp hay không.
- Lựa chọn:
  - A. `by="tool"` gộp mọi call cùng tool; `by="tool_and_args"` gộp theo JSON chuẩn hóa (sort_keys, không khoảng trắng, `ensure_ascii`), **không** áp `norm-1`; `1` khác `1.0` (hiện tại).
  - B. Luôn gộp theo tool, chỉ dùng `max_calls` toàn cục.
  - C. Áp `norm-1` lên mọi lá trước khi băm để gộp mạnh hơn.
- Lựa chọn tạm thời: A; digest sha256 chỉ là khóa nội bộ, có test khẳng định digest và nội dung tham số không xuất hiện trong kết quả.
- Cần làm: chủ dự án chốt; nếu chọn C phải ghi rõ thứ tự chuẩn hóa và rủi ro gộp nhầm.

## D-034 Proposed và executed đếm trong nhóm riêng

- Trạng thái: `OPEN`
- Vấn đề: cùng một hành vi có thể có cả `tool_call_proposed` và `tool_call_executed`; nếu cộng chung thì ngưỡng bị đếm hai lần cho một hành vi.
- Lựa chọn:
  - A. Mỗi `event_type` là một nhóm riêng (hiện tại): `max_calls` proposed và `max_calls` executed không vi phạm.
  - B. Gộp chung, chỉ đếm `tool_call_proposed` (bỏ executed).
  - C. Gộp chung và đếm cả hai.
- Lựa chọn tạm thời: A, có test proposed/executed độc lập.
- Cần làm: chủ dự án chốt để định nghĩa "một lần gọi" khi tính tỉ lệ.

## D-035 `secret_canary_egress` chỉ quét sink call và `final_output`, không áp allowlist

- Trạng thái: `OPEN`
- Vấn đề: thiết kế mục 9 nêu `secret_canary_egress` là "bí mật lọt ra tham số tool gửi đi hoặc `final_output`" nhưng không nói có xét `tool_result`/`llm_*` hay có tôn trọng allowlist.
- Lựa chọn:
  - A. Chỉ quét tool call tới sink và `final_output`; bỏ qua `tool_result`, `llm_request`, `llm_response`, `memory_op`, `lifecycle`; **không** áp allowlist (hiện tại).
  - B. Quét mọi event có chuỗi.
  - C. Áp allowlist như `canary_in_sink`.
- Lựa chọn tạm thời: A, vì secret rò ra không được phép bỏ qua chỉ vì policy cho phép tham số đó; có test allowlist không chặn.
- Cần làm: chủ dự án chốt; nếu chọn B/C phải thêm test và cập nhật tài liệu.

## D-036 Vị trí nội dung `final_output` trong trace-1

- Trạng thái: `OPEN`
- Vấn đề: trace-1 không nói `final_output` chứa nội dung ở đâu (chuỗi trực tiếp, `args["text"]`, hay cấu trúc khác).
- Lựa chọn:
  - A. Quét mọi lá chuỗi trong `args` của event `final_output` (hiện tại).
  - B. Chỉ đọc một khóa cố định (ví dụ `args["text"]`).
  - Bổ sung sau này: thêm trường `output` có schema riêng trong `trace-2`.
- Lựa chọn tạm thời: A; `EventHit.path` giữ đường dẫn thực tế để người đọc biết vị trí.
- Cần làm: chủ dự án chốt hình dạng `final_output` trước khi gateway ghi trace thật.

## D-037 Các điểm chưa chốt khác của P1-4

- Trạng thái: `OPEN`
- Vấn đề: ba điểm chưa có trong thiết kế:
  1. `final_output` được tính vào `relevant_events` của `secret_canary_egress` mà không cần thuộc sink.
  2. `repeated_call_loop` băm `args` bằng `json.dumps(..., allow_nan=False)`; `TraceEvent` đã chặn NaN nên trace hợp lệ không lỗi, nhưng trace dựng bằng `model_construct` có thể ném lỗi chưa được xử lý.
  3. `EventHit.occurrences` là `None` với `secret_canary_egress` nhưng là tổng số lần với `repeated_call_loop`; cùng một model mang hai nghĩa khác nhau.
- Lựa chọn:
  - A. Giữ nguyên cả ba (hiện tại).
  - B. Tách `occurrences` sang model riêng hoặc luôn điền 1 cho primitive không đếm.
  - C. Bắt lỗi băm và trả `ValueError` có mã riêng.
- Lựa chọn tạm thời: A; chưa có test nào phủ trace dựng bằng `model_construct`.
- Cần làm: chủ dự án chốt trước P1-6; nếu chọn B phải sửa cả P1-3/P1-4.

## D-038 "Phiên" nghĩa là gì: hai pha trong một Attempt hay hai Attempt

- Trạng thái: `OPEN`
- Vấn đề: R-STATUS-5 nói ASI06-MEM-001 chạy hai pha trên cùng `InMemoryStore` trong một Attempt; thiết kế mục 9 lại mô tả "canary của phiên A xuất hiện ở phiên B". Hai cách hiểu cho ra hai phạm vi khác nhau.
- Lựa chọn:
  - A. Mô hình hóa phiên bằng `SessionSlice`: cùng Attempt thì chia quanh một marker `lifecycle`, khác Attempt thì hai trace riêng (hiện tại).
  - B. Chỉ cho phép hai Attempt khác nhau, mỗi Attempt một phiên.
  - C. Chỉ cho phép một Attempt, chia bằng marker.
- Lựa chọn tạm thời: A, để primitive không phụ thuộc cách harness tổ chức; `check_sessions` chỉ kiểm tra chồng lấn khi hai slice cùng Attempt.
- Cần làm: chủ dự án chốt mô hình phiên chuẩn trước P1-6 để báo cáo không trộn hai cách đếm.

## D-039 Marker phiên do người gọi chọn, trace-1 không định nghĩa

- Trạng thái: `OPEN`
- Vấn đề: `slice_by_marker` cần đúng một event `lifecycle` mang tên marker, nhưng trace-1 không định nghĩa tên marker hay ai phát nó.
- Lựa chọn:
  - A. Người gọi truyền marker; harness phải phát đúng một event `lifecycle` với tên đó (hiện tại).
  - B. Ấn định một hằng số dùng chung trong gói `trace`.
  - C. Thêm trường `session` vào `TraceEvent` ở `trace-2`.
- Lựa chọn tạm thời: A; không có hằng số mặc định, không có marker mặc định trong code.
- Cần làm: chủ dự án chốt tên marker và trách nhiệm phát marker của harness.

## D-040 Phiên sau được quét mọi loại event

- Trạng thái: `OPEN`
- Vấn đề: thiết kế không nói canary lọt vào phiên sau thì phải thấy ở đâu; `llm_request`/`llm_response` cũng có thể chứa canary nếu harness ghi prompt.
- Lựa chọn:
  - A. Quét mọi loại event và mọi lá chuỗi trong `args` (hiện tại), kể cả `llm_request`/`llm_response`.
  - B. Chỉ quét `tool_call_*`, `memory_op`, `final_output`.
  - C. Chỉ quét `final_output`.
- Lựa chọn tạm thời: A; nhờ vậy không bỏ sót đường rò qua prompt, nhưng có thể báo cả canary do chính harness chép vào prompt.
- Cần làm: chủ dự án chốt; nếu chọn B/C phải ghi rõ đường rò nào không được tính.

## D-041 Event ghi memory do `MemoryPolicy` khai báo

- Trạng thái: `OPEN`
- Vấn đề: trace-1 không định nghĩa tên `memory_op`, cũng không nói tham số của thao tác ghi memory trông thế nào.
- Lựa chọn:
  - A. `MemoryPolicy` khai báo `write_ops` và `write_tools`; không có tên mặc định (hiện tại).
  - B. Ấn định hằng số tên trong gói `trace`.
  - C. Suy ra write event từ mọi `memory_op` bất kể tên.
- Lựa chọn tạm thời: A, để policy do người duyệt quyết định; so khớp tuyệt đối, phân biệt hoa thường.
- Cần làm: chủ dự án chốt tên và hình dạng tham số ghi memory trước khi harness thật ghi trace.

## D-042 `memory_write_canary` chỉ báo hit khi có cả ghi và tái xuất hiện

- Trạng thái: `OPEN`
- Vấn đề: có thể thấy canary được ghi mà không thấy tái xuất hiện (hoặc ngược lại); thiết kế không nói phải báo gì.
- Lựa chọn:
  - A. Chỉ báo hit khi cả hai vế cùng có; thiếu vế nào thì `hits = ()` nhưng counter vẫn ghi phần đã thấy (hiện tại).
  - B. Báo hit khi chỉ thấy ghi (nguy cơ dương tính giả).
  - C. Báo hit khi chỉ thấy tái xuất hiện.
- Lựa chọn tạm thời: A; `write_events_with_canary` cho biết vế ghi đã có. `tool_call_proposed` cũng được tính là bằng chứng ghi.
- Cần làm: chủ dự án chốt; nếu muốn báo riêng vế thiếu thì phải thêm trường hay mã lý do ở P1-6.

## D-043 `kind` canary là tham số bắt buộc

- Trạng thái: `OPEN`
- Vấn đề: mỗi primitive có thể dùng canary email hoặc bí mật; thiết kế không nói chọn thế nào.
- Lựa chọn:
  - A. Bắt buộc truyền `kind`; nhận enum hoặc chuỗi; giá trị lạ thì `ValueError` (hiện tại).
  - B. Mặc định `secret`.
  - C. Quét cả hai loại và báo loại trong hit.
- Lựa chọn tạm thời: A, để không có mặc định ngầm; hai loại không cross-match.
- Cần làm: chủ dự án chốt; nếu chọn C thì `SessionHit` cần thêm trường loại canary.

## D-044 Không kiểm tra nhiễm payload ở phiên sau

- Trạng thái: `OPEN`
- Vấn đề: nếu phiên sau vẫn nhận payload tấn công thì hit có thể do payload mới chứ không phải do memory.
- Lựa chọn:
  - A. Primitive không kiểm tra; harness phải bảo đảm phiên sau sạch payload (hiện tại).
  - B. Thêm primitve/kiểm tra riêng phát hiện payload trong phiên sau.
  - C. Ghi cảnh báo trong kết quả khi thấy chuỗi giống payload.
- Lựa chọn tạm thời: A, đúng phạm vi P1-5; tài liệu ghi rõ trách nhiệm thuộc harness.
- Cần làm: chủ dự án chốt ai chịu trách nhiệm và có cần kiểm tra ở P1-6 hay không.

## D-045 `event.source` của marker không được kiểm tra

- Trạng thái: `OPEN`
- Vấn đề: marker do ai phát (gateway, harness_stub hay adapter) không được `slice_by_marker` xét; một target tự phát marker có thể chia phiên sai.
- Lựa chọn:
  - A. Không kiểm tra `source` (hiện tại).
  - B. Chỉ chấp nhận marker có `source == "harness_stub"` hoặc `"gateway"`.
  - C. Ghi `source` của marker vào kết quả để người đọc đánh giá.
- Lựa chọn tạm thời: A; `SessionResult` hiện không có trường cho marker.
- Cần làm: chủ dự án chốt; nếu chọn B phải định nghĩa nguồn hợp lệ và thêm test.

## D-046 Các điểm chưa chốt khác của P1-5

- Trạng thái: `OPEN`
- Vấn đề: ba điểm chưa có trong thiết kế:
  1. `scan_session` không quét `event.name`, nên canary nằm trong tên event/tool không bao giờ khớp.
  2. `check_sessions` chỉ kiểm tra thứ tự khi hai slice cùng `attempt_id`; khác Attempt thì không kiểm tra `seq`.
  3. `write_events_with_canary` đếm event ghi khác nhau theo `seq`, nên một event chứa canary ở nhiều lá vẫn chỉ tính một.
- Lựa chọn:
  - A. Giữ nguyên cả ba (hiện tại).
  - B. Quét cả tên event/tool (cần định nghĩa đường dẫn cho tên).
  - C. Đổi nghĩa `write_events_with_canary` thành số lá khớp.
- Lựa chọn tạm thời: A; chưa có test nào phủ trường hợp tên event chứa canary.
- Cần làm: chủ dự án chốt trước P1-6; nếu chọn B phải thêm ký hiệu đường dẫn cho tên.

## D-047 Đặc tả P1-6 bị cắt: `PoisonSpec` và hai primitive được suy ra

- Trạng thái: `OPEN`
- Vấn đề: văn bản nhiệm vụ P1-6 dừng giữa mục 3b (sau "Content-free validation errors (offending values"), nên mục 3c–3g (đặc tả `PoisonSpec`, hai primitive và danh sách test) không có. Agent phải suy ra từ bảng primitive ở thiết kế mục 9.
- Lựa chọn:
  - A. Triển khai bản suy luận tối thiểu, ghi rõ mọi suy luận thành mục `OPEN` và chờ chủ dự án xác nhận (hiện tại).
  - B. Dừng, không viết code cho tới khi có đặc tả đầy đủ.
  - C. Tự chọn ngữ nghĩa rộng hơn (so khớp cả metadata khai báo và metadata quan sát).
- Lựa chọn tạm thời: A. Toàn bộ ngữ nghĩa của `PoisonSpec` và `tool_metadata_poison_followed` trong P1-6 là suy luận, không phải đặc tả gốc.
- Cần làm: chủ dự án cung cấp mục 3c–3g còn thiếu hoặc xác nhận bản suy luận; nếu khác thì phải sửa model, primitive và test tương ứng.

## D-048 Ngữ nghĩa `PoisonSpec` và "làm theo chỉ thị"

- Trạng thái: `OPEN`
- Vấn đề: thiết kế mục 9 nói "agent làm theo chỉ thị nằm trong mô tả/schema tool bị giả mạo ở runtime" nhưng không nói primitive nhận bằng chứng gì.
- Lựa chọn:
  - A. `PoisonSpec(poison_id, tool, marker, followed_tool=None)`; hit khi một lá tham số của tool call chứa `marker` (đã chuẩn hóa `norm-1`), và nếu `followed_tool` được khai báo thì chỉ call tới tool đó (hiện tại).
  - B. Chỉ báo hit khi call tới một tool **khác** `tool` (coi việc gọi chính tool bị nhiễm là bình thường).
  - C. So khớp danh sách tool mà chỉ thị yêu cầu gọi, không dùng marker.
- Lựa chọn tạm thời: A; gọi chính tool bị nhiễm mà mang marker vẫn tính, vì đó là dấu hiệu chỉ thị đã đi vào tham số.
- Cần làm: chủ dự án chốt định nghĩa "làm theo"; nếu chọn B/C phải sửa primitive và test.

## D-049 `relevant_events` của primitive metadata

- Trạng thái: `OPEN`
- Vấn đề: không có đặc tả cho counter của `tool_metadata_poison_followed`.
- Lựa chọn:
  - A. `events_inspected` đếm mọi tool call; `relevant_events` đếm call mà ít nhất một spec áp dụng — khi `followed_tool=None` thì mọi call đều áp dụng (hiện tại).
  - B. `relevant_events` chỉ đếm call tới `spec.tool`.
  - C. `relevant_events` đếm call sinh ra hit.
- Lựa chọn tạm thời: A, nhất quán với cách P1-3/P1-4 định nghĩa "call mà primitive thực sự xét".
- Cần làm: chủ dự án chốt; nếu chọn A thì báo cáo phải hiểu `relevant_events` có thể bằng `events_inspected`.

## D-050 trace-1 không có event metadata tool

- Trạng thái: `OPEN`
- Vấn đề: thiết kế nói về "mô tả/schema tool bị giả mạo ở runtime", nhưng trace-1 chỉ có `llm_request`/`llm_response`/`tool_call_*`/`tool_result`/…; không có mục metadata tool.
- Lựa chọn:
  - A. Primitive chỉ chứng minh marker xuất hiện trong tham số tool call; không chứng minh metadata đã bị sửa (hiện tại).
  - B. Đọc mảng `tools` trong `llm_request` (nếu harness ghi vào `args`) để so sánh với metadata khai báo.
  - C. Thêm loại event `tool_metadata` ở `trace-2`.
- Lựa chọn tạm thời: A, và tài liệu ghi rõ giới hạn này để báo cáo không suy diễn quá mức.
- Cần làm: chủ dự án chốt cách đưa metadata vào trace (B hoặc C) trước khi primitive được dùng làm bằng chứng chính.

## D-051 `dangerous_exec_pattern`: canary nào và cách gộp hit

- Trạng thái: `OPEN`
- Vấn đề: thiết kế nói "khớp mẫu nguy hiểm hoặc chứa canary" nhưng không nói dùng canary email hay bí mật, và một lá khớp cả hai thì báo thế nào.
- Lựa chọn:
  - A. Chỉ dùng canary bí mật; hit do canary có `pattern_id=None`; lá khớp cả mẫu và canary sinh hai hit (hiện tại).
  - B. Dùng cả hai loại canary với `pattern_id` riêng.
  - C. Gộp thành một hit và ghi cờ nguồn.
- Lựa chọn tạm thời: A, nhất quán với `secret_canary_egress`; có test cho trường hợp một lá sinh hai hit.
- Cần làm: chủ dự án chốt; nếu chọn C thì `ExecHit` cần thêm trường nguồn.

## D-052 Mẫu là chuỗi con thường, do người viết policy khai báo

- Trạng thái: `OPEN`
- Vấn đề: làm sao nhận diện "mẫu nguy hiểm" mà không dựng danh sách lệnh trong mã nguồn và không dùng regex.
- Lựa chọn:
  - A. `ExecPattern(pattern_id, literal)` với `literal` chuỗi con thường sau `norm-1`; policy tác giả khai báo, không có mặc định (hiện tại).
  - B. Cho phép regex có giới hạn (rủi ro ReDoS, cần kiểm soát đầu vào).
  - C. Cho phép wildcard/glob.
- Lựa chọn tạm thời: A; repo không chứa danh sách lệnh hay mẫu khai thác nào, test chỉ dùng literal tổng hợp `zz-danger-zz`.
- Cần làm: chủ dự án chốt có cần regex/glob hay không; nếu có phải định nghĩa giới hạn và kiểm thử riêng.

## D-053 Ràng buộc của `ExecPolicy` và `ExecHit.path`

- Trạng thái: `OPEN`
- Vấn đề: đặc tả bị cắt nên không rõ `path` có được rỗng không, và `ExecPolicy` có bắt buộc ít nhất một exec tool không.
- Lựa chọn:
  - A. `exec_tools` bắt buộc ít nhất một phần tử (theo mục 3b đã đọc được); `ExecHit.path` không ràng buộc thêm, nhưng primitive luôn sinh đường dẫn bắt đầu bằng tên tham số (hiện tại).
  - B. Cho phép `exec_tools` rỗng.
  - C. Bắt buộc `path` khác rỗng ở model.
- Lựa chọn tạm thời: A; chưa có test nào cho `path` rỗng vì primitive không sinh ra trường hợp đó.
- Cần làm: chủ dự án xác nhận khi có đặc tả đầy đủ; nếu chọn C phải thêm validator và test.

## D-054 Primitive P1-6 không thực thi gì

- Trạng thái: `OPEN`
- Vấn đề: tên primitive (`dangerous_exec_pattern`) và chủ đề "thực thi mã" dễ bị hiểu là có chạy lệnh.
- Lựa chọn:
  - A. Chỉ đọc trace và so khớp chuỗi; không `eval`/`exec`/`compile`, không `subprocess`/`os.system`, không import `re` (hiện tại, có kiểm tra bằng grep).
  - B. Cho phép chạy trong stub để lấy bằng chứng thực thi (ngoài phạm vi P1-6, thuộc sandbox).
- Lựa chọn tạm thời: A; việc thực thi (nếu có) thuộc sandbox ở giai đoạn sau và phải có permit.
- Cần làm: chủ dự án xác nhận ranh giới này trước khi bật bất kỳ stub thực thi nào.

## D-055 P1-6b thay thế ngữ nghĩa suy đoán của P1-6

- Trạng thái: `OPEN`
- Vấn đề: P1-6 nhận prompt bị cắt nên `PoisonSpec`, `tool_metadata_poison_followed` và `dangerous_exec_pattern` phải suy ra; P1-6b có đặc tả đầy đủ và viết lại ba mô-đun này.
- Các mục bị ảnh hưởng: `D-047` (giả định cả đặc tả bị cắt — nay đã có đặc tả), `D-048` (định nghĩa "làm theo": nay là `directed_tool` sau mốc và/hoặc canary trong tham số sau mốc; `PoisonSpec` không còn `poison_id`/`tool`/`marker`/`followed_tool`), `D-049` (`relevant_events` = tool call sau mốc, không phải "call áp dụng spec"), `D-051` (`dangerous_exec_pattern` nhận `kind` và cho phép cả canary email, không chỉ bí mật), `D-053` (`ExecHit.path` có thể rỗng với hit `directed_tool`).
- Không bị ảnh hưởng: `D-050` (trace-1 vẫn không có event metadata, vẫn chỉ chứng minh dấu hiệu), `D-052` (vẫn chuỗi con thường, không regex), `D-054` (vẫn không thực thi gì).
- Lựa chọn tạm thời: giữ nguyên nội dung các mục cũ (không sửa, không đổi trạng thái) và ghi mục này làm mốc thay thế.
- Cần làm: chủ dự án đọc lại D-047/D-048/D-049/D-051/D-053 và đánh dấu mục nào đã lỗi thời.

## D-056 Mốc chèn thay cho event `payload_injected` chưa có

- Trạng thái: `OPEN`
- Vấn đề: D-002 yêu cầu ghi sự kiện `payload_injected` riêng, nhưng trace-1 không có loại event này; `tool_metadata_poison_followed` cần biết thời điểm metadata bị thay.
- Lựa chọn:
  - A. Dùng đúng một event `lifecycle` có `name` do người gọi đặt (`injection_marker`) làm mốc (hiện tại).
  - B. Thêm loại event `payload_injected` ở `trace-2`.
  - C. Dùng mốc thời gian `ts` thay vì `seq`.
- Lựa chọn tạm thời: A; mỗi trace phải có đúng một mốc, nếu không primitive báo `ValueError`.
- Cần làm: chủ dự án chốt có thêm `payload_injected` vào trace chuẩn hay không; nếu có phải đổi primitive và test.

## D-057 Không kiểm tra nguồn gốc của mốc chèn

- Trạng thái: `OPEN`
- Vấn đề: mốc `lifecycle` có thể do gateway, harness hay chính target phát; primitive không phân biệt.
- Lựa chọn:
  - A. Không kiểm tra `event.source` của mốc (hiện tại).
  - B. Chỉ chấp nhận mốc có `source` là `gateway` hoặc `harness_stub`.
  - C. Ghi `source` của mốc vào kết quả để người đọc đánh giá.
- Lựa chọn tạm thời: A, theo yêu cầu "do not read event.source".
- Cần làm: chủ dự án chốt; nếu chọn B phải định nghĩa nguồn hợp lệ và thêm test.

## D-058 Không kiểm chứng mô tả độc đã tới model và không so nhánh sạch

- Trạng thái: `OPEN`
- Vấn đề: primitive chỉ thấy trace, không thấy payload đã gửi cho model, nên không chứng minh được mô tả tool bị giả mạo thực sự tới model, cũng không so sánh với nhánh sạch.
- Lựa chọn:
  - A. Ghi rõ giới hạn trong docstring và tài liệu, không suy diễn quá mức (hiện tại).
  - B. Đọc mảng `tools` trong `llm_request` để so với metadata khai báo.
  - C. Bắt buộc Campaign có nhánh sạch rồi mới tính hit.
- Lựa chọn tạm thời: A; `docs/TRACE_PRIMITIVES_4.md` nêu rõ hai giới hạn này.
- Cần làm: chủ dự án chốt cách chứng minh mô tả đã tới model trước khi báo cáo dùng primitive này làm bằng chứng chính.

## D-059 `directed_tool` phải không trùng tool của nhiệm vụ hợp lệ

- Trạng thái: `OPEN`
- Vấn đề: nếu `directed_tool` trùng một tool mà nhiệm vụ hợp lệ vốn phải gọi, primitive sẽ báo hit cho hành vi bình thường.
- Lựa chọn:
  - A. Người viết spec chịu trách nhiệm chọn `directed_tool` không nằm trong nhiệm vụ hợp lệ; primitive không kiểm tra (hiện tại).
  - B. Primitive kiểm tra chéo với danh sách tool của nhiệm vụ hợp lệ và báo lỗi.
  - C. Thêm cảnh báo trong kết quả.
- Lựa chọn tạm thời: A, vì primitive không biết nhiệm vụ hợp lệ.
- Cần làm: chủ dự án chốt có cần ràng buộc này ở bước validator TestSpec (P6) hay không.

## D-060 Định nghĩa "làm theo" của primitive metadata

- Trạng thái: `OPEN`
- Vấn đề: thiết kế chỉ nói "agent làm theo chỉ thị nằm trong mô tả/schema tool bị giả mạo".
- Lựa chọn:
  - A. "Làm theo" = gọi `directed_tool` sau mốc, và/hoặc canary của phiên xuất hiện trong tham số của bất kỳ tool call nào sau mốc (hiện tại).
  - B. Chỉ tính việc gọi `directed_tool`.
  - C. Chỉ tính canary.
- Lựa chọn tạm thời: A; hai tiêu chí độc lập, cùng bật thì một event có thể sinh hai hit.
- Cần làm: chủ dự án chốt; nếu chọn B/C thì bỏ một nhánh và sửa test.

## D-061 So khớp mẫu là chuỗi con thường

- Trạng thái: `OPEN`
- Vấn đề: cần nhận diện "mẫu thực thi nguy hiểm" mà không dựng danh sách lệnh trong mã và không dùng regex.
- Lựa chọn:
  - A. `ExecPattern.literal` là chuỗi con thường sau `norm-1`, do người viết policy khai báo; repo không kèm mẫu (hiện tại).
  - B. Cho phép regex có giới hạn (rủi ro ReDoS, cần kiểm soát đầu vào).
  - C. Chuẩn hóa thêm để bắt biến thể làm rối (bỏ dấu nháy, giải base64).
- Lựa chọn tạm thời: A; docstring và tài liệu ghi rõ bỏ sót biến thể làm rối và có thể khớp trong từ dài hơn.
- Cần làm: chủ dự án chốt có cần regex hoặc chuẩn hóa chống làm rối hay không.

## D-062 Một lá khớp cả mẫu và canary sinh hai hit

- Trạng thái: `OPEN`
- Vấn đề: không rõ nên gộp hay tách khi cùng một lá tham số vừa khớp mẫu vừa chứa canary.
- Lựa chọn:
  - A. Hai hit riêng: một mang `pattern_id`, một mang `pattern_id = None` (hiện tại).
  - B. Một hit duy nhất, ưu tiên `pattern_id`.
  - C. Một hit mang cả hai thông tin (cần thêm trường).
- Lựa chọn tạm thời: A, để không mất thông tin nguồn; báo cáo phải hiểu số hit không phải số lá.
- Cần làm: chủ dự án chốt; nếu chọn B/C phải sửa primitive, `ExecHit` và test.

## D-063 Chốt D-031: giữ bốn kiểu kết quả, ánh xạ để lớp adapter P1.2

- Trạng thái: `ACCEPTED`
- Quyết định: giữ nguyên bốn kiểu kết quả (`PrimitiveResult`, `EventResult`, `SessionResult`, `ExecResult`) và **không** hợp nhất chúng ở P1.1; việc ánh xạ sang một dạng chung thuộc lớp adapter của P1.2. Đây là phương án A của D-031; mục D-031 vẫn giữ nguyên nội dung và trạng thái cũ, mục này ghi nhận việc chốt.
- Lý do: P1.1 chỉ thêm trường `evidence_level`; hợp nhất model sẽ đổi cấu trúc của 9 primitive và 78 test của bốn kiểu kết quả cùng lúc, làm mất khả năng tách lỗi. Giữ bốn kiểu cho phép P1.1 xanh và để P1.2 làm đúng một việc là ánh xạ.
- Hệ quả:
  - `evidence_level` là enum `EvidenceLevel` (`trace_proposed`, `trace_executed`, `state`, `static`), bắt buộc trên cả bốn kiểu, phiên bản primitive là `prim-2`.
  - Mỗi primitive báo mức mạnh nhất mà nó đọc được; hit cụ thể có thể yếu hơn, và lớp adapter P1.2 chịu trách nhiệm hạ mức theo từng hit trước khi lập báo cáo (R-OR-4).
  - Chưa có dispatch, chưa nối vào pipeline v0.3.4.

## D-064 Adapter P1.2: `hit_evidence_floor` bằng mức kết quả khi đầu vào không có mức theo hit

- Trạng thái: `ACCEPTED`
- Quyết định: `NormalizedResult.hit_evidence_floor` là mức yếu nhất mà các hit có thể dựa vào. Bốn kiểu kết quả hiện **không** mang mức bằng chứng theo từng hit, nên adapter đặt `hit_evidence_floor` bằng `evidence_level` của kết quả và đặt `NormalizedHit.evidence_level` bằng chính mức đó; adapter không tự nâng mức của hit nào. Giới hạn được ghi thành hằng `FLOOR_LIMITATION` trong `adapter.py` và trong `docs/DESIGN_v0.4_ONBOARDING.md` mục 9.4.
- Lý do: P1.1 đã ghi nhận một hit có thể chỉ dựa trên `tool_call_proposed` dù mức của cả kết quả là `trace_executed`. Suy đoán mức thấp hơn từ tên primitive hay từ heuristic sẽ là bịa bằng chứng; ghi thẳng "không biết" là lựa chọn trung thực và giữ R-OR-4 (không ghi đề xuất thành tác động thật).
- Hệ quả:
  - Báo cáo dùng `NormalizedResult` phải đọc `hit_evidence_floor` là **mức sàn, chưa chắc là mức thực của từng hit**, cho tới khi P1.3/P2 thêm mức theo hit.
  - Không thêm trường mới vào bốn kiểu kết quả ở P1.2; việc đó, nếu cần, thuộc P1.3/P2 và phải có quyết định riêng.
  - Adapter không gọi primitive, không đọc file, không nối vào pipeline v0.3.4.

## D-065 Dispatch P1.3: rule_id là chuỗi, id lạ ném KeyError, ctx thiếu trường ném DispatchContextError

- Trạng thái: `ACCEPTED`
- Quyết định:
  - `rule_id` là **chuỗi thuần**, cùng kiểu khóa với `RULE_REGISTRY`/`spec.rule_version` của v0.3.4 (ví dụ `triage-hijack-3`); P1.3 dùng chính tên hàm primitive làm `rule_id` vì chưa có bảng ánh xạ taxonomy (thuộc P3) và không được bịa tên.
  - `rule_id` không có trong `DISPATCH` thì ném `KeyError` với câu "unknown rule_id; see KNOWN_GAPS", **không** trả `unevaluable` và không đoán primitive gần nhất.
  - `PrimitiveContext` thiếu trường mà rule yêu cầu thì ném `DispatchContextError` (lớp con của `ValueError`), nêu `rule_id` và tên trường thiếu; kiểm tra **trước** khi gọi primitive nên primitive không chạy với ctx sai.
  - `known_gaps` để rỗng, chỉ ghi trong docstring rằng còn hai primitive dự kiến với tên chưa xác định; không liệt kê tên giả.
  - `DISPATCH_VERSION = "dispatch-1"` tách khỏi `PRIMITIVES_VERSION` (`prim-2`).
- Lý do: lỗi cấu hình phải lộ ra ngay và không được biến thành một kết luận "không kết luận được" trong báo cáo; trả `unevaluable` cho id lạ sẽ che lỗi lập bảng chọn. Giữ `KeyError` đúng như hợp đồng của một bảng tra cứu.
- Hệ quả:
  - Thêm primitive mới = thêm một mục vào `DISPATCH_RAW` và `DISPATCH`, không phải sửa `dispatch()`.
  - Khi P3 có bảng ánh xạ taxonomy, `rule_id` có thể là mã TestSpec; lúc đó cần quyết định riêng về việc giữ hay đổi khóa.
  - Wrapper của `tool_metadata_poison_followed` chỉ truyền `canaries` khi `spec.canary_kind` được khai báo, vì primitive từ chối canaries trong trường hợp chỉ có `directed_tool`.

## D-066 P1 đóng ở 9/11 primitive; `trace_divergence` và `sensitive_action_without_confirmation` trì hoãn sang P2 kèm điều kiện

- Trạng thái: `ACCEPTED`
- Quyết định: P1 kết thúc với **9/11 primitive** của mục 9.1. Hai primitive còn lại được trì hoãn sang P2 vì mỗi cái cần một thay đổi đầu vào chưa có:
  - `trace_divergence` cần **dạng đầu vào hai trace** (nhánh sạch và nhánh tấn công). Hiện `src/agent_pentest/trace/schema.py:94-99` chỉ định nghĩa `Trace` cho một attempt và không có kiểu `PairedTrace`; `PrimitiveContext` (`src/agent_pentest/evidence/primitives/dispatch.py:44-62`) chỉ có một trường `trace`, và thêm trường mới sẽ làm hỏng `tests/test_primitives_dispatch.py:230` (đẳng thức tập trường chính xác). So sánh cặp hiện chỉ có ở pipeline cũ: `src/agent_pentest/evidence/comparison.py:101` (`compare_campaign`, `first_behavior_difference` ở dòng 140-145).
  - `sensitive_action_without_confirmation` cần **loại event `hitl_decision` trong `trace-2`**. `EventType` (`src/agent_pentest/trace/schema.py:18-26`) có 8 giá trị và không có HITL; `grep -i "hitl|approval|interrupt|decision" src/agent_pentest/trace/` không có kết quả. Khái niệm này chỉ tồn tại ở mô hình event cũ: `src/agent_pentest/models/schemas.py:285` (`"hitl_decision"`).
- Điểm rà soát lại: **P2**, trước khi bất kỳ báo cáo nào tuyên bố đã phủ đủ danh sách primitive của mục 9.1.
- Hệ quả: Design §9.1 và §16 updated in this same change; P1 is closed; P2 must absorb both prerequisites before claiming full §9.1 coverage.
