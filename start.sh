#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")"

echo "============================================================"
echo "  NOP AI Command Center (Protocol NOP-0x00 · V0.2)"
echo "  URL:      http://127.0.0.1:${NOP_PORT:-8787}/"
echo "  A2A Card: http://127.0.0.1:${NOP_PORT:-8787}/.well-known/agent.json"
echo "  Press Ctrl+C to stop."
echo "============================================================"

exec python3 -m nop_core.server
