#!/bin/sh
# Start a throwaway demo server and run the PWA e2e test against it.
set -e
cd "$(dirname "$0")/.."
T=$(mktemp -d)
PORT=${PORT:-8780}
PAUTI_SECRET=e2e PAUTI_FERNET_KEY=$(.venv313/bin/python -c "from cryptography.fernet import Fernet;print(Fernet.generate_key().decode())") \
DATABASE_URL=sqlite:///$T/e2e.db PAUTI_FILES=$T/files PAUTI_ADAPTERS=demo \
  PAUTI_NO_SAMPLES=1 LYZR_API_KEY= LYZR_AGENT_ID= SARVAM_API_KEY= \
  .venv313/bin/uvicorn server.main:app --host 127.0.0.1 --port $PORT --log-level warning &
PID=$!
trap 'kill $PID; rm -rf $T' EXIT
for i in $(seq 50); do curl -sf http://127.0.0.1:$PORT/healthz >/dev/null && break; sleep 0.2; done
BASE=http://127.0.0.1:$PORT node tests/e2e_pwa.mjs
