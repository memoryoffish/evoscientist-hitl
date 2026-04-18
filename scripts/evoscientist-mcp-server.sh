#!/usr/bin/env bash
# Start the EvoScientist HITL MCP server (streamable HTTP transport).
#
# Default bind: 127.0.0.1:8765 (localhost only).
# Override via env: EVOSCIENTIST_MCP_HOST / EVOSCIENTIST_MCP_PORT.
#
# To register with Claude Code:
#   claude mcp add --transport http evoscientist-hitl http://127.0.0.1:8765/mcp
#
# Persistent mode (macOS launchctl):
#   cp scripts/com.evoscientist.mcp-server.plist ~/Library/LaunchAgents/
#   launchctl load ~/Library/LaunchAgents/com.evoscientist.mcp-server.plist

set -euo pipefail

PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$PROJECT_ROOT"

# Load .env (for model API keys if launch_run is used)
if [ -f .env ]; then
  set -a
  # shellcheck disable=SC1091
  source .env
  set +a
fi

HOST="${EVOSCIENTIST_MCP_HOST:-127.0.0.1}"
PORT="${EVOSCIENTIST_MCP_PORT:-8765}"

echo "Starting EvoScientist HITL MCP server on http://${HOST}:${PORT}/mcp"
echo "Register with Claude Code:"
echo "  claude mcp add --transport http evoscientist-hitl http://${HOST}:${PORT}/mcp"
echo ""

exec "${PROJECT_ROOT}/.venv/bin/python" -m EvoScientist.mcp_server \
  --host "${HOST}" --port "${PORT}"
