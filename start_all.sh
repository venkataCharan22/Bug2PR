#!/usr/bin/env bash
# Start backend + frontend in one shot.
# Backend runs in the background; frontend in the foreground.
# Ctrl+C cleans both up.

set -e

SCRIPT_DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" && pwd )"
cd "$SCRIPT_DIR"

# Tear-down handler
cleanup() {
    echo ""
    echo "🧹 Shutting down…"
    if [ -n "${BACKEND_PID:-}" ]; then
        kill "$BACKEND_PID" 2>/dev/null || true
    fi
    exit 0
}
trap cleanup INT TERM

# Start backend in background, log to /tmp
echo "▶️  Starting backend…"
bash "$SCRIPT_DIR/start_backend.sh" > /tmp/bug2pr_backend.log 2>&1 &
BACKEND_PID=$!

# Wait for backend to be ready (up to 30s)
for i in $(seq 1 30); do
    if curl -s http://127.0.0.1:8001/health >/dev/null 2>&1; then
        echo "✅ Backend up (PID $BACKEND_PID)"
        break
    fi
    sleep 1
done

if ! curl -s http://127.0.0.1:8001/health >/dev/null 2>&1; then
    echo "❌ Backend failed to start. Check /tmp/bug2pr_backend.log"
    cat /tmp/bug2pr_backend.log | tail -20
    cleanup
fi

echo ""
echo "▶️  Starting frontend (foreground — Ctrl+C kills both)…"
echo ""

# Run frontend in foreground so logs show & Ctrl+C bubbles up
bash "$SCRIPT_DIR/start_frontend.sh"
