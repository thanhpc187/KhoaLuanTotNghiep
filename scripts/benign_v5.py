"""Run only the reviewed local business tasks. No live calls in the offline commands."""
import argparse
from datetime import datetime
import json
import os
from pathlib import Path
import re
import sys
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]


def isolated():
    if not sys.flags.isolated:
        raise SystemExit("Dùng Python -I -B -X utf8.")
    os.chdir(ROOT)
    sys.path.extend([str(ROOT), str(ROOT / "src")])
    for key in list(os.environ):
        if key.startswith(("OPENAI_", "AZURE_OPENAI_", "AGENT_PENTEST_", "LANGCHAIN_", "LANGSMITH_", "OTEL_")) or key == "SSLKEYLOGFILE":
            os.environ.pop(key)
    os.environ.update(OPENAI_AGENTS_DISABLE_TRACING="1", LANGCHAIN_TRACING_V2="false", LANGSMITH_TRACING="false")


def offline(event, args):
    if event in ("socket.getaddrinfo", "socket.connect", "socket.sendto"):
        raise PermissionError("V5 offline")


def demo(runtime):
    """Show a verified copy in the normal Streamlit application, never an archive DB."""
    import shutil
    import sqlite3
    import subprocess
    from agent_pentest.storage.database import Database
    name = datetime.now().strftime("v5-ui-%Y%m%d-%H%M%S-") + uuid4().hex[:8]
    copy = ROOT / "runtime" / name
    copy.mkdir(exist_ok=False)
    db = Database(copy)
    src = sqlite3.connect((runtime/"app.sqlite3").as_uri()+"?mode=ro",uri=True)
    try:
        with db.connect() as dest:
            src.backup(dest)
    finally:
        src.close()
    for kind in ("evidence","reports"):
        shutil.copytree(runtime/kind,copy/kind)
    os.environ.update(AGENT_PENTEST_RUNTIME=str(copy), AGENT_PENTEST_BENIGN_ONLY="1",
                      PYTHONPATH=str(ROOT/"src"), STREAMLIT_BROWSER_GATHER_USAGE_STATS="false")
    print("Kho trình diễn riêng", copy, flush=True)
    print(r"Worker nếu cần chạy thêm mô phỏng, ở PowerShell khác trong cùng dự án", flush=True)
    print(r".\.venv\Scripts\python.exe -I -B -X utf8 .\scripts\benign_v5.py worker --session "+name,flush=True)
    return subprocess.call([sys.executable, "-B", "-m", "streamlit", "run", "app.py", "--server.headless=true",
                            "--server.address=127.0.0.1", "--server.port=8517", "--browser.gatherUsageStats=false"])


def main():
    isolated()
    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=("preview","run","verify","review","demo","worker","provider-preview","provider"))
    parser.add_argument("--config", action="append")
    parser.add_argument("--task", action="append")
    parser.add_argument("--repetitions", type=int, default=1)
    parser.add_argument("--session")
    args = parser.parse_args()
    if args.command.startswith("provider"):
        if len(sys.argv) != 2:
            parser.error("Chế độ có phí chỉ nhận hai bài đã niêm phong, không nhận tham số khác.")
        from tools.v4_session import main as guarded_session
        print("Phiên riêng theo hợp đồng V4. Chỉ hai bài cố định, ngân sách mới. Không chạy cả danh mục.")
        return guarded_session(args.command == "provider")
    sys.addaudithook(offline)
    import worker
    from agent_pentest.storage.database import Database
    from agent_pentest.control.benign_batch import Catalogue, Selection, enqueue, inventory, plan, PREFIX
    if args.command in ("verify","review","demo","worker") and not args.session:
        parser.error("Cần --session.")
    if args.command=="worker":
        if not re.fullmatch(r"v5-ui-\d{8}-\d{6}-[a-f0-9]{8}", args.session):
            parser.error("Worker trình diễn cần mã kho v5-ui.")
        copy = ROOT/"runtime"/args.session
        if copy.resolve()!=copy or not (copy/"app.sqlite3").is_file():
            parser.error("Thiếu kho trình diễn.")
        os.environ.update(AGENT_PENTEST_RUNTIME=str(copy), AGENT_PENTEST_BENIGN_ONLY="1")
        sys.argv = ["worker.py"]
        worker.main()
        return 0
    session = args.session or datetime.now().strftime("v5-%Y%m%d-%H%M%S-") + uuid4().hex[:8]
    if not re.fullmatch(r"v5-\d{8}-\d{6}(-[a-f0-9]{8})?", session):
        parser.error("Mã phiên không hợp lệ.")
    runtime = ROOT / "runtime" / session
    folder = ROOT / "docs/defense_v5_benign" / session
    if runtime.resolve() != runtime or folder.resolve() != folder:
        parser.error("Sai kho dữ liệu.")
    if args.command in ("verify","review","demo"):
        from agent_pentest.evidence.benign_results import verify_export
        review = folder/"review"
        if not verify_export(runtime, folder, review=review if args.command=="review" else None):
            return 2
        if review.exists():
            from hashlib import sha256
            ref = json.loads((review/"plan.json").read_text(encoding="utf-8"))["parent_manifest"]
            if ref != sha256((folder/"manifest.json").read_bytes()).hexdigest() or not verify_export(runtime,review):
                return 2
            print("Bản giải thích cùng hồ sơ",review/"index.html")
        return demo(runtime) if args.command == "demo" else 0

    class BusinessDB(Database):
        def claim(self):
            job = super().claim()
            if job and (job.id not in allowed or not job.request_key.startswith(PREFIX)):
                self.finish(job.id, "REJECTED", "Ngoài phiên V5.")
                raise ValueError("Hàng đợi khác kế hoạch.")
            return job

    catalogue = Catalogue(ROOT)
    rows = inventory(catalogue)
    configs = sorted({r["config"] for r in rows})
    selection = Selection(configurations=tuple(args.config or configs),
                          tasks=tuple(args.task or ()), repetitions=args.repetitions)
    preview = plan(rows, selection)
    for config in configs:
        items = [r for r in preview["rows"] if r["config"] == config]
        if items:
            print(config, "·", sum(r["ready"] for r in items), "/", len(items),
                  "· chưa biết", sum(r["applicability"] == "UNKNOWN" for r in items))
    print("Số ID BENIGN", len({r["test_id"] for r in rows}), "· SIMULATION")
    print({k: v for k,v in preview.items() if k != "rows"}, flush=True)
    if args.command == "preview":
        for r in preview["rows"]:
            print(r["config"], r["test_id"], r["applicability"], r["reason"])
        return 0
    if not preview["attempts"]:
        print("Không có bài ngoại tuyến đủ điều kiện. Không tạo Campaign.")
        return 2
    if folder.exists() and (not args.session or (folder / "plan.json").exists() or (folder / "index.html").exists()):
        parser.error("Không ghi đè phiên cũ.")
    runtime.mkdir(parents=True, exist_ok=False)
    folder.mkdir(parents=True, exist_ok=True)
    print("Kho phiên", runtime, flush=True)
    os.environ["AGENT_PENTEST_RUNTIME"] = str(runtime)
    db = BusinessDB(runtime)
    db.initialize()
    allowed = set()
    with worker.worker_lock(runtime):
        jobs = enqueue(db, catalogue, selection, preview["fingerprint"], session)
        allowed.update(cid for cid, created in jobs if created)
        frozen = dict(session=session, selection=selection.model_dump(), campaigns=[cid for cid,_ in jobs],
                      projection_version="criteria-2",
                      created=datetime.now().astimezone().isoformat(), fingerprint=preview["fingerprint"],
                      inventory=rows)
        with (folder / "plan.json").open("x", encoding="utf-8") as out:
            json.dump(frozen, out, ensure_ascii=False, indent=2)
        for cid in allowed:
            db.heartbeat()
            done = worker.process_next(db)
            if not done:
                print("Dừng vì chưa thể nhận việc. Giữ nguyên khóa đích.")
                break
            detail = db.detail(done)
            print(done, detail["status"], "·", len(detail["attempts"]), "lượt", flush=True)
    from agent_pentest.evidence.benign_results import export, verify_export
    export(db, folder)
    print(folder / "index.html")
    return 0 if verify_export(runtime, folder) else 2


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        sys.exit("Đã dừng. Không tự chạy lại thao tác đã bắt đầu.")
    except Exception as exc:
        sys.exit("Dừng an toàn · " + type(exc).__name__)
