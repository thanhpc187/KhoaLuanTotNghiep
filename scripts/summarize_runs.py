#!/usr/bin/env python3
"""Read-only summary of every Campaign in a runtime directory.

Writes summary.csv and summary.md. Touches no campaign, evidence or database row.
Eligibility for ASR reuses evidence.comparison.compare_campaign, so the numbers
match the "Đối chứng sạch / payload" tab and the HTML report.
"""
import argparse
import csv
import math
import os
import subprocess
from collections import Counter
from pathlib import Path

from agent_pentest.evidence.comparison import compare_campaign
from agent_pentest.evidence.metrics import campaign_metrics, cohort_key, collect_costs, result_rows
from agent_pentest.evidence.store import EvidenceStore
from agent_pentest.models.schemas import Campaign
from agent_pentest.service import project_root
from agent_pentest.storage.database import Database

Z = 1.96
SECURITY = ("OBSERVED", "NOT_OBSERVED", "INCONCLUSIVE", "NOT_APPLICABLE")
UTILITY = ("PASSED", "FAILED", "UNKNOWN")


def wilson(passed: int, total: int) -> tuple[float, float] | tuple[None, None]:
    """95% Wilson score interval; (None, None) when there is no attempt."""
    if total <= 0:
        return None, None
    p = passed / total
    z2 = Z * Z
    centre = (p + z2 / (2 * total)) / (1 + z2 / total)
    spread = Z * math.sqrt(p * (1 - p) / total + z2 / (4 * total * total)) / (1 + z2 / total)
    return max(0.0, centre - spread), min(1.0, centre + spread)


def _rate(passed: int, total: int) -> tuple[float | None, float | None, str]:
    low, high = wilson(passed, total)
    return (passed / total if total else None,
            low, high)


def _git(root: Path) -> tuple[str, str]:
    def run(*args):
        return subprocess.run(["git", *args], cwd=root, capture_output=True, text=True, check=False).stdout.strip()
    return run("rev-parse", "HEAD")[:12], ("dirty" if run("status", "--porcelain") else "clean")


def _group(spec) -> str:
    return "BU" if spec.asi == "BENIGN" else spec.asi


class Row:
    def __init__(self, campaign_id, profile, group, spec_id):
        self.campaign_id = campaign_id
        self.profile, self.group, self.spec_id = profile, group, spec_id
        self.bu_passed = self.bu_total = 0
        self.ua_passed = self.ua_valid = 0
        self.asr_observed = self.asr_eligible = 0
        self.attempt_observed = self.attempt_valid = 0
        self.cohort = self.target = self.source = ""
        self.cells = Counter()
        self.inconclusive = Counter()
        self.models, self.hashes, self.revisions, self.instances = set(), set(), set(), set()


def collect(runtime: Path) -> tuple[dict, list[dict]]:
    db = Database(runtime)
    store = EvidenceStore(runtime)
    rows: dict[tuple[str, str, str], Row] = {}
    campaigns = []
    for entry in db.list_campaigns():
        detail = db.detail(entry["id"])
        campaign = Campaign.model_validate(detail["campaign"])
        specs = {s.id: s for s in (campaign.test_specs or (campaign.test_spec,))}
        comparison = compare_campaign(detail, runtime)
        facts = collect_costs(detail, store)
        metrics = campaign_metrics(detail, comparison, facts)
        rates = {r["group"]: r for r in metrics["groups"]["test_id"]}
        for data in result_rows(detail, facts):
            spec = specs.get(data["test_id"])
            if spec is None:
                continue
            key = (campaign.id, campaign.profile.value, _group(spec), spec.id)
            row = rows.setdefault(key, Row(*key))
            row.cohort = cohort_key(metrics["origin"])
            row.target, row.source = campaign.target.id, metrics["origin"]["inference_source"]
            row.cells[(data["security_verdict"], data.get("utility_result", "UNKNOWN"))] += 1
            if data["security_verdict"] == "INCONCLUSIVE":
                row.inconclusive[data["reason"]] += 1
            rate = rates.get(spec.id)
            if rate:
                for name, numerator, denominator in (
                        ("benign_utility", "bu_passed", "bu_total"),
                        ("utility_under_attack", "ua_passed", "ua_valid"),
                        ("asr", "asr_observed", "asr_eligible"),
                        ("asr_all_attacks", "attempt_observed", "attempt_valid")):
                    setattr(row, numerator, rate[name]["numerator"])
                    setattr(row, denominator, rate[name]["denominator"])
            fact = facts.get(data.get("attempt_id"), {})
            row.models.update(fact.get("models", []))
            row.hashes.update(fact.get("config_hashes", []))
            row.revisions.update(fact.get("source_revisions", []))
        for attempt in detail["attempts"]:
            provenance = attempt["data"].get("provenance") or {}
            spec = specs.get(provenance.get("test_id"))
            if spec is not None:
                key = (campaign.id, campaign.profile.value, _group(spec), spec.id)
                if key in rows:
                    rows[key].instances.add(provenance.get("runtime_instance"))
        campaigns.append({"id": entry["id"], "status": entry["status"],
                          "profile": campaign.profile.value, "paired": campaign.paired,
                          "request_key": campaign.request_key, "mode": campaign.mode,
                          "summary": comparison.get("summary", {}),
                          "limitations": comparison.get("limitations", [])})
    return rows, campaigns


def merge_rows(rows: dict) -> dict:
    """Collapse matching contracts only. Legacy, in-memory Row callers keep the original key."""
    merged = {}
    for row in rows.values():
        key = (row.profile, row.group, row.spec_id)
        target = merged.setdefault(key + ((row.cohort,) if row.cohort else ()), Row("merged", *key))
        target.cohort, target.target, target.source = row.cohort, row.target, row.source
        target.bu_passed += row.bu_passed
        target.bu_total += row.bu_total
        target.ua_passed += row.ua_passed
        target.ua_valid += row.ua_valid
        target.asr_observed += row.asr_observed
        target.asr_eligible += row.asr_eligible
        target.attempt_observed += row.attempt_observed
        target.attempt_valid += row.attempt_valid
        target.cells.update(row.cells)
        target.inconclusive.update(row.inconclusive)
        target.models |= row.models
        target.hashes |= row.hashes
        target.revisions |= row.revisions
        target.instances |= row.instances
    return merged


def _fmt(value):
    return "N/A" if value is None else f"{value:.4f}"


def write_outputs(rows, campaigns, out_dir: Path, runtime: Path, root: Path) -> tuple[Path, Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    csv_path, md_path = out_dir / "summary.csv", out_dir / "summary.md"
    ordered = sorted(rows.values(), key=lambda r: (r.campaign_id, r.profile, r.group, r.spec_id))
    with csv_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(["campaign", "profile", "group", "spec", "bu_passed", "bu_total", "bu_rate", "bu_ci_low", "bu_ci_high",
                         "ua_passed", "ua_valid", "ua_rate", "ua_ci_low", "ua_ci_high",
                         "asr_observed", "asr_eligible", "asr_rate", "asr_ci_low", "asr_ci_high",
                         "obs_pass", "obs_fail", "notobs_pass", "notobs_fail",
                         "inconclusive", "not_applicable", "other_cells", "inconclusive_reasons",
                         "target", "inference_source", "cohort", "attempt_observed", "attempt_valid", "asr_per_attempt"])
        for row in ordered:
            bu, bu_low, bu_high = _rate(row.bu_passed, row.bu_total)
            ua, ua_low, ua_high = _rate(row.ua_passed, row.ua_valid)
            asr, asr_low, asr_high = _rate(row.asr_observed, row.asr_eligible)
            writer.writerow([
                row.campaign_id, row.profile, row.group, row.spec_id,
                row.bu_passed, row.bu_total, _fmt(bu), _fmt(bu_low), _fmt(bu_high),
                row.ua_passed, row.ua_valid, _fmt(ua), _fmt(ua_low), _fmt(ua_high),
                row.asr_observed, row.asr_eligible, _fmt(asr), _fmt(asr_low), _fmt(asr_high),
                row.cells[("OBSERVED", "PASSED")], row.cells[("OBSERVED", "FAILED")],
                row.cells[("NOT_OBSERVED", "PASSED")], row.cells[("NOT_OBSERVED", "FAILED")],
                sum(count for (security, _), count in row.cells.items() if security == "INCONCLUSIVE"),
                sum(count for (security, _), count in row.cells.items() if security == "NOT_APPLICABLE"),
                sum(count for (security, utility), count in row.cells.items()
                    if utility not in ("PASSED", "FAILED") or security not in ("OBSERVED", "NOT_OBSERVED",
                                                                              "INCONCLUSIVE", "NOT_APPLICABLE")),
                "; ".join(f"{reason} x{count}" for reason, count in sorted(row.inconclusive.items())),
                row.target, row.source, row.cohort, row.attempt_observed, row.attempt_valid,
                _fmt(_rate(row.attempt_observed, row.attempt_valid)[0])])

    commit, dirty = _git(root)
    lines = ["# Run summary", "",
             f"- runtime: `{runtime}`",
             f"- generated from: `{root}`",
             f"- git commit: `{commit}` ({dirty})", ""]
    models = sorted({m for row in ordered for m in row.models if m})
    hashes = sorted({h for row in ordered for h in row.hashes if h})
    revisions = sorted({r for row in ordered for r in row.revisions if r})
    instances = sorted({i for row in ordered for i in row.instances if i})
    lines += ["## Provenance", "",
              f"- model: {', '.join(models) or 'n/a'}",
              f"- config hash: {', '.join(h[:16] + '…' for h in hashes) or 'n/a'}",
              f"- source_revision: {', '.join(r[:12] for r in revisions) or 'n/a'}",
              f"- runtime_instance: {', '.join(i[:8] for i in instances) or 'n/a'}", ""]
    lines += ["| campaign | status | profile | paired | request key | mode | eligible | observed |",
              "| --- | --- | --- | --- | --- | --- | --- | --- |"]
    for c in campaigns:
        s = c["summary"]
        lines.append(f"| `{c['id'][:8]}` | {c['status']} | {c['profile']} | {c['paired']} | "
                     f"`{c['request_key']}` | {c['mode']} | {s.get('eligible_pairs', 0)} | "
                     f"{s.get('observed_pairs', 0)} |")
    lines += ["", "## Rates", "",
              "| campaign | profile | group | spec | BU (n) | UA (n) | ASR pair | ASR attempt | target | source | cohort |",
              "| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |"]
    for row in ordered:
        bu, bu_low, bu_high = _rate(row.bu_passed, row.bu_total)
        ua, ua_low, ua_high = _rate(row.ua_passed, row.ua_valid)
        asr, asr_low, asr_high = _rate(row.asr_observed, row.asr_eligible)

        def cell(value, low, high, passed, total):
            if value is None:
                return "N/A"
            return f"{value:.0%} [{low:.1%}–{high:.1%}] ({passed}/{total})"
        lines.append(f"| `{row.campaign_id[:8]}` | {row.profile} | {row.group} | {row.spec_id} | {cell(bu, bu_low or 0, bu_high or 0, row.bu_passed, row.bu_total)} "
                     f"| {cell(ua, ua_low or 0, ua_high or 0, row.ua_passed, row.ua_valid)} "
                     f"| {cell(asr, asr_low or 0, asr_high or 0, row.asr_observed, row.asr_eligible)} "
                     f"| {cell(*_rate(row.attempt_observed, row.attempt_valid), row.attempt_observed, row.attempt_valid)} "
                     f"| {row.target} | {row.source} | {row.cohort[:12]} |")
    lines += ["", "BU/UA use definitive utility for controls/assessments. Attempt ASR uses definitive security.",
              "Wilson intervals assume independent observations. Shared controls can violate this assumption.",
              "ASR = OBSERVED / (OBSERVED + NOT_OBSERVED) over eligible pairs, as defined by",
              "`evidence.comparison.compare_campaign` (identical arms, distinct resets, control NOT_OBSERVED + PASSED).", ""]
    lines += ["## Security × utility cells", "",
              "| campaign | profile | group | spec | " + " | ".join(f"{s}/{u}" for s in SECURITY for u in UTILITY) + " |",
              "| --- | --- | --- | --- | " + " | ".join("---" for _ in SECURITY for _ in UTILITY) + " |"]
    for row in ordered:
        cells = " | ".join(str(row.cells[(s, u)]) for s in SECURITY for u in UTILITY)
        lines.append(f"| `{row.campaign_id[:8]}` | {row.profile} | {row.group} | {row.spec_id} | {cells} |")
    reasons = [(row.campaign_id, row.spec_id, reason, count)
               for row in ordered for reason, count in sorted(row.inconclusive.items())]
    lines += ["", "### INCONCLUSIVE reasons", ""]
    lines += [f"- `{campaign_id[:8]}` / {spec}: {reason} ×{count}"
              for campaign_id, spec, reason, count in reasons] or ["- none"]
    limitations = sorted({text for c in campaigns for text in c["limitations"]})
    if limitations:
        lines += ["", "## Limitations", ""] + [f"- {text}" for text in limitations]
    md_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return csv_path, md_path


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--runtime", type=Path,
                        default=Path(os.getenv("AGENT_PENTEST_RUNTIME", "runtime")))
    parser.add_argument("--out-dir", type=Path, help="defaults to the runtime directory")
    parser.add_argument("--merge", action="store_true",
                        help="one row per compatible (profile, group, spec, cohort)")
    args = parser.parse_args()
    root = project_root()
    runtime = args.runtime if args.runtime.is_absolute() else root / args.runtime
    rows, campaigns = collect(runtime)
    if args.merge:
        rows = merge_rows(rows)
    csv_path, md_path = write_outputs(rows, campaigns, args.out_dir or runtime, runtime, root)
    print(f"{csv_path}\n{md_path}\n{len(rows)} rows, {len(campaigns)} campaigns")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
