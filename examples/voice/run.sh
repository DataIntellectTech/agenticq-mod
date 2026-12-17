#!/usr/bin/env bash
# the voice line, beside an example agenticq is running (examples/run.sh gridops): http://localhost:8095/
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
export AGENTICQ_URL="${AGENTICQ_URL:-http://localhost:8083}"
exec "$ROOT/.venv/bin/python" "$ROOT/examples/voice/voice.py" "$@"
