#!/usr/bin/env bash
cd "$(dirname "$0")"
export AGENT_PENTEST_SANDBOX_MODEL="$PWD/configs/live_model.local.yaml"
read -rs -p "API key: " KEY; echo
[ -n "$KEY" ] || { echo "Thiếu API key"; exit 1; }
AGENT_PENTEST_LLM_API_KEY="$KEY" python3 worker.py &
WORKER=$!
trap 'kill $WORKER' EXIT
streamlit run flow_app.py --server.fileWatcherType none
