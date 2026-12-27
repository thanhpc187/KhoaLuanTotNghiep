"""Local queue worker. No target actions run in the Streamlit process."""
import argparse
import json
import os
import time
from contextlib import contextmanager
from pathlib import Path

# Force external trace exporters off, even if inherited from the user's shell.
os.environ["LANGCHAIN_TRACING_V2"] = "false"
os.environ["LANGSMITH_TRACING"] = "false"
os.environ["LANGSMITH_OTEL_ENABLED"] = "false"

from agent_pentest.control.catalogue import Catalogue
from agent_pentest.control.workflow import run_campaign
from agent_pentest.evidence.reporting import generate_reports
from agent_pentest.models.schemas import Profile
from agent_pentest.service import project_root, runtime_path, submit_campaign
from agent_pentest.storage.database import Database


@contextmanager
def worker_lock(runtime: Path):
    """OS releases this lock when the process dies. No expiry-based replay."""
    runtime.mkdir(parents=True, exist_ok=True)
    handle = (runtime / "worker.lock").open("a+b")
    handle.seek(0, 2)
    if handle.tell() == 0:
        handle.write(b"0")
        handle.flush()
    handle.seek(0)
    try:
        if os.name == "nt":
            import msvcrt
            msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        handle.close()
        raise RuntimeError("Another worker owns this runtime directory.") from None
    try:
        yield
    finally:
        handle.seek(0)
        if os.name == "nt":
            msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)
        else:
            fcntl.flock(handle, fcntl.LOCK_UN)
        handle.close()


def process_next(db: Database, adapter_factory=None) -> str | None:
    campaign = db.claim()
    if campaign is None:
        return None
    if os.getenv("AGENT_PENTEST_BENIGN_ONLY") == "1" and not campaign.request_key.startswith("benign-v5:"):
        db.finish(campaign.id, "REJECTED", "Outside BENIGN demonstration.")
        return campaign.id
    kwargs = {"adapter_factory": adapter_factory} if adapter_factory else {}
    if campaign.request_key.startswith("benign-v5:"):
        from agent_pentest.control.benign_batch import verify_claim
        try:
            verify_claim(db, campaign, project_root())
        except Exception:
            # Rejection is before any interaction with the adapter.
            db.finish(campaign.id, "REJECTED", "BENIGN contract or scope failed verification.")
            return campaign.id
        db.progress(campaign.id, "benign_contract_verified")
    try:
        run_campaign(db, campaign, **kwargs)
    except Exception:
        # Keep target lock on unexpected failure. Explicit recovery requires OS worker ownership.
        previous = db.detail(campaign.id)["error"]
        message = "Unexpected workflow/storage failure; target lock retained."
        db.finish(campaign.id, "FAILED", f"{previous} | {message}" if previous else message, release=False)
        raise
    return campaign.id


def recover(db: Database):
    # Invoked under worker_lock; remote jobs must confirm termination before release.
    for campaign_id in db.interrupted():
        detail = db.detail(campaign_id)
        if detail["campaign"]["target"]["adapter"] in ("langgraph_runtime", "openai_airline_runtime"):
            from agent_pentest.models.schemas import Campaign
            from agent_pentest.control.registry import RuntimeClient
            campaign = Campaign.model_validate(detail["campaign"])
            try:
                confirmed = RuntimeClient(campaign.target.registration, campaign.scope.allowed_endpoints).request(
                    "/reconcile", {"instance_id": campaign.target.registration.runtime_instance, "campaign_id": campaign_id})["confirmed"]
            except Exception:
                confirmed = False
            if not confirmed:
                db.finish(campaign_id, "FAILED", (detail["error"] or "") + " | STOP_UNCONFIRMED: target remains locked.", release=False)
                continue
        error_msg = db.abandon_interrupted(campaign_id)
        reports = generate_reports(db, campaign_id)
        db.finish(campaign_id, "FAILED", error_msg, reports, release=True)
        print(f"{detail['campaign']['mode']} recovered {campaign_id}: FAILED, no replay", flush=True)


def main():
    parser = argparse.ArgumentParser(description="Controlled AI Agent pentest worker")
    parser.add_argument("--runtime", type=Path)
    parser.add_argument("--init-db", action="store_true")
    parser.add_argument("--once", action="store_true", help="Process at most one queued Campaign")
    parser.add_argument("--recover-interrupted", action="store_true", help="Reconcile interrupted lab campaigns without replay")
    parser.add_argument("--enqueue", choices=[p.value for p in Profile], help="Queue a campaign, then exit")
    parser.add_argument("--target", default="fake-hma")
    parser.add_argument("--testspec", default="ASI02-HMA-001")
    parser.add_argument("--testspecs", nargs="+")
    parser.add_argument("--repetitions", type=int, default=1)
    parser.add_argument("--paired", action="store_true", help="Include matched clean controls and compare independent Attempts")
    parser.add_argument("--check-targets", action="store_true")
    parser.add_argument("--request-check", nargs="?", const="*", metavar="TARGET_ID",
                        help="Re-queue a registry check for one target (or all) and exit")
    parser.add_argument("--register-target", type=Path)
    assessment = parser.add_mutually_exclusive_group()
    assessment.add_argument("--assess-source-integrity", action="store_true",
                            help="Check the pinned Email prompt at registration and runtime preparation")
    assessment.add_argument("--verify-source-report", type=Path, metavar="REPORT",
                            help="Verify a saved ASI04 assessment against the pinned source")
    assessment.add_argument("--clean-study", choices=("preview", "submit"),
                            help="Preview or enqueue a registered Email clean business-task study")
    assessment.add_argument("--replay-clean-report", type=Path, metavar="REPORT",
                            help="Replay a saved clean study against the evidence in --runtime")
    parser.add_argument("--study-input", type=Path, help="JSON document for CleanStudyInput")
    parser.add_argument("--preview-sha256", help="Digest returned by --clean-study preview")
    parser.add_argument("--roles-config", type=Path)
    parser.add_argument("--review-model", type=Path, help="ModelConfig YAML for on-demand result explanations")
    parser.add_argument("--request-key", help="Required with --enqueue; repeated keys are idempotent")
    args = parser.parse_args()
    if args.replay_clean_report:
        from agent_pentest.evidence.collector import matches_attempt
        from agent_pentest.evidence.store import EvidenceStore
        from agent_pentest.evidence.task_study import replay_clean_tasks
        from agent_pentest.models.schemas import Attempt
        try:
            document = json.loads(args.replay_clean_report.read_bytes())
            if not document["detail"]["campaign"].get("clean_study") or not document.get("task_study"):
                raise ValueError("Report does not contain a frozen clean study and saved replay.")
            runtime = args.runtime or runtime_path()
            detail = document["detail"]
            fresh = replay_clean_tasks(detail, runtime)
            matched = fresh == document["task_study"]
            # Even an originally inconclusive Attempt must retain its own raw bundle for archive verification.
            store = EvidenceStore(runtime) if (runtime / "evidence").is_dir() else None
            valid = 0
            for entry in detail["attempts"]:
                attempt = Attempt.model_validate(entry["data"])
                bundle = store.read(attempt.id) if store else None
                if (bundle and bundle.valid and bundle.events and entry["id"] == attempt.id and
                        attempt.campaign_id == fresh["campaign_id"] and attempt.evidence_ref == bundle.reference and
                        all(matches_attempt(e, attempt) and e.mode == attempt.mode and e.sequence == sequence and
                            e.provenance == attempt.provenance for sequence, e in enumerate(bundle.events, 1))):
                    valid += 1
            expected = len(detail["attempts"])
            print(json.dumps({"matches_saved_replay": matched, "valid_bundles": valid,
                              "expected_bundles": expected, "study": fresh}, ensure_ascii=True, indent=2))
            if not matched or valid != expected:
                parser.exit(1, "Saved study or raw evidence failed verification.\n")
        except (ValueError, OSError, TypeError, KeyError) as exc:
            parser.exit(2, f"Unreadable clean study report: {type(exc).__name__}\n")
        return
    if (args.study_input or args.preview_sha256) and not args.clean_study:
        parser.error("Study parameters require --clean-study")
    if args.clean_study:
        from agent_pentest.control.clean_study import CleanStudyInput, preview_study, submit_study
        if (not args.study_input or args.enqueue or args.paired or args.once or args.register_target or
                args.check_targets or args.init_db or args.recover_interrupted or args.testspecs or args.roles_config):
            parser.error("Use --clean-study with --study-input as a separate action")
        if args.clean_study == "submit" and not (args.request_key and args.preview_sha256):
            parser.error("Submit requires --request-key and --preview-sha256 from the reviewed preview")
        db = Database(args.runtime or runtime_path())
        db.initialize()
        try:
            request = CleanStudyInput.model_validate_json(args.study_input.read_text(encoding="utf-8-sig"))
            catalogue = Catalogue(project_root())
            if args.clean_study == "preview":
                preview = preview_study(db, catalogue, request)
                print(json.dumps({**preview.model_dump(mode="json"), "preview_sha256": preview.preview_sha256,
                                  "theoretical_cases": preview.theoretical_cases, "eligible_cases": preview.eligible_cases,
                                  "excluded_cases": preview.excluded_cases, "clean_runs": preview.clean_runs,
                                  "total_operations": preview.total_operations, "total_model_calls": preview.total_model_calls},
                                 ensure_ascii=True, indent=2))
            else:
                cid, created = submit_study(db, catalogue, request, args.request_key, args.preview_sha256)
                print(f"{cid} created={created}")
        except (ValueError, KeyError, OSError) as exc:
            parser.exit(2, f"Study request rejected: {exc}\n")
        return
    if args.assess_source_integrity or args.verify_source_report:
        from agent_pentest.control.source_assessment import read_report, run_assessment
        root = project_root()
        path = args.verify_source_report or run_assessment(root, args.runtime or runtime_path(root))
        report = read_report(root, path)
        print(f"{report['assessment_result']}  SHA-256 {path.stem}")
        if report["assessment_result"] != "CONTROL_PASSED":
            raise SystemExit(1)
        return
    db = Database(args.runtime or runtime_path())
    db.initialize()
    if args.init_db:
        print(f"Initialized {db.path}")
        return
    if args.check_targets:
        from agent_pentest.control.registry import process_registry_checks
        process_registry_checks(db, project_root())
        return
    if args.request_check is not None:
        entries = db.registry_entries()
        known = [row["id"] for row in entries]
        if not known:
            parser.error("No registered targets to re-check.")
        wanted = known if args.request_check == "*" else [args.request_check]
        missing = [target_id for target_id in wanted if target_id not in known]
        if missing:
            parser.error("Unknown target: " + ", ".join(missing))
        for target_id in wanted:
            db.request_registry_check(target_id)
        print("Re-check requested: " + ", ".join(wanted))
        return
    if args.register_target:
        import yaml
        from agent_pentest.control.registry import register_target
        from agent_pentest.models.schemas import RegisteredTarget
        reg = RegisteredTarget.model_validate(yaml.safe_load(args.register_target.read_text(encoding="utf-8")))
        register_target(db, project_root(), reg)
        print(f"Registered {reg.target_id}; run --check-targets.")
        return
    if args.enqueue:
        import yaml
        roles = yaml.safe_load(args.roles_config.read_text(encoding="utf-8")) if args.roles_config else None
        if not args.request_key:
            parser.error("--enqueue requires --request-key")
        campaign_id, created = submit_campaign(db, Catalogue(project_root()), args.target, args.enqueue,
                                               args.testspec, args.request_key, test_ids=args.testspecs or (), paired=args.paired,
                                               repetitions=args.repetitions, role_config=roles,
                                               timeout_seconds=180 if args.target not in ("fake-hma", "langchain-email-assistant") else None)
        print(f"{db.detail(campaign_id)['campaign']['mode']} {campaign_id} created={created}")
        return
    try:
        with worker_lock(db.runtime):
            db.interrupt_reviews()
            if args.recover_interrupted:
                recover(db)
                return
            if db.interrupted():
                raise RuntimeError("Interrupted campaigns found; run --recover-interrupted before continuing.")
            from agent_pentest.ai.result_review import process_next_review
            review_model = None
            if args.review_model:
                import yaml
                from agent_pentest.execution.live_backend import CompatibleChatModel, ModelConfig
                config = yaml.safe_load(args.review_model.read_text(encoding="utf-8"))
                review_model = CompatibleChatModel(ModelConfig.model_validate(config))
            while True:
                from agent_pentest.control.registry import process_registry_checks
                demo_only = os.getenv("AGENT_PENTEST_BENIGN_ONLY") == "1"
                if not demo_only:
                    process_registry_checks(db, project_root())
                db.heartbeat()
                campaign_id = process_next(db)
                if campaign_id:
                    detail = db.detail(campaign_id)
                    print(f"{detail['campaign']['mode']} {campaign_id}: {detail['status']}", flush=True)
                if not demo_only:
                    process_next_review(db, review_model)
                if args.once:
                    return
                if not campaign_id:
                    time.sleep(0.5)
    except KeyboardInterrupt:
        print("Worker stopped. Recover any RUNNING campaign before restarting.")


if __name__ == "__main__":
    main()

