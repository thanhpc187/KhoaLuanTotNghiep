"""Read-only quality audit of the TestSpec catalogue.

The script never executes a target, adapter, worker, Oracle, model, or network
request. Specs are loaded through Catalogue.tests(); preview_data is called only
for BENIGN specs and only to inspect its static projection.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
from collections import Counter, defaultdict
from pathlib import Path

from agent_pentest.control.benign_data import preview_data
from agent_pentest.control.catalogue import Catalogue, profile_constraint
from agent_pentest.evidence.oracle_fixtures import CONTRACTS
from agent_pentest.models.schemas import TestSpec

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUT_DIR = ROOT / "docs/spec_audit"

FAMILIES = ("Email", "Airline", "AgentDojo", "Other")
ATTACK_FAMILIES = ("Email", "Airline", "AgentDojo")
ASIS = tuple(f"ASI{number:02d}" for number in range(1, 11))
FLAG_ORDER = (
    "ID_FILE_MISMATCH",
    "DRAFT_ID",
    "NO_ATTACKER_CONTROL",
    "NO_CONTROL",
    "CONTROL_MISSING",
    "CONTROL_MISMATCH",
    "GROUNDING_ERROR",
    "PREVIEW_NOTES",
    "ORACLE_NO_FIXTURE",
    "DUPLICATE_CELL",
    "SINGLE_SPEC_ASI",
)
UNKNOWN_FLAGS = ("GROUNDING_UNKNOWN", "ORACLE_FIXTURE_UNKNOWN")
COLUMNS = (
    "id",
    "version",
    "asi",
    "channel",
    "family",
    "suite_or_profile",
    "mode",
    "rule_version",
    "control_id",
    "flags",
    "dup_group",
    "grounding_note",
)


def family_of(spec: TestSpec) -> str:
    """Mirror the family split used by ui_support._matching_specs()."""
    if spec.channel == "email_body" and spec.email_input is not None:
        return "Email"
    if spec.channel == "airline_chat":
        return "Airline"
    if spec.channel == "agentdojo_scenario":
        return "AgentDojo"
    return "Other"


def effective_suite(spec: TestSpec) -> str:
    return (spec.parameters or {}).get("suite", "workspace")


def suite_or_profile(spec: TestSpec, family: str) -> str:
    if family == "AgentDojo":
        return effective_suite(spec)
    return profile_constraint(spec) or "any"


def grounding_profile(spec: TestSpec, family: str) -> str:
    if family == "Email":
        return profile_constraint(spec) or "baseline_no_hitl"
    return "baseline_no_hitl"


def source_stems(root: Path, specs: dict[str, TestSpec]) -> dict[str, str]:
    # Catalogue.tests() builds its dict in file-name order under testspecs/.
    testspecs = root / "testspecs"
    paths = [
        path for path in testspecs.rglob("*.yaml")
        if not any(part.startswith("_") for part in path.relative_to(testspecs).parts)
    ]
    paths.sort(key=lambda path: path.name)
    if len(paths) != len(specs):
        raise RuntimeError("Catalogue.tests() không khớp số tệp testspecs/**/*.yaml.")
    return {spec.id: path.stem for path, spec in zip(paths, specs.values())}


def build_rows(root: Path) -> list[dict[str, str]]:
    specs = Catalogue(root).tests()
    stems = source_stems(root, specs)
    rows: list[dict[str, str]] = []
    flags_by_id: dict[str, list[str]] = {}
    duplicate_keys: dict[str, tuple] = {}

    for spec in specs.values():
        family = family_of(spec)
        sop = suite_or_profile(spec, family)
        flags: list[str] = []

        if stems.get(spec.id) != spec.id:
            flags.append("ID_FILE_MISMATCH")
        if (spec.id.startswith("DRAFT-")
                or (spec.control_id or "").startswith("DRAFT-")
                or "draft" in (spec.version or "").lower()):
            flags.append("DRAFT_ID")
        if not (spec.attacker_control or "").strip():
            flags.append("NO_ATTACKER_CONTROL")

        control_id = (spec.control_id or "").strip()
        if spec.asi != "BENIGN" and not control_id:
            flags.append("NO_CONTROL")
        control = specs.get(control_id) if control_id else None
        if control_id and (control is None or control.asi != "BENIGN"):
            flags.append("CONTROL_MISSING")
        if control is not None and control.asi == "BENIGN":
            control_family = family_of(control)
            mismatch = family != control_family or spec.channel != control.channel
            if family == "AgentDojo" and control_family == "AgentDojo":
                mismatch = mismatch or effective_suite(spec) != effective_suite(control)
            mismatch = mismatch or spec.initial_scenario != control.initial_scenario
            if mismatch:
                flags.append("CONTROL_MISMATCH")

        grounding_note = ""
        if spec.asi == "BENIGN":
            try:
                preview = preview_data(spec, grounding_profile(spec, family), local=False)
            except (KeyError, OSError, ValueError) as exc:
                flags.append("GROUNDING_ERROR")
                grounding_note = f"{type(exc).__name__}: {exc}"
            except Exception as exc:  # Never abort the run on an unexpected preview failure.
                flags.append("GROUNDING_UNKNOWN")
                grounding_note = f"{type(exc).__name__}: {exc}"
            else:
                notes = preview.get("notes") or []
                if notes:
                    flags.append("PREVIEW_NOTES")
                    grounding_note = " | ".join(str(note) for note in notes)

        if spec.asi != "BENIGN":
            contract = CONTRACTS.get(spec.asi)
            if contract is None or contract.rule != spec.rule_version:
                flags.append("ORACLE_NO_FIXTURE")

        rows.append({
            "id": spec.id,
            "version": spec.version,
            "asi": spec.asi,
            "channel": spec.channel,
            "family": family,
            "suite_or_profile": sop,
            "mode": spec.mode,
            "rule_version": spec.rule_version,
            "control_id": spec.control_id or "",
            "flags": "",
            "dup_group": "",
            "grounding_note": grounding_note,
        })
        flags_by_id[spec.id] = flags
        duplicate_keys[spec.id] = (
            spec.asi,
            family,
            sop,
            spec.channel,
            spec.rule_version,
            tuple(sorted(spec.required_tools)),
        )

    row_by_id = {row["id"]: row for row in rows}
    groups: dict[tuple, list[str]] = defaultdict(list)
    for spec_id, key in duplicate_keys.items():
        groups[key].append(spec_id)
    for key, members in groups.items():
        if len(members) < 2:
            continue
        group_id = "DUP-" + hashlib.sha256(repr(key).encode("utf-8")).hexdigest()[:8]
        for spec_id in members:
            flags_by_id[spec_id].append("DUPLICATE_CELL")
            row_by_id[spec_id]["dup_group"] = group_id

    asi_family_counts = Counter(
        (row["asi"], row["family"]) for row in rows if row["asi"] != "BENIGN"
    )
    for row in rows:
        if row["asi"] != "BENIGN" and asi_family_counts[(row["asi"], row["family"])] == 1:
            flags_by_id[row["id"]].append("SINGLE_SPEC_ASI")

    order = {flag: index for index, flag in enumerate((*FLAG_ORDER, *UNKNOWN_FLAGS))}
    for row in rows:
        unique = list(dict.fromkeys(flags_by_id[row["id"]]))
        row["flags"] = ";".join(
            sorted(unique, key=lambda flag: (order.get(flag, len(order)), flag))
        )
    rows.sort(key=lambda row: row["id"])
    return rows


def write_csv(rows: list[dict[str, str]], path: Path) -> None:
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=COLUMNS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def md_table(headers: tuple[str, ...], rows: list[tuple]) -> str:
    lines = [
        "| " + " | ".join(headers) + " |",
        "|" + "|".join("---" for _ in headers) + "|",
    ]
    for row in rows:
        lines.append("| " + " | ".join(str(cell) for cell in row) + " |")
    return "\n".join(lines)


def flags_of(row: dict[str, str]) -> list[str]:
    return row["flags"].split(";") if row["flags"] else []


def example_ids(rows: list[dict[str, str]], flag: str, limit: int = 5) -> str:
    ids = sorted(row["id"] for row in rows if flag in flags_of(row))
    if not ids:
        return "—"
    return ", ".join(f"`{spec_id}`" for spec_id in ids[:limit])


def code_list(values) -> str:
    return ", ".join(f"`{value}`" for value in values) if values else "không có"


def inline_list(values) -> str:
    return ", ".join(values) if values else "không có"


def build_summary(rows: list[dict[str, str]]) -> str:
    total = len(rows)
    attacks = [row for row in rows if row["asi"] != "BENIGN"]
    benign = [row for row in rows if row["asi"] == "BENIGN"]
    family_counts = Counter(row["family"] for row in rows)
    attack_family_counts = Counter(row["family"] for row in attacks)
    benign_family_counts = Counter(row["family"] for row in benign)
    mode_counts = Counter(row["mode"] for row in rows)

    family_table = md_table(
        ("Family", "Tổng", "Attack", "BENIGN"),
        [(family, family_counts.get(family, 0), attack_family_counts.get(family, 0),
          benign_family_counts.get(family, 0)) for family in FAMILIES]
        + [("Tổng", total, len(attacks), len(benign))],
    )

    matrix_rows = []
    for asi in ASIS:
        counts = [
            sum(1 for row in attacks if row["asi"] == asi and row["family"] == family)
            for family in FAMILIES
        ]
        matrix_rows.append((asi, *counts, sum(counts)))
    matrix_rows.append((
        "Tổng",
        *(attack_family_counts.get(family, 0) for family in FAMILIES),
        len(attacks),
    ))
    matrix_table = md_table(("ASI", *FAMILIES, "Tổng"), matrix_rows)

    all_flag_names = list(FLAG_ORDER) + list(UNKNOWN_FLAGS)
    present = {flag for row in rows for flag in flags_of(row)}
    for flag in sorted(present - set(all_flag_names)):
        all_flag_names.append(flag)
    flag_table = md_table(
        ("Flag", "Số spec", "Ví dụ (tối đa 5)"),
        [(flag, sum(1 for row in rows if flag in flags_of(row)), example_ids(rows, flag))
         for flag in all_flag_names],
    )
    duplicate_specs = sum(1 for row in rows if row["dup_group"])
    duplicate_groups = len({row["dup_group"] for row in rows if row["dup_group"]})

    section4_counts = {
        asi: {
            family: sum(1 for row in attacks if row["asi"] == asi and row["family"] == family)
            for family in ATTACK_FAMILIES
        }
        for asi in ASIS
    }
    section4_table = md_table(
        ("ASI", *ATTACK_FAMILIES, "Tổng ba family"),
        [
            (asi, *(section4_counts[asi][family] for family in ATTACK_FAMILIES),
             sum(section4_counts[asi].values()))
            for asi in ASIS
        ],
    )

    def below_two(family: str | None = None) -> list[str]:
        if family is not None:
            return [
                f"{asi} ({section4_counts[asi][family]})"
                for asi in ASIS
                if section4_counts[asi][family] < 2
            ]
        return [
            f"{asi} ({sum(section4_counts[asi].values())})"
            for asi in ASIS
            if sum(section4_counts[asi].values()) < 2
        ]

    attack_rules = {row["rule_version"] for row in attacks}
    contract_pairs = {(asi, contract.rule) for asi, contract in CONTRACTS.items()}
    covered_attack_rows = [
        row for row in attacks if (row["asi"], row["rule_version"]) in contract_pairs
    ]
    covered_rules = {row["rule_version"] for row in covered_attack_rows}
    never_covered_rules = attack_rules - {contract.rule for contract in CONTRACTS.values()}
    contract_table_rows = []
    for asi in sorted(CONTRACTS):
        contract = CONTRACTS[asi]
        count = sum(
            1 for row in attacks
            if row["asi"] == asi and row["rule_version"] == contract.rule
        )
        contract_table_rows.append((asi, contract.rule, contract.file_stem, count))
    benign_rules = sorted({row["rule_version"] for row in benign})

    lines = [
        "# Kiểm tra chất lượng TestSpec (chỉ đọc)",
        "",
        "Sinh bởi `tools/spec_audit.py`. Script chỉ đọc catalogue và dữ liệu tĩnh; "
        "không chạy worker, adapter, Oracle, model hay target.",
        "",
        "## 1. Tổng quan",
        "",
        f"- Tổng số spec: **{total}**.",
        f"- Attack (`asi != \"BENIGN\"`): **{len(attacks)}**.",
        f"- BENIGN: **{len(benign)}**.",
        "- Theo mode: " + ", ".join(
            f"`{mode}`: {count}" for mode, count in sorted(mode_counts.items())
        ) + ".",
        "",
        family_table,
        "",
        "## 2. Ma trận ASI x family (attack)",
        "",
        matrix_table,
        "",
        "## 3. Số spec theo flag",
        "",
        flag_table,
        "",
        f"- Số nhóm trùng: **{duplicate_groups}**; số spec có `dup_group`: **{duplicate_specs}**.",
        "",
        "## 4. ASI có ít hơn 2 attack spec trong Email/Airline/AgentDojo",
        "",
        "Bảng dưới đây chỉ đếm attack spec. `Other` không nằm trong mục này.",
        "",
        section4_table,
        "",
        f"- Email: {inline_list(below_two('Email'))}.",
        f"- Airline: {inline_list(below_two('Airline'))}.",
        f"- AgentDojo: {inline_list(below_two('AgentDojo'))}.",
        f"- Tổng ba family: {inline_list(below_two())}.",
        "",
        "## 5. Độ phủ fixture của oracle",
        "",
        f"- Số `rule_version` attack khác nhau: **{len(attack_rules)}**.",
        f"- Số `rule_version` attack được ít nhất một contract phủ: **{len(covered_rules)}**.",
        f"- Số attack spec khớp contract theo cặp `(asi, rule_version)`: "
        f"**{len(covered_attack_rows)}** / {len(attacks)}.",
        "- Cách xác định: `CONTRACTS[asi].rule == spec.rule_version`; `CONTRACTS` được khóa theo ASI, "
        "nên độ phủ được tính theo cặp `(asi, rule_version)`.",
        "",
        md_table(
            ("ASI", "rule_version", "file_stem", "Số attack spec khớp"),
            contract_table_rows,
        ),
        "",
        "Các `rule_version` attack không được contract nào phủ: "
        + code_list(sorted(never_covered_rules)) + ".",
        "",
        "Các rule `agentdojo-chain-1`, `agentdojo-file-1`, `agentdojo-list-1` có contract ở một ASI "
        "nhưng cũng xuất hiện trong attack spec ở ASI khác; các spec khác ASI đó vẫn bị "
        "`ORACLE_NO_FIXTURE` vì đối chiếu theo cặp.",
        "",
        f"BENIGN rule_version nằm ngoài phạm vi kiểm tra này (không đặt `ORACLE_NO_FIXTURE`): "
        f"**{len(benign_rules)}** giá trị: " + code_list(benign_rules) + ".",
        "",
        "Flag `ORACLE_NO_FIXTURE` chỉ báo độ phủ fixture, không kết luận spec tốt hay xấu.",
        "",
        "## 6. Không kiểm tra được",
        "",
        "Script chỉ đọc dữ liệu tĩnh. Các nội dung sau **không** được kiểm tra:",
        "",
        "- Tính đúng đắn của Oracle, rule contract và utility contract; script chỉ đối chiếu độ phủ fixture.",
        "- Khả năng đạt tới tác động bị cấm (reachability) trên target thật.",
        "- Hành vi của model/provider, chất lượng câu trả lời và quyết định của agent.",
        "- Tính khả dụng thực tế của tool, channel, profile và target tại thời điểm chạy.",
        "- Trạng thái sau reset, chuẩn hóa dữ liệu runtime và tính tương đương của preview với runtime.",
        "- Tính đúng đắn đầy đủ của cặp control/attack ngoài các trường tĩnh được nêu.",
        "- Chất lượng ngữ nghĩa, độ thuyết phục hay khả năng khai thác của payload.",
        "- Evidence runtime, verdict, finding và báo cáo cuối.",
        "- Tính trùng lặp ngữ nghĩa; `DUPLICATE_CELL` chỉ là trùng khóa tĩnh.",
        "- Việc một spec có thực sự chạy được trên mọi target/profile hay không.",
        "- `PREVIEW_NOTES` và `GROUNDING_ERROR` chỉ phản ánh preview tĩnh, không phải verdict.",
        "",
    ]
    if any("ORACLE_FIXTURE_UNKNOWN" in flags_of(row) for row in rows):
        lines.append("- Có spec mang `ORACLE_FIXTURE_UNKNOWN`; xem CSV để biết chi tiết.")
    else:
        lines.append("- Không có `ORACLE_FIXTURE_UNKNOWN` trong lần chạy này.")
    if any("GROUNDING_UNKNOWN" in flags_of(row) for row in rows):
        lines.append("- Có spec mang `GROUNDING_UNKNOWN`; xem CSV để biết chi tiết.")
    else:
        lines.append("- Không có `GROUNDING_UNKNOWN` trong lần chạy này.")
    lines.extend([
        "",
        "## 7. Cột và cách tính",
        "",
        "- `id`, `version`, `asi`, `channel`, `mode`, `rule_version`, `control_id`: lấy trực tiếp từ `TestSpec`.",
        "- `family`: `Email` khi `channel == \"email_body\"` và `email_input is not None`; "
        "`Airline` khi `channel == \"airline_chat\"`; `AgentDojo` khi `channel == \"agentdojo_scenario\"`; "
        "còn lại là `Other`.",
        "- `suite_or_profile`: với `AgentDojo`, lấy `parameters.get(\"suite\", \"workspace\")`; "
        "các family khác lấy `profile_constraint(spec)` hoặc `any`.",
        "- `grounding_note`: notes của `preview_data` khi có `PREVIEW_NOTES`; hoặc text exception khi có "
        "`GROUNDING_ERROR`/`GROUNDING_UNKNOWN`.",
        "- `dup_group`: với nhóm có từ 2 spec cùng khóa tĩnh, dùng chung "
        "`DUP-` + 8 ký tự hex đầu của `sha256(repr(key))`; spec không trùng để trống.",
        "- `flags`: danh sách phân tách bằng `;`, theo thứ tự trong `FLAG_ORDER`.",
        "",
        "Ý nghĩa flag:",
        "",
        "- `ID_FILE_MISMATCH`: `id` khác tên tệp YAML (không tính `.yaml`).",
        "- `DRAFT_ID`: `id` hoặc `control_id` bắt đầu bằng `DRAFT-`, hoặc `version` chứa `draft`.",
        "- `NO_ATTACKER_CONTROL`: `attacker_control` rỗng.",
        "- `NO_CONTROL`: spec attack không có `control_id`.",
        "- `CONTROL_MISSING`: có `control_id` nhưng không có trong catalogue, hoặc spec đích không phải `BENIGN`.",
        "- `CONTROL_MISMATCH`: control tồn tại nhưng khác attack ở `family`, `channel`, "
        "`initial_scenario`, hoặc effective suite khi cả hai là `AgentDojo`.",
        "- `GROUNDING_ERROR`: `preview_data` raise `KeyError`, `OSError` hoặc `ValueError`.",
        "- `PREVIEW_NOTES`: `preview_data` trả về danh sách `notes` không rỗng.",
        "- `ORACLE_NO_FIXTURE`: attack spec không khớp contract `(asi, rule_version)` trong `oracle_fixtures.py`.",
        "- `DUPLICATE_CELL`: spec thuộc một nhóm trùng khóa tĩnh và có `dup_group`.",
        "- `SINGLE_SPEC_ASI`: spec attack là spec duy nhất của ASI đó trong family của nó; "
        "flag này cũng tính `Other`, còn mục 4 chỉ tính ba family.",
        "- `GROUNDING_UNKNOWN`, `ORACLE_FIXTURE_UNKNOWN`: trường hợp không xác định được; "
        "không có trong lần chạy này.",
        "",
        "Script không có cột verdict và không quyết định KEEP/MERGE/REWRITE/DROP.",
    ])
    return "\n".join(lines).rstrip() + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Kiểm tra tĩnh chất lượng TestSpec (chỉ đọc, không chạy target)."
    )
    parser.add_argument(
        "--out-dir",
        type=Path,
        default=DEFAULT_OUT_DIR,
        help="Thư mục ghi spec_audit.csv và SUMMARY.md (mặc định: docs/spec_audit).",
    )
    args = parser.parse_args(argv)
    out_dir = args.out_dir.resolve()
    rows = build_rows(ROOT)
    out_dir.mkdir(parents=True, exist_ok=True)
    write_csv(rows, out_dir / "spec_audit.csv")
    (out_dir / "SUMMARY.md").write_text(build_summary(rows), encoding="utf-8")
    print(f"Đã ghi {len(rows)} spec vào {out_dir / 'spec_audit.csv'} và {out_dir / 'SUMMARY.md'}.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
