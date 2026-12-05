"""Write third_party/openai_cs_agents_demo/manifest.json from the real checkout.
Usage: python tools/make_airline_manifest.py third_party/openai_cs_agents_demo/python-backend <commit-sha>
Hashes the five upstream files the adapter imports or patches (same scheme as agents_from_scratch/manifest.json)."""
import hashlib
import json
import sys
from pathlib import Path

FILES = ["airline/agents.py", "airline/context.py", "airline/demo_data.py", "airline/guardrails.py", "airline/tools.py"]
folder, revision = Path(sys.argv[1]).resolve(), sys.argv[2]
manifest = {"revision": revision, "sha256": {f: hashlib.sha256((folder / f).read_bytes()).hexdigest() for f in FILES}}
out = folder.parent / "manifest.json"
out.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
print(out)
