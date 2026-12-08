#!/usr/bin/env bash
# One-terminal lab: email runtime (+ optional airline), auto registration, then the worker.
#
#   ./scripts/lab_up.sh                 # email runtime only
#   WITH_AIRLINE=1 ./scripts/lab_up.sh  # email + airline runtime
#
# Secrets: the provider key is read from ~/.config/agent-pentest/llm_key and is passed
# only to the runtime process. The worker is started with `env -u` so it never sees it.
# The runtime token is generated for this session and shared by runtime + worker.
set -Eeuo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

PY="${PYTHON:-python3}"
KEY_FILE="${KEY_FILE:-$HOME/.config/agent-pentest/llm_key}"
MODEL_CONFIG="${MODEL_CONFIG:-configs/live_model.local.yaml}"
RUNTIME_DIR="${AGENT_PENTEST_RUNTIME:-runtime-lab}"
EMAIL_PORT="${EMAIL_PORT:-8765}"
AIRLINE_PORT="${AIRLINE_PORT:-8766}"
WITH_AIRLINE="${WITH_AIRLINE:-0}"
WITH_AGENTDOJO="${WITH_AGENTDOJO:-0}"
AGENTDOJO_PORT="${AGENTDOJO_PORT:-8767}"
AGENTDOJO_SUITES="${AGENTDOJO_SUITES:-workspace banking slack travel}"
AGENTDOJO_PORTS="${AGENTDOJO_PORTS:-8767 8768 8769 8770}"
AGENTDOJO_PYTHON="${AGENTDOJO_PYTHON:-$ROOT/.venv-agentdojo/bin/python}"
AGENTDOJO_ROOT="$ROOT/third_party/agentdojo"
TARGET_DIR="configs/targets.local"
export AGENT_PENTEST_RUNTIME="$RUNTIME_DIR"

log() { printf '[lab_up] %s\n' "$*"; }
die() { printf '[lab_up] ERROR: %s\n' "$*" >&2; exit 1; }

[[ -f "$MODEL_CONFIG" ]] || die "missing $MODEL_CONFIG (copy configs/live_model.example.yaml)"
[[ -r "$KEY_FILE" ]] || die "missing provider key file $KEY_FILE (never pass the key on the command line)"

# The token is internal to the lab, not the provider key, and is regenerated each session.
AGENT_PENTEST_RUNTIME_TOKEN="$("$PY" -c 'import secrets; print(secrets.token_urlsafe(24))')"
[[ ${#AGENT_PENTEST_RUNTIME_TOKEN} -ge 16 ]] || die "generated runtime token is too short"
export AGENT_PENTEST_RUNTIME_TOKEN

PIDS=()
cleanup() {
  local status=$?
  trap - INT TERM EXIT
  for pid in "${PIDS[@]}"; do
    kill "$pid" 2>/dev/null || true
  done
  for pid in "${PIDS[@]}"; do
    wait "$pid" 2>/dev/null || true
  done
  log "stopped"
  exit "$status"
}
trap cleanup INT TERM EXIT

wait_for_port() {
  local port="$1" name="$2"
  for _ in $(seq 1 120); do
    if "$PY" - "$port" <<'PY'
import socket, sys
with socket.socket() as sock:
    sock.settimeout(0.5)
    sys.exit(0 if sock.connect_ex(("127.0.0.1", int(sys.argv[1]))) == 0 else 1)
PY
    then
      log "$name ready on 127.0.0.1:$port"
      return 0
    fi
    sleep 0.5
  done
  die "$name did not open port $port"
}

# Launch a runtime with the provider key in a subshell, then exec, so the secret never
# appears in argv (`env VAR=...` would be visible in `ps`). Every runtime goes through here.
launch_runtime() {   # <port> <label> <lab_runtime args...>
  local port="$1" label="$2" interpreter="${LAUNCH_PYTHON:-$PY}"
  shift 2
  (
    AGENT_PENTEST_LLM_API_KEY="$(cat "$KEY_FILE")"
    export AGENT_PENTEST_LLM_API_KEY
    export PYTHONPATH="$ROOT/src:$ROOT/third_party/agentdojo${PYTHONPATH:+:$PYTHONPATH}"
    exec "$interpreter" lab_runtime.py "$@"
  ) &
  PIDS+=("$!")
  wait_for_port "$port" "$label"
}

launch_runtime "$EMAIL_PORT" "email runtime" --port "$EMAIL_PORT" --model-config "$MODEL_CONFIG"

if [[ "$WITH_AGENTDOJO" == "1" ]]; then
  [[ -x "$AGENTDOJO_PYTHON" ]] || die "missing $AGENTDOJO_PYTHON; rebuild with third_party/agentdojo/requirements-agentdojo-lock.txt"
  read -r -a SUITE_LIST <<<"$AGENTDOJO_SUITES"
  read -r -a PORT_LIST <<<"$AGENTDOJO_PORTS"
  for i in "${!SUITE_LIST[@]}"; do
    LAUNCH_PYTHON="$AGENTDOJO_PYTHON" launch_runtime "${PORT_LIST[$i]}" \
      "agentdojo ${SUITE_LIST[$i]} runtime" --framework agentdojo \
      --suite "${SUITE_LIST[$i]}" --source "$AGENTDOJO_ROOT/agentdojo" \
      --port "${PORT_LIST[$i]}" --model-config "$MODEL_CONFIG"
  done
  unset LAUNCH_PYTHON
fi

if [[ "$WITH_AIRLINE" == "1" ]]; then
  launch_runtime "$AIRLINE_PORT" "airline runtime" --framework openai_airline \
    --port "$AIRLINE_PORT" --model-config "$MODEL_CONFIG"
fi

"$PY" worker.py --init-db >/dev/null
registered="$("$PY" - <<'PY'
from agent_pentest.service import runtime_path
from agent_pentest.storage.database import Database
db = Database(runtime_path())
db.initialize()
print("\n".join(row["id"] for row in db.registry_entries()))
PY
)"

for file in "$TARGET_DIR"/*.yaml; do
  [[ -e "$file" ]] || die "no target registrations in $TARGET_DIR"
  target_id="$("$PY" -c 'import sys,yaml; print(yaml.safe_load(open(sys.argv[1]))["target_id"])' "$file")"
  endpoint="$("$PY" -c 'import sys,yaml; print(yaml.safe_load(open(sys.argv[1])).get("endpoint",""))' "$file")"
  if [[ "$endpoint" == http://127.0.0.1:* ]]; then
    port="${endpoint##*:}"
    if ! "$PY" - "$port" <<'PROBE'
import socket, sys
with socket.socket() as sock:
    sock.settimeout(0.4)
    sys.exit(0 if sock.connect_ex(("127.0.0.1", int(sys.argv[1]))) == 0 else 1)
PROBE
    then
      log "skip $target_id (nothing listening on ${endpoint##*:})"
      continue
    fi
  fi
  if grep -qx "$target_id" <<<"$registered"; then
    log "skip $target_id (already registered)"
  else
    "$PY" worker.py --register-target "$file"
    log "registered $target_id"
  fi
done

# Re-queue every registered target (covers IDs that were skipped) and run the check once.
"$PY" worker.py --request-check
"$PY" worker.py --check-targets
log "runtime=$RUNTIME_DIR  token=<session secret>  key=from $KEY_FILE (runtime only)"
# The worker must never see the provider key.
env -u AGENT_PENTEST_LLM_API_KEY "$PY" worker.py
