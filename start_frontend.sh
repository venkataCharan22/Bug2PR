#!/usr/bin/env bash
# Bug2PR frontend launcher (Vite dev server).
# Runs npm install on first run.

set -e

SCRIPT_DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" && pwd )"
FRONTEND_DIR="$SCRIPT_DIR/frontend"

cd "$FRONTEND_DIR"

if [ ! -d "node_modules" ]; then
    echo "📦 First run — installing npm dependencies (~2 min)…"
    npm install
fi

echo ""
echo "🚀 Starting Bug2PR frontend (Vite)…"
echo "   → http://localhost:5173/war-room"
echo ""

exec npm run dev
