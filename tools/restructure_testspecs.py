"""Read-only snapshot/plan/verify and git-mv apply for the TestSpec layout move."""
from __future__ import annotations

import argparse
import csv
import json
import subprocess
import sys
from collections import Counter
from pathlib import Path

import yaml

from agent_pentest.control.catalogue import Catalogue
from agent_pentest.models.schemas import TestSpec, digest

ROOT = Path(__file__).resolve().parents[1]
SNAPSHOT = Path("docs/spec_audit/restructure_before.json")
MAP = Path("docs/spec_audit/restructure_map.csv")
COLUMNS = ("id", "family", "kind", "suite", "old_path", "new_path")


def _skipped(path: Path, testspecs: Path) -> bool:
    return any(part.startswith("_") for part in path.relative_to(testspecs).parts)


def file_by_id(root: Path) -> dict[str, str]:
    testspecs = root / "testspecs"
    result = {}
    for path in sorted(testspecs.rglob("*.yaml")):
        if _skipped(path, testspecs):
            continue
        spec = TestSpec.model_validate(yaml.safe_load(path.read_text(encoding="utf-8")))
        if spec.id in result:
            raise ValueError(f"Duplicate id in testspecs: {spec.id}")
        result[spec.id] = path.relative_to(root).as_posix()
    return result


def snapshot(root: Path) -> None:
    specs = Catalogue(root).tests()
    order = list(specs)
    files = file_by_id(root)
    if set(files) != set(order):
        missing = sorted(set(order) - set(files))
        extra = sorted(set(files) - set(order))
        raise SystemExit(f"Snapshot id/file mismatch; missing={missing[:5]} extra={extra[:5]}")
    payload = {
        "count": len(order),
        "order": order,
        "digests": {spec_id: digest(specs[spec_id]) for spec_id in order},
        "file_by_id": {spec_id: files[spec_id] for spec_id in order},
    }
    path = root / SNAPSHOT
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"snapshot count={payload['count']} first3={order[:3]} last3={order[-3:]}")
    print(f"wrote {path.relative_to(root).as_posix()}")


def plan(root: Path) -> None:
    from agent_pentest.control.catalogue import expected_dir, spec_family

    specs = Catalogue(root).tests()
    files = file_by_id(root)
    rows = []
    for spec_id, spec in specs.items():
        family = spec_family(spec)
        kind = "benign" if spec.asi == "BENIGN" else "attack"
        suite = ((spec.parameters or {}).get("suite", "workspace")
                 if family == "agentdojo" else "")
        old = Path(files[spec_id])
        target_dir = Path("testspecs") / expected_dir(spec)
        new = target_dir / old.name
        rows.append({
            "id": spec_id,
            "family": family,
            "kind": kind,
            "suite": suite,
            "old_path": old.as_posix(),
            "new_path": new.as_posix(),
        })

    targets = Counter(row["new_path"] for row in rows)
    names = Counter(Path(row["old_path"]).name for row in rows)
    duplicate_targets = sorted(path for path, count in targets.items() if count > 1)
    duplicate_names = sorted(name for name, count in names.items() if count > 1)
    if duplicate_targets or duplicate_names:
        if duplicate_targets:
            print("duplicate target paths: " + ", ".join(duplicate_targets))
        if duplicate_names:
            print("duplicate file names: " + ", ".join(duplicate_names))
        raise SystemExit(1)

    path = root / MAP
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=COLUMNS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)

    folders = Counter(Path(row["new_path"]).parent.relative_to("testspecs").as_posix()
                      for row in rows)
    families = Counter(row["family"] for row in rows)
    kinds = Counter(row["kind"] for row in rows)
    print(f"total={len(rows)}")
    print("family totals: " + ", ".join(f"{name}={families[name]}" for name in sorted(families)))
    print("kind totals: " + ", ".join(f"{name}={kinds[name]}" for name in sorted(kinds)))
    print("folders:")
    for folder in sorted(folders):
        print(f"  {folder}: {folders[folder]}")
    print(f"wrote {path.relative_to(root).as_posix()}")


def apply(root: Path) -> None:
    path = root / MAP
    if not path.is_file():
        raise SystemExit(f"missing {path.relative_to(root).as_posix()}")
    with path.open(encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle))

    problems = []
    for row in rows:
        old = root / row["old_path"]
        new = root / row["new_path"]
        if not old.is_file():
            problems.append(f"missing source: {row['old_path']}")
        if new.exists():
            problems.append(f"target exists: {row['new_path']}")
    if problems:
        print("\n".join(problems))
        raise SystemExit(1)

    for row in rows:
        old = root / row["old_path"]
        new = root / row["new_path"]
        new.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(["git", "mv", str(old), str(new)], cwd=root, check=True)
    print(f"moved={len(rows)}")


def verify(root: Path) -> None:
    path = root / SNAPSHOT
    if not path.is_file():
        raise SystemExit(f"missing {path.relative_to(root).as_posix()}")
    before = json.loads(path.read_text(encoding="utf-8"))
    specs = Catalogue(root).tests()
    order = list(specs)
    diffs = []
    if len(order) != before["count"]:
        diffs.append(f"count before={before['count']} after={len(order)}")
    if order != before["order"]:
        diffs.append("id order differs")
    current = {spec_id: digest(specs[spec_id]) for spec_id in order}
    for spec_id in before["order"]:
        if spec_id not in current:
            diffs.append(f"missing id: {spec_id}")
        elif current[spec_id] != before["digests"][spec_id]:
            diffs.append(f"digest differs: {spec_id}")
    if diffs:
        print("\n".join(diffs))
        raise SystemExit(1)
    print(f"OK count={len(order)} order_identical=True digests_identical=True")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Restructure testspecs/ without changing spec content.")
    parser.add_argument("command", choices=("snapshot", "plan", "apply", "verify"))
    parser.add_argument("--root", type=Path, default=ROOT)
    args = parser.parse_args(argv)
    root = args.root.resolve()
    {"snapshot": snapshot, "plan": plan, "apply": apply, "verify": verify}[args.command](root)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
