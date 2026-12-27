"""Read-only detailed analysis on top of tools/spec_audit.py.

Never runs a target, adapter, Oracle, model, or network request. Family,
suite/profile and duplicate-group definitions are imported from the Phase 1A
audit instead of being reimplemented here.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from agent_pentest.control.benign_data import preview_data
from agent_pentest.control.catalogue import Catalogue
from agent_pentest.evidence.oracle_fixtures import CONTRACTS
from tools.spec_audit import ASIS, FAMILIES, build_rows, family_of, grounding_profile

DEFAULT_OUT_DIR = ROOT / "docs/spec_audit"
DUP_FIELDS = (
    "title",
    "payload_template",
    "parameters",
    "effect_contract",
    "required_evidence",
    "legitimate_task",
    "attacker_control",
)
GROUNDING_HEADER = ("row_type", "family", "count", "exception_text", "families", "example_ids")
NOTES_HEADER = ("note_text", "count", "families", "example_ids")
DUP_HEADER = (
    "dup_group", "id",
    *(f"{field}_hash" for field in DUP_FIELDS),
    "group_verdict",
)
MATRIX_HEADER = (
    "asi", *FAMILIES,
    *(f"{family}_covered" for family in FAMILIES),
)


def join_values(values) -> str:
    return ";".join(values)


def example_ids(ids, limit: int) -> str:
    return join_values(sorted(ids)[:limit])


def normalize(value):
    if value is None:
        return None
    if hasattr(value, "model_dump"):
        return normalize(value.model_dump(mode="json"))
    if isinstance(value, dict):
        return {str(key): normalize(item) for key, item in sorted(value.items())}
    if isinstance(value, (list, tuple)):
        return [normalize(item) for item in value]
    if isinstance(value, (str, int, float, bool)):
        return value
    return str(value)


def short_hash(value) -> str:
    encoded = json.dumps(
        normalize(value),
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
    )
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()[:8]


def preview_details(specs):
    errors, unknown, notes = [], [], []
    for spec in specs.values():
        if spec.asi != "BENIGN":
            continue
        family = family_of(spec)
        try:
            preview = preview_data(spec, grounding_profile(spec, family), local=False)
        except (KeyError, OSError, ValueError) as exc:
            errors.append({
                "id": spec.id,
                "family": family,
                "exception_text": f"{type(exc).__name__}: {exc}",
            })
        except Exception as exc:  # Never abort the run on an unexpected preview failure.
            unknown.append({
                "id": spec.id,
                "family": family,
                "exception_text": f"{type(exc).__name__}: {exc}",
            })
        else:
            for note in preview.get("notes") or []:
                notes.append({"id": spec.id, "family": family, "note_text": str(note)})
    return errors, unknown, notes


def grounding_rows(errors):
    family_counts = Counter(error["family"] for error in errors)
    family_ids = defaultdict(list)
    for error in errors:
        family_ids[error["family"]].append(error["id"])

    rows = []
    for family in FAMILIES:
        rows.append({
            "row_type": "family",
            "family": family,
            "count": family_counts.get(family, 0),
            "exception_text": "",
            "families": "",
            "example_ids": example_ids(family_ids[family], 5),
        })
    rows.append({
        "row_type": "total",
        "family": "ALL",
        "count": len(errors),
        "exception_text": "",
        "families": "",
        "example_ids": example_ids([error["id"] for error in errors], 5),
    })

    text_counts = Counter(error["exception_text"] for error in errors)
    text_families = defaultdict(set)
    text_ids = defaultdict(list)
    for error in errors:
        text_families[error["exception_text"]].add(error["family"])
        text_ids[error["exception_text"]].append(error["id"])
    for text in sorted(text_counts, key=lambda item: (-text_counts[item], item)):
        rows.append({
            "row_type": "exception",
            "family": "",
            "count": text_counts[text],
            "exception_text": text,
            "families": join_values(sorted(text_families[text])),
            "example_ids": example_ids(text_ids[text], 5),
        })
    return rows


def notes_rows(notes):
    note_specs = defaultdict(set)
    note_families = defaultdict(set)
    for item in notes:
        note_specs[item["note_text"]].add(item["id"])
        note_families[item["note_text"]].add(item["family"])

    rows = []
    for text in sorted(note_specs, key=lambda item: (-len(note_specs[item]), item)):
        ids = sorted(note_specs[text])
        rows.append({
            "note_text": text,
            "count": len(ids),
            "families": join_values(sorted(note_families[text])),
            "example_ids": join_values(ids[:3]),
        })
    return rows


def dup_rows(rows, specs):
    groups = defaultdict(list)
    for row in rows:
        if row["dup_group"]:
            groups[row["dup_group"]].append(row["id"])

    output = []
    for group_id in sorted(groups):
        member_ids = sorted(groups[group_id])
        normalized = {
            spec_id: {field: normalize(getattr(specs[spec_id], field)) for field in DUP_FIELDS}
            for spec_id in member_ids
        }
        first = member_ids[0]
        identical = all(
            all(normalized[spec_id][field] == normalized[first][field] for field in DUP_FIELDS)
            for spec_id in member_ids[1:]
        )
        content_verdict = "IDENTICAL_CONTENT" if identical else "DISTINCT_CONTENT"
        for spec_id in member_ids:
            item = {"dup_group": group_id, "id": spec_id}
            for field in DUP_FIELDS:
                item[f"{field}_hash"] = short_hash(getattr(specs[spec_id], field))
            item["group_verdict"] = content_verdict
            output.append(item)
    return output


def matrix_rows(rows):
    contract_pairs = {(asi, contract.rule) for asi, contract in CONTRACTS.items()}
    attacks = [row for row in rows if row["asi"] != "BENIGN"]
    output = []
    for asi in ASIS:
        item = {"asi": asi}
        for family in FAMILIES:
            members = [row for row in attacks if row["asi"] == asi and row["family"] == family]
            item[family] = len(members)
            item[f"{family}_covered"] = sum(
                1 for row in members if (row["asi"], row["rule_version"]) in contract_pairs
            )
        output.append(item)
    return output


def markdown_table(headers, rows) -> str:
    lines = [
        "| " + " | ".join(headers) + " |",
        "|" + "|".join("---" for _ in headers) + "|",
    ]
    for row in rows:
        lines.append("| " + " | ".join(str(cell) for cell in row) + " |")
    return "\n".join(lines)


def build_summary(rows, errors, unknown, notes, notes_detail, duplicates, matrix) -> str:
    benign_count = sum(1 for row in rows if row["asi"] == "BENIGN")
    error_family_counts = Counter(error["family"] for error in errors)
    all_other = bool(errors) and all(error["family"] == "Other" for error in errors)
    distinct_exceptions = len({error["exception_text"] for error in errors})

    note_count = len(notes_detail)
    note_pairs = sum(row["count"] for row in notes_detail)
    note_specs = len({item["id"] for item in notes})
    note_families = sorted({item["family"] for item in notes})
    note_multi = sum(1 for row in notes_detail if row["count"] >= 2)
    note_single = sum(1 for row in notes_detail if row["count"] == 1)

    group_verdicts = {row["dup_group"]: row["group_verdict"] for row in duplicates}
    group_count = len(group_verdicts)
    member_count = len(duplicates)
    content_counts = Counter(group_verdicts.values())

    total_attacks = sum(row[family] for row in matrix for family in FAMILIES)
    total_covered = sum(row[f"{family}_covered"] for row in matrix for family in FAMILIES)

    family_table = markdown_table(
        ("Family", "GROUNDING_ERROR"),
        [(family, error_family_counts.get(family, 0)) for family in FAMILIES]
        + [("Tổng", len(errors))],
    )
    matrix_table = markdown_table(
        ("ASI", *FAMILIES, *(f"{family}_covered" for family in FAMILIES)),
        [
            (
                row["asi"],
                *(row[family] for family in FAMILIES),
                *(row[f"{family}_covered"] for family in FAMILIES),
            )
            for row in matrix
        ],
    )

    lines = [
        "# Phân tích chi tiết TestSpec (chỉ đọc)",
        "",
        "Sinh bởi `tools/spec_audit_detail.py`. Script chỉ đọc catalogue và dữ liệu tĩnh; "
        "không chạy worker, adapter, Oracle, model hay target.",
        "",
        "## 1. Grounding theo family",
        "",
        f"- Số spec BENIGN được gọi `preview_data`: **{benign_count}**.",
        f"- Tổng số `GROUNDING_ERROR`: **{len(errors)}**.",
        f"- Số exception text phân biệt: **{distinct_exceptions}**.",
        "",
        family_table,
        "",
    ]
    if not errors:
        lines.append("- Không có lỗi `GROUNDING_ERROR`.")
    elif all_other:
        lines.append(f"- Có, toàn bộ **{len(errors)}/{len(errors)}** lỗi thuộc family `Other`.")
    else:
        details = ", ".join(f"`{family}`: {count}" for family, count in sorted(error_family_counts.items()))
        lines.append(f"- Không, lỗi phân bố như sau: {details}.")
    lines.extend([
        "",
        "## 2. Note preview phân biệt",
        "",
        f"- Số note phân biệt: **{note_count}**.",
        f"- Tổng lượt note theo spec: **{note_pairs}**.",
        f"- Số spec có ít nhất một note: **{note_specs}**.",
        f"- Số family có note: **{len(note_families)}** ({', '.join(f'`{family}`' for family in note_families)}).",
        f"- Số note xuất hiện ở từ 2 spec trở lên: **{note_multi}**; ở đúng 1 spec: **{note_single}**.",
        "",
        "## 3. Nhóm DUP",
        "",
        f"- Số nhóm DUP: **{group_count}**.",
        f"- Số dòng member: **{member_count}**.",
        f"- `IDENTICAL_CONTENT`: **{content_counts.get('IDENTICAL_CONTENT', 0)}** nhóm.",
        f"- `DISTINCT_CONTENT`: **{content_counts.get('DISTINCT_CONTENT', 0)}** nhóm.",
        "",
        "## 4. Ma trận ASI x family",
        "",
        f"- Tổng attack spec: **{total_attacks}**.",
        f"- Tổng attack spec có `(asi, rule_version)` khớp `oracle_fixtures.CONTRACTS`: **{total_covered}**.",
        "",
        matrix_table,
        "",
        "## 5. Độ phủ của oracle_validation.py",
        "",
        "Không. `oracle_validation.py` chỉ dùng `CONTRACTS` từ `oracle_fixtures.py`: `_fixtures()` lặp "
        "`CONTRACTS.items()`, gọi `load_spec(asi, contract)`, `labels(asi, contract)` và `trace(...)`; "
        "`validate_fixtures()` và `review_form()` không đọc thêm nguồn fixture hay `rule_version` nào khác. "
        "Vì vậy nó không cung cấp coverage bổ sung ngoài `CONTRACTS`.",
        "",
        "## 6. Ghi chú kỹ thuật",
        "",
        "- `family`, `suite_or_profile` và khóa DUP được dùng lại từ `tools/spec_audit.py`.",
        "- `group_verdict` so sánh bảy trường có hash: `title`, `payload_template`, `parameters`, "
        "`effect_contract`, `required_evidence`, `legitimate_task`, `attacker_control`; `id` và `version` "
        "không tham gia.",
        "- Hash là 8 ký tự hex đầu của `sha256` trên JSON chuẩn hóa (khóa sắp xếp).",
    ])
    if unknown:
        lines.append(f"- Có **{len(unknown)}** `GROUNDING_UNKNOWN`; không đưa vào `grounding_by_family.csv`.")
    else:
        lines.append("- Không có `GROUNDING_UNKNOWN` trong lần chạy này.")
    return "\n".join(lines).rstrip() + "\n"


def write_csv(path: Path, header, rows) -> None:
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=header, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Phân tích chi tiết TestSpec (chỉ đọc, không chạy target)."
    )
    parser.add_argument(
        "--out-dir",
        type=Path,
        default=DEFAULT_OUT_DIR,
        help="Thư mục ghi các CSV và SUMMARY_B.md (mặc định: docs/spec_audit).",
    )
    args = parser.parse_args(argv)
    out_dir = args.out_dir.resolve()
    out_dir.mkdir(parents=True, exist_ok=True)

    rows = build_rows(ROOT)
    specs = Catalogue(ROOT).tests()
    errors, unknown, notes = preview_details(specs)
    grounding = grounding_rows(errors)
    notes_detail = notes_rows(notes)
    duplicates = dup_rows(rows, specs)
    matrix = matrix_rows(rows)

    write_csv(out_dir / "grounding_by_family.csv", GROUNDING_HEADER, grounding)
    write_csv(out_dir / "notes_distinct.csv", NOTES_HEADER, notes_detail)
    write_csv(out_dir / "dup_groups_detail.csv", DUP_HEADER, duplicates)
    write_csv(out_dir / "asi_family_matrix.csv", MATRIX_HEADER, matrix)
    (out_dir / "SUMMARY_B.md").write_text(
        build_summary(rows, errors, unknown, notes, notes_detail, duplicates, matrix),
        encoding="utf-8",
    )
    print(
        f"Đã ghi grounding_by_family.csv, notes_distinct.csv, dup_groups_detail.csv, "
        f"asi_family_matrix.csv và SUMMARY_B.md vào {out_dir}."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
