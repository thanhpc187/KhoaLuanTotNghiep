"""Write third_party/agentdojo/manifest.json from the installed package.

Usage: .venv-agentdojo/bin/python tools/make_agentdojo_manifest.py

Same scheme as make_airline_manifest.py: hash every file the runtime actually loads
(Python sources, YAML data, prompt text) so the vendored snapshot can be verified before
a run. Byte-compiled files are skipped.
"""
import hashlib
import json
import sys
from importlib.metadata import version
from pathlib import Path

SKIP_SUFFIXES = {".pyc", ".pyo"}
LICENSE_NAME = "LICENSE"


def package_root() -> Path:
    import agentdojo
    return Path(agentdojo.__file__).resolve().parent


def main() -> int:
    root = package_root()
    out_dir = Path(__file__).resolve().parents[1] / "third_party/agentdojo"
    files = {}
    for path in sorted(root.rglob("*")):
        if not path.is_file() or path.suffix in SKIP_SUFFIXES or "__pycache__" in path.parts:
            continue
        files[path.relative_to(root).as_posix()] = hashlib.sha256(path.read_bytes()).hexdigest()
    manifest = {"package": "agentdojo", "version": version("agentdojo"),
                "revision": version("agentdojo"),
                "benchmark_suite": "workspace", "benchmark_version": "v1.2.2",
                "root": "agentdojo", "sha256": files}
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(f"{out_dir / 'manifest.json'}: {len(files)} files, version {manifest['version']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
