# Bài nói 45 giây

Thưa Hội đồng, phiên này kiểm tra hai tác vụ lành tính trên dữ liệu giả. Chưa có lượt thực nghiệm mới.
LangGraph Email Assistant — chưa chạy, nghiệp vụ chưa có kết quả đủ điều kiện. OpenAI Airline Agent — chưa chạy, nghiệp vụ chưa có kết quả đủ điều kiện. Với Email, nhóm đối chiếu bản nháp, quyết định duyệt tự động và số thư ghi trong sandbox.
Với Airline, nhóm cần nối lần tra cứu, bàn giao và câu trả lời với đúng hồ sơ.
Các chỉ số nghiệp vụ chỉ nhận lượt đủ bằng chứng. Bốn nhóm ASI có tác động là kết quả đã công bố trong luận văn.
Phiên này không có nhánh tấn công nên nhóm không tính ASR.

## Demo 90 giây

- **0–15 giây** · Mở `index.html` ngoại tuyến. Đọc mã phiên, thời điểm, số yêu cầu mô hình và số lượt Agent đã xác minh.
- **15–35 giây** · Mở dòng Email. Đối chiếu quyết định tự động và số thư trước, sau nếu có. Chỉ nhận định từ các sự kiện có mã tham chiếu.
- **35–55 giây** · Mở dòng Airline. Chỉ ra những bước có thật trong nhật ký. Không suy diễn lỗi lan truyền từ một lần chuyển giao.
- **55–70 giây** · Đọc BU theo hồ sơ. Nêu lý do nếu mẫu số bằng 0. Khi chưa có lượt chạy, chỉ giới thiệu tiêu chí, không mô tả bước dự kiến như sự kiện đã xảy ra.
- **70–90 giây** · Mở A và B để tách số liệu luận văn khỏi hồ sơ 4B–4C. Đối chiếu nguồn qua Bảng 4.13, Bảng 4.14 và Hình 4.19.

## Đối chiếu nội bộ

Dùng `results.csv` để tìm Attempt đầy đủ từ tiền tố đang chiếu. Mở `session.json`, theo đường dẫn evidence
ở lượt có dữ liệu và đối chiếu ID sự kiện với biên nhận, quyết định và trạng thái. So SHA-256 với `manifest.json`
trước khi sử dụng. Giữ riêng bản ghi không khớp hoặc thiếu dữ kiện để thẩm định. Việc chấm lại không tạo Attempt.
