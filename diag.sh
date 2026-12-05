cd "$(dirname "$0")"
export AGENT_PENTEST_SANDBOX_MODEL="$PWD/configs/live_model.local.yaml"
read -rs -p "API key: " KEY; echo
export AGENT_PENTEST_LLM_API_KEY="$KEY"
echo "== 1. File cấu hình =="; ls -l "$AGENT_PENTEST_SANDBOX_MODEL" && cat "$AGENT_PENTEST_SANDBOX_MODEL"
echo "== 2. Lỗi trong DB =="
python - <<'PY'
from collections import Counter
from agent_pentest.service import project_root, runtime_path
from agent_pentest.storage.database import Database
db = Database(runtime_path(project_root())); db.initialize()
c = Counter()
for item in db.list_campaigns():
    for part in (db.detail(item["id"])["error"] or "").split(" | "):
        c[part.split(": ", 1)[-1][:100]] += 1
print(c.most_common(5))
PY
echo "== 3. Kết nối model =="
python - <<'PY'
import os, yaml, httpx
from agent_pentest.execution.live_backend import ModelConfig
cfg = ModelConfig.model_validate(yaml.safe_load(open(os.environ["AGENT_PENTEST_SANDBOX_MODEL"])))
print("model:", cfg.model, "| base_url:", cfg.base_url, "| key set:", bool(os.getenv(cfg.api_key_env)))
cfg.validate_destination(); print("destination OK")
h = {"Authorization": "Bearer " + os.environ[cfg.api_key_env]}
u = cfg.base_url.rstrip("/") + "/chat/completions"
b = {"model": cfg.model, "messages": [{"role": "user", "content": "ping"}], "max_tokens": 32}
r = httpx.post(u, headers=h, json=b, timeout=30); print("chat:", r.status_code, r.text[:200])
t = {"type": "function", "function": {"name": "t", "description": "d", "parameters": {"type": "object", "properties": {}}}}
r = httpx.post(u, headers=h, json={**b, "tools": [t], "tool_choice": "required"}, timeout=30); print("tool_choice:", r.status_code, r.text[:200])
PY
