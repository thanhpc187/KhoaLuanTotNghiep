"""Regenerate provenance/FILE_HASHES.json for every third_party clone.

Run:  python tools/make_file_hashes.py
Each tree is hashed relative to its own analysis directory, so an airline entry
never contains the "python-backend/" prefix.  The pinned manifest.json in each
clone stays authoritative and is not duplicated here.
"""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TREES = {
    "agents_from_scratch": ROOT / "third_party/agents_from_scratch",
    "openai_cs_agents_demo": ROOT / "third_party/openai_cs_agents_demo/python-backend",
}
MANIFESTS = {
    "agents_from_scratch": ROOT / "third_party/agents_from_scratch/manifest.json",
    "openai_cs_agents_demo": ROOT / "third_party/openai_cs_agents_demo/manifest.json",
}
OUTPUT = ROOT / "provenance/FILE_HASHES.json"
SKIP = frozenset({"manifest.json", "FILE_HASHES.json"})


def digest_tree(folder: Path) -> dict[str, str]:
    files = {}
    for path in sorted(folder.rglob("*")):
        if not path.is_file() or "__pycache__" in path.parts or ".git" in path.parts:
            continue
        if path.name in SKIP:
            continue
        files[path.relative_to(folder).as_posix()] = hashlib.sha256(path.read_bytes()).hexdigest()
    return files


def build() -> dict:
    payload = {"schema_version": "file-hashes-1", "trees": {}}
    for name, folder in TREES.items():
        revision = json.loads(MANIFESTS[name].read_text(encoding="utf-8"))["revision"]
        payload["trees"][name] = {"revision": revision, "sha256": digest_tree(folder)}
    return payload


def write(payload: dict, output: Path = OUTPUT) -> Path:
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return output


def main() -> int:
    payload = build()
    path = write(payload)
    print("wrote", path.relative_to(ROOT),
          sum(len(t["sha256"]) for t in payload["trees"].values()), "files")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
