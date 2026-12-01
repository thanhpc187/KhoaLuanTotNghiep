# Onboarding bước 4a — Lệnh `scan`

Chạy từ thư mục gốc repo, dùng `.venv/bin/python`:

```bash
.venv/bin/python -m agent_pentest.onboarding.scan SOURCE WORKDIR OUT_DIR
# ví dụ
.venv/bin/python -m agent_pentest.onboarding.scan /duong/dan/repo work/onb out/onb
```

- `SOURCE`: git URL hoặc thư mục git cục bộ. `WORKDIR`: nơi tạo bản sao cho từng lần chạy (`WORKDIR/<12 hex>`). `OUT_DIR` phải **có sẵn**.
- Cờ tùy chọn (mặc định nằm trong `scan.py`, chủ dự án có thể chỉnh): `--max-files 5000`, `--max-total-bytes 200000000`, `--max-file-bytes 2000000`, `--timeout 120`.
- Chuỗi chạy: **intake → discover → build_pack**. Không gọi LLM, không chạy mã của target.

## Đọc kết quả

- Pack ghi vào `OUT_DIR/<commit 12>-<manifest 12>.pack.json`, tạo một lần duy nhất; nếu file đã có thì báo `PACK_EXISTS` và **không ghi đè**.
- Stdout (khi thành công): `job_state` (`DISCOVERED`), `commit` (12 ký tự), `files_scanned`, mỗi fact một dòng `fact: kind name status path_ref:line`, dòng `flags:`, `unsafe_paths:`, `pack:`.
- `path_ref` lấy từ pack: đường dẫn lạ bị băm thành `unsafe-path-…`, nên đầu ra **không** chứa đường dẫn thô hay văn bản của target.
- Cờ (`flags`) chỉ là cảnh báo; cờ **không** đổi trạng thái fact và không loại bỏ fact.
- Lỗi: stderr in `scan error: CODE` và một dòng `hint:` cố định theo mã; exit code **2**. Thành công: exit code **0**.
- Mã thường gặp: `INVALID_SOURCE`, `CLONE_FAILED`, `TOO_MANY_FILES`, `TOO_LARGE`, `TIMEOUT`, `PACK_EXISTS`, `WRITE_FAILED`.

## Phạm vi đã kiểm chứng
Test: `tests/test_onboarding_scan.py`. Không có test nào chứng minh hành vi trên repo thật ngoài các repo dựng trong `tmp_path`.

## Bổ sung (bước 4a-3)

- `--subdir PATH` chỉ quét các tệp trong một thư mục con; tên pack thêm hậu tố băm của phạm vi nên hai phạm vi khác nhau không đụng `PACK_EXISTS`.
- Mỗi evidence có `role`: `source`, `test`, `example`, `docs`, `unknown` (phân loại theo tên thư mục/tệp, **heuristic**); `unsafe-path-…` luôn là `unknown`.
- Stdout có dòng `scope:` và gộp theo `(kind, name)`: `fact: KIND NAME STATUS roles=... first=PATH_REF:LINE`.
- Nhóm chỉ có evidence ở `test`/`docs` bị ẩn và đếm ở dòng `hidden: N ... (use --all)`; `--all` hiện tất cả.
- `--max-lines N` (mặc định 60) cắt danh sách fact và in `... N more facts (use --max-lines or read the pack)`.
- Pack vẫn giữ **toàn bộ** fact và evidence; chỉ phần tóm tắt trên terminal bị lọc.
