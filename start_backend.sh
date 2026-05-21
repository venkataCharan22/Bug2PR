#!/usr/bin/env bash
# Bug2PR backend launcher.
# Creates the venv on first run and installs deps if needed.

set -e

SCRIPT_DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" && pwd )"
BACKEND_DIR="$SCRIPT_DIR/backend"

cd "$BACKEND_DIR"

# Create venv on first run
if [ ! -d "venv" ]; then
    echo "📦 First run — creating venv and installing dependencies (~3 min)…"
    python3 -m venv venv
    # shellcheck disable=SC1091
    source venv/bin/activate
    pip install --upgrade pip
    pip install -r requirements.txt
else
    # shellcheck disable=SC1091
    source venv/bin/activate
fi

# Friendly warning if .env is missing or has no Gemini key
if [ ! -f ".env" ]; then
    echo "⚠️  backend/.env not found. Bug2PR will run in rule-based mode."
elif ! grep -q "^GOOGLE_API_KEY=.*[A-Za-z0-9]" .env; then
    echo "⚠️  GOOGLE_API_KEY not set in .env — LLM agents will fall back to rule-based."
fi

PORT="${BUG2PR_PORT:-8001}"
HOST="${BUG2PR_HOST:-127.0.0.1}"

echo ""
echo "🚀 Starting Bug2PR backend on http://${HOST}:${PORT}"
echo "   Docs: http://${HOST}:${PORT}/docs"
echo "   Logs: tail -f /tmp/bug2pr_backend.log  (when using start_all.sh)"
echo ""

exec uvicorn app.main:app --port "$PORT" --host "$HOST" --reload
