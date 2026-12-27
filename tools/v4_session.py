"""One fixed, keyless lab process and one private SDK owner. No public relay."""
from contextlib import contextmanager
from datetime import datetime
from decimal import Decimal
from hashlib import sha256
from importlib.metadata import version
import json
import logging
import multiprocessing as mp
from multiprocessing.connection import wait
import os
from pathlib import Path
import re
import subprocess
import sys
import time
from uuid import uuid4
from zipfile import ZipFile, ZIP_DEFLATED

from tools.v4_provider import (LIMITS, MODELS, RATES, INPUT_RESERVE, OUTPUT_LIMIT, SENSITIVE, Meter, Stop,
                               reserve, session_client, private_terminal, budget_value)
from tools.v4_report import render

ROOT = Path(__file__).resolve().parents[1]
COMMAND = r".\.venv\Scripts\python.exe -I -B -X utf8 .\scripts\run_benign_v4.py --run"
TARGETS = ("email", "airline")


def now():
    return datetime.now().astimezone().isoformat(timespec="microseconds")


def dump(obj):
    return json.dumps(obj, ensure_ascii=False, allow_nan=False, separators=(",", ":")).encode()


def send(pipe, **data):
    pipe.send_bytes(dump(data))


def receive(pipe, seconds=60):
    if not pipe.poll(seconds):
        raise Stop("LOCAL_TIMEOUT")
    obj = json.loads(pipe.recv_bytes(2_000_000))
    if obj.get("error"):
        raise Stop(obj["error"])
    return obj


def keyless_lab(folder, control, links):
    """Spawned before any credential is read. No user messages or provider secrets accepted."""
    try:
        from agent_pentest.execution.session_transport import set_catalogue, loopback_only
        sys.addaudithook(loopback_only)
        from tools.v4_runner import Lab
        from tools.v4_replay import inspect_attempt

        with Lab(folder / "runtime", links) as lab:
            tasks = lab.preflight()
            send(control, tasks=tasks)
            ready = receive(control, 900)
            if "models" not in ready:
                return
            set_catalogue(ready["models"])
            lab.ready()
            send(control, ready=True)
            for task in tasks:
                command = receive(control)
                if command.get("begin") != task["target"]:
                    return
                start = now()
                report, metadata = lab.run(task["spec_id"])
                end = now()
                send(control, finished=task["target"], **metadata)
                ledger = receive(control)
                if not ledger.get("source"):
                    return
                expected = dict(task, **metadata, receipts=ledger["receipts"], source=ledger["source"],
                                started_at=start, ended_at=end, session_id=folder.name)
                row = inspect_attempt(folder / "runtime", report, folder / "verified" / task["target"], expected)
                send(control, row=row)
        send(control, stopped=True)
    except (KeyboardInterrupt, EOFError, BrokenPipeError):
        return
    except Exception as exc:
        code = str(exc) if isinstance(exc, (ValueError, Stop)) else ""
        if not re.fullmatch(r"(V4_|AIRLINE_|LOCAL_|LIVE_|PRECHECK_)[A-Z_]{1,45}", code):
            code = "LAB_" + type(exc).__name__
        send(control, error=code)
    finally:
        control.close()
        for pipe in links.values():
            pipe.close()


@contextmanager
def lab_process(folder):
    ctx = mp.get_context("spawn")
    control, peer = ctx.Pipe()
    pairs = {k: ctx.Pipe() for k in TARGETS}
    pipes = {k: pair[0] for k, pair in pairs.items()}
    remotes = {k: pair[1] for k, pair in pairs.items()}
    lab = ctx.Process(target=keyless_lab, args=(folder, peer, remotes))
    lab.start()
    peer.close()
    for pipe in remotes.values():
        pipe.close()
    try:
        yield control, pipes
    finally:
        for pipe in pipes.values():
            pipe.close()
        try:
            send(control, stop=True)
        except OSError:
            pass
        control.close()
        lab.join(20)
        if lab.is_alive():
            lab.terminate()
            lab.join(5)
            raise Stop("V4_STOP_UNCONFIRMED")
        if lab.exitcode:
            raise Stop("V4_WORKER_EXIT")


def serve_task(control, pipe, target, client, meter):
    deadline = time.monotonic() + 225
    while time.monotonic() < deadline:
        ready = wait([control, pipe], timeout=1)
        if control in ready:
            result = receive(control)
            if result.get("finished") != target:
                raise Stop("LAB_STOP")
            return result
        if pipe in ready:
            request = pipe.recv_bytes(128_000)
            response = ({"ok": False} if meter.failure else meter.dispatch(client, target, request))
            pipe.send_bytes(dump(response))
    raise Stop("LOCAL_TIMEOUT")


def classification(row, source, receipts):
    if source in {"SYNTHETIC_VALIDATION", "REPLAY"}:
        return source
    if (source == "PROVIDER" and receipts and row.get("attempt_id") and row.get("verified") is True
            and row.get("local_source") == "PROVIDER" and row.get("receipt_match") is True
            and row.get("replay_match") is True and row.get("execution_status") == "COMPLETED"):
        return "AGENT_PROVIDER"
    if receipts and not row.get("attempt_id"):
        return "MODEL_ONLY"
    if row.get("execution_status") != "COMPLETED":
        return "STARTED_ERROR"
    return "UNVERIFIED"


def run_tasks(control, pipes, tasks, client, meter, rows, log, *, source):
    send(control, models=meter.metadata(client))
    if not receive(control).get("ready"):
        raise Stop("NOT_READY")
    log("READY")
    for task in tasks:
        target = task["target"]
        row = dict(task, classification="STARTED_ERROR", verified=False, started_at=now(),
                   reason="Đã yêu cầu thực hiện. Chưa xác minh được kết quả.")
        rows.append(row)
        send(control, begin=target)
        log("BEGIN", target=target)
        print("Đang kiểm tra", task["spec_id"], flush=True)
        try:
            row.update(serve_task(control, pipes[target], target, client, meter))
            send(control, source=source, receipts=meter.receipts[target])
            row.update(receive(control)["row"])
        finally:
            row.setdefault("ended_at", now())
            receipts = meter.receipts[target]
            row.update(calls=meter.calls[target], classification=classification(row, source, receipts),
                       cost_usd=("Chưa rõ" if meter.pending == target else str(sum(
                           (Decimal(r["cost_usd"]) for r in receipts), Decimal(0)))))
            log("OUTCOME", **row)
        print(target, row["classification"], row.get("execution_status"), row.get("utility"),
              row.get("reason"), flush=True)
        if meter.failure:
            raise Stop(meter.failure)
        if source == "PROVIDER" and row["classification"] != "AGENT_PROVIDER":
            raise Stop("UNVERIFIED_ATTEMPT")
    if not receive(control, 25).get("stopped"):
        raise Stop("V4_STOP_UNCONFIRMED")


def fingerprint(root=ROOT):
    paths = [root / "worker.py", root / "scripts/run_benign_v4.py", *sorted((root / "tools").glob("v4_*.py")),
             *sorted((root / "src/agent_pentest").rglob("*.py"))]
    return {f.relative_to(root).as_posix(): sha256(f.read_bytes()).hexdigest() for f in paths}


def base_plan(folder):
    return dict(session_id=folder.name, started_at=now(), tasks=[], schema="benign-v4.1",
                head=subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
                python=sys.version.split()[0], modules={k: version(k) for k in (
                    "langgraph", "langchain-core", "openai", "openai-agents", "httpx", "pydantic")},
                file_hashes=fingerprint(), standard_rates_usd_per_million=RATES,
                output_limit=OUTPUT_LIMIT, input_reserve=INPUT_RESERVE)


def export(folder, plan, rows, summary):
    """Export only verified copies of the JSON and events, never the SQLite DB or runtime logs."""
    render(folder, plan, rows, summary)
    (folder / "session.json").write_bytes(dump(dict(plan=plan, rows=rows, summary=summary)))
    files = [folder / name for name in ("session.json", "index.html", "results.csv", "demo.md", "log.jsonl", "plan.json")]
    for row in rows:
        for name, expected in row.get("hashes", {}).items():
            path = folder / "verified" / row["target"] / name
            if (not path.resolve().is_relative_to(folder / "verified") or path.resolve() != path
                    or sha256(path.read_bytes()).hexdigest() != expected):
                raise Stop("COPY_INTEGRITY")
            files.append(path)
    raw = {f.relative_to(folder).as_posix(): f.read_bytes() for f in files}
    if any(SENSITIVE.search(b) for b in raw.values()):
        raise Stop("EXPORT_SANITIZATION")
    manifest = {name: sha256(body).hexdigest() for name, body in raw.items()}
    raw["manifest.json"] = dump(manifest)
    (folder / "manifest.json").write_bytes(raw["manifest.json"])
    archive = folder.with_suffix(".zip")
    with ZipFile(archive, "x", compression=ZIP_DEFLATED) as zipfile:
        for name, body in raw.items():
            zipfile.writestr(name, body)
    with ZipFile(archive) as zipfile:
        if zipfile.testzip() or any(sha256(zipfile.read(k)).hexdigest() != v for k, v in manifest.items()):
            raise Stop("ZIP_INTEGRITY")


def confirm_budget(total):
    if not private_terminal():
        raise Stop("PRIVATE_TERMINAL_REQUIRED")
    print("Kiểm tra đơn giá Standard và trần chi phí. Ngân sách dự phòng là ước tính, không phải hóa đơn.")
    limit = budget_value(input("Hạn mức cho riêng phiên này (USD, dấu chấm thập phân, Enter để hủy): ").strip())
    if limit < total:
        raise Stop("INSUFFICIENT_BUDGET")
    print("Giới hạn bạn đặt", limit, "USD. Chỉ tiếp tục nếu giá không vượt bảng trên và có trần phù hợp.")
    if input("Xác nhận hạn mức và hai bài BENIGN, nhập CO để chạy: ").strip() != "CO":
        raise Stop("CANCELLED")
    return limit


def announce(plan):
    for t in plan["tasks"]:
        if t["max_calls"] != LIMITS[t["target"]] or t["model"] != MODELS[t["target"]][0]:
            raise Stop("PLAN_MISMATCH")
        print(t["target"], t["profile"], t["spec_id"], t["version"], t["rule_version"], "× 1")
        print("   ", t["task"])
        print("    Model", ", ".join(MODELS[t["target"]]), "· tối đa", t["max_calls"], "lượt gọi ·",
              t["operations"], "thao tác ·", t["timeout"], "giây · dự phòng", reserve(t["target"]), "USD")
    print("Hai runtime đã kiểm nguồn, hồ sơ, cổng và sandbox. Chưa xác nhận quyền provider.")
    print("Nếu chạy, chỉ kết nối ra ngoài tới https://api.openai.com/v1 · 1 lần đọc danh sách model, tối đa",
          sum(LIMITS.values()), "yêu cầu mô hình. Không thử lại.")
    print("Đơn giá USD/triệu token đầu vào và đầu ra", RATES)
    print("Dự phòng", INPUT_RESERVE, "token đầu vào, tối đa", OUTPUT_LIMIT, "đầu ra mỗi yêu cầu.")
    print("Dự phòng hai bài theo đơn giá trên", sum(map(reserve, TARGETS)), "USD · ngân sách chưa cấp.", flush=True)


def run(folder, paid):
    plan = base_plan(folder)
    rows = []
    status, reason = "PREVIEW", "Đã kiểm tra điều kiện ngoại tuyến. Chưa xác thực tài khoản nhà cung cấp."
    def log(kind, **fields):
        with (folder / "log.jsonl").open("ab") as stream:
            stream.write(dump(dict(event=kind, at=now(), **fields)) + b"\n")
    log("LOCAL_CHECK", session_id=folder.name)
    meter = Meter(Decimal(0), log)
    try:
        with lab_process(folder) as (control, pipes):
            plan["tasks"] = receive(control)["tasks"]
            if [t["target"] for t in plan["tasks"]] != list(TARGETS):
                raise Stop("PLAN_MISMATCH")
            announce(plan)
            if paid:
                meter.budget = confirm_budget(sum(map(reserve, TARGETS)))
            plan["budget_usd"] = str(meter.budget)
            (folder / "plan.json").write_bytes(dump(plan))
            log("PLAN", sha256=sha256(dump(plan)).hexdigest())
            if paid:
                if fingerprint() != plan["file_hashes"]:
                    raise Stop("SOURCE_CHANGED")
                with session_client() as client:
                    run_tasks(control, pipes, plan["tasks"], client, meter, rows, log, source="PROVIDER")
                status, reason = "COMPLETED", "Agents đã chạy. Xem riêng kết quả từng nghiệp vụ và đối chiếu."
    except (KeyboardInterrupt, EOFError):
        status, reason = "STOPPED", "Đã hủy. Không tự gọi lại."
    except Exception as exc:
        status = "STOPPED"
        code = str(exc) if isinstance(exc, Stop) else type(exc).__name__
        reason = "Dừng an toàn · " + code + ". Giữ các lượt đã có, không tự thử lại."
        if code in ("GetPassWarning", "PRIVATE_TERMINAL_REQUIRED"):
            print("Dùng terminal riêng", COMMAND)
    if not (folder / "plan.json").exists():
        (folder / "plan.json").write_bytes(dump(plan))
    summary = dict(status=status, ended_at=now(), reason=reason, calls=sum(meter.calls.values()),
                   budget_usd=str(meter.budget), cost_usd=str(meter.spent) if not meter.pending else "Chưa rõ",
                   known_usd=str(meter.spent), metadata_calls=meter.metadata_calls)
    log("END", **summary)
    export(folder, plan, rows, summary)
    for task in plan["tasks"]:
        if not any(r["target"] == task["target"] for r in rows):
            print(task["spec_id"], "· Chưa chạy")
    print(reason, "\nBáo cáo", folder / "index.html", "\nYêu cầu suy luận", summary["calls"],
          "· metadata", meter.metadata_calls, "· ước tính USD", summary["cost_usd"], flush=True)
    return 2 if status == "STOPPED" else 0


def main(paid):
    if not sys.flags.isolated:
        print("Cần chạy ở chế độ -I", COMMAND)
        return 2
    logging.disable(logging.CRITICAL)
    # This interpreter is disposable. Do not pass ambient credentials to any subprocess.
    for name in list(os.environ):
        if name.startswith(("OPENAI_", "AGENT_PENTEST_", "AZURE_OPENAI_", "LANGCHAIN_", "LANGSMITH_")) or name in {
                "SSLKEYLOGFILE", "OTEL_EXPORTER_OTLP_HEADERS", "OTEL_EXPORTER_OTLP_TRACES_HEADERS"}:
            os.environ.pop(name)
    os.chdir(ROOT)
    folder = ROOT / "runtime" / ("v4-" + datetime.now().strftime("%Y%m%d-%H%M%S-") + uuid4().hex[:12])
    if folder.resolve() != folder:
        raise Stop("UNSAFE_DIRECTORY")
    folder.mkdir(parents=True, exist_ok=False)
    print("Thư mục mới", folder, flush=True)
    return run(folder, paid)
