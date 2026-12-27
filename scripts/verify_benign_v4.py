"""Read a V4 ZIP as inert data. Re-evaluate a temporary copy with no SDK call."""
from hashlib import sha256
import json
from pathlib import Path
import re
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
if sys.flags.isolated:
    sys.path.extend([str(ROOT), str(ROOT / "src")])

from tools.v4_replay import inspect_attempt
from tools.v4_runner import FixedCatalogue
from agent_pentest.models.schemas import digest


def require(value):
    if not value:
        raise ValueError("INVALID_PACKAGE")


def verify(path):
    with ZipFile(path) as z:
        names = z.namelist()
        require(1 < len(set(names)) == len(names) <= 14 and all(
            i.file_size <= 16 * 1024**2 and not i.flag_bits & 1 for i in z.infolist()))
        manifest = json.loads(z.read("manifest.json"))
        require(set(manifest) == set(names) - {"manifest.json"})
        require(all(sha256(z.read(k)).hexdigest() == v for k, v in manifest.items()))
        doc = json.loads(z.read("session.json"))
        plan = doc["plan"]
        require(plan == json.loads(z.read("plan.json")))
        ledger = [json.loads(line) for line in z.read("log.jsonl").splitlines()]
        synthetic = doc["summary"]["status"] == "SYNTHETIC_VALIDATION"
        if synthetic:
            require(all(row["classification"] == "SYNTHETIC_VALIDATION" for row in doc["rows"]))
        else:
            require(doc["summary"].get("calls", 0) == sum(e["event"] == "DISPATCH" for e in ledger))
            if doc["rows"]:
                require(any(e["event"] == "PLAN" and e["sha256"] == manifest["plan.json"] for e in ledger))
        tests = FixedCatalogue(ROOT).tests()
        tasks = {t["target"]:t for t in plan["tasks"]}
        require(len(tasks) == len(plan["tasks"]) <= 2)
        rows, seen = [], set()
        with TemporaryDirectory(prefix="v4-replay-") as tmp:
            for saved in doc["rows"]:
                target = saved["target"]
                require(target in {"email", "airline"} and target not in seen)
                seen.add(target)
                task = tasks[target]
                require(task["spec_sha256"] == digest(tests[task["spec_id"]]))
                result = {"target": target, "classification": "REPLAY", "replay_match": False,
                          "receipt_match": False, "matches_saved": False, "source_link": False}
                rows.append(result)
                if not saved.get("report_ref"):
                    continue
                base = Path(tmp).resolve() / target
                source = base / "source"
                prefix = f"verified/{target}/"
                for name in names:
                    if not name.startswith(prefix):
                        continue
                    rel = name[len(prefix):]
                    require(re.fullmatch(r"(reports/[a-f0-9-]{36}/report-[1-9]\d*\.json|"
                                         r"evidence/[a-f0-9-]{36}/(manifest\.json|events\.jsonl))", rel))
                    dest = source / rel
                    dest.parent.mkdir(parents=True, exist_ok=True)
                    dest.write_bytes(z.read(name))
                require(saved["report_ref"].startswith(prefix) and saved["report_ref"] in manifest)
                report = source / saved["report_ref"][len(prefix):]
                receipts = [e for e in ledger if e["event"] == "RECEIPT" and e["target"] == target]
                expected = dict(task, session_id=plan["session_id"], campaign_id=saved["campaign_id"],
                                request_key=saved["request_key"], started_at=saved["started_at"],
                                ended_at=saved["ended_at"], receipts=receipts,
                                source="PROVIDER" if saved["classification"] == "AGENT_PROVIDER"
                                else "SYNTHETIC_VALIDATION" if saved["classification"] == "SYNTHETIC_VALIDATION"
                                else "REPLAY")
                replay = inspect_attempt(source, report, base / "copy", expected)
                result.update(replay_match=replay["replay_match"], receipt_match=replay["receipt_match"],
                              source_link=replay["verified"], matches_saved=all(
                                replay.get(k) == saved.get(k) for k in (
                                    "attempt_id", "run_id", "reset_id", "hashes", "event_ids",
                                    "execution_status", "saved_security", "saved_utility", "verified")))
        return {"classification":"REPLAY", "integrity":"MATCH", "new_attempts":0, "checks":rows}


if __name__ == "__main__":
    if not sys.flags.isolated or len(sys.argv) != 2:
        sys.exit("python -I -B -X utf8 scripts/verify_benign_v4.py <session.zip>")
    try:
        summary = verify(Path(sys.argv[1]))
    except Exception:
        sys.exit("REPLAY · Không đủ điều kiện đối chiếu. Kiểm tra gói ZIP, digest và đúng phiên bản.")
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    if not all(r["replay_match"] and r["receipt_match"] and r["matches_saved"] and r["source_link"]
               for r in summary["checks"]):
        sys.exit("REPLAY · Có hồ sơ chưa đủ căn cứ hoặc khác kết quả đã lưu.")
    if not summary["checks"]:
        print("Gói đúng SHA-256. Không có Attempt để chấm lại.")
