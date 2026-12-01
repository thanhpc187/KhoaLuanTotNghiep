# Onboarding bước 1 — Intake

Trạng thái: đã triển khai `JobState`, hàm `transition` duy nhất, và `intake` (P0/P1 onboarding, bước 1). Có test cho từng quy tắc dưới đây.
**Chưa có**: discovery tĩnh, `CapabilityFact`, Gate 1, sandbox, sinh TestSpec, đăng ký target. Intake **không chạy** mã của target.

## Trạng thái job

- `JobState` đúng 12 giá trị theo R-ONB-1.
- `transition(current, target, reason_code=None)` là chỗ duy nhất đổi trạng thái.
- Mỗi trạng thái chỉ đi tới trạng thái kế tiếp theo thứ tự `SUBMITTED → … → REGISTERED`.
- `REJECTED` chỉ tới được từ `MANIFEST_PENDING` và `SPECS_PENDING`.
- `FAILED` tới được từ mọi trạng thái chưa kết thúc và **bắt buộc** có `reason_code` khác rỗng.
- `REGISTERED`, `REJECTED`, `FAILED` là trạng thái kết thúc: mọi cạnh ra đều ném `ValueError`.
- Cạnh không hợp lệ, trạng thái lạ, tự chuyển sang chính nó đều ném `ValueError`.

## `intake(source, workdir, *, max_files, max_total_bytes, timeout)`

- `source` là đường dẫn thư mục git cục bộ hoặc git URL (`file://…` cũng là `git_url`). Không có giới hạn mặc định: cả ba tham số số đều bắt buộc.
- `workdir` được tạo nếu chưa có.
- Clone bằng **danh sách tham số**, không qua shell, với môi trường sạch (`HOME` riêng, không kế thừa biến của tiến trình cha): không hook, `GIT_LFS_SKIP_SMUDGE=1`, không submodule, không tag, có timeout.
- Ghi lại commit `HEAD` rồi **xóa `.git`** khỏi bản sao.
- Không thực thi, không import, không build bất cứ thứ gì trong bản sao.

## Manifest

- Duyệt bằng `os.scandir`, **không đi theo symlink**.
- File thường: `path` (POSIX tương đối), `kind="file"`, `size`, `sha256` nội dung.
- Symlink: `kind="symlink"`, `size` và `sha256` của **chuỗi liên kết**, không đọc đích.
- Danh sách sắp theo `path`; `manifest_sha256 = sha256("<path>\t<sha256>" nối bằng "\n")`.
- `manifest.json` ghi **cạnh** bản sao, mở ở chế độ độc quyền, không ghi đè file đã có.
- Đường dẫn tuyệt đối hoặc có thành phần `.`/`..` bị từ chối (`PATH_ESCAPE`).
- Vượt `max_files`/`max_total_bytes` thì hủy và **không để lại bản sao dở**.

## Mã lỗi (`IntakeError.code`)

`INVALID_SOURCE`, `CLONE_FAILED`, `NO_COMMIT`, `TIMEOUT`, `PATH_ESCAPE`, `UNSUPPORTED_ENTRY`, `TOO_MANY_FILES`, `TOO_LARGE`, `MANIFEST_EXISTS`, `WRITE_FAILED`.
Thông điệp chỉ chứa mã; **không** chứa nội dung file và **không** chứa stderr của git.

## Phạm vi đã kiểm chứng
Test: `tests/test_onboarding_states.py`, `tests/test_onboarding_intake.py`. Không có test nào chứng minh discovery, Gate 1 hay sandbox. Giới hạn đã biết: repo chứa entry `..` bị **git** từ chối checkout trước khi tới bước duyệt, nên `PATH_ESCAPE` được kiểm trực tiếp qua `check_relative_path`; intake ghi nhận lỗi đó bằng mã `CLONE_FAILED`.
