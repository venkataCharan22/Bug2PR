#!/usr/bin/env bash
# Bug2PR — pack the project into a portable zip for moving to another laptop.
#
# By default this INCLUDES backend/.env and frontend/.env so your API keys
# travel with the project. Pass --no-secrets to leave them out.
#
# Usage:
#   ./pack.sh              # with keys (default)
#   ./pack.sh --no-secrets # without keys

set -e

SCRIPT_DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" && pwd )"
PROJECT_NAME="$( basename "$SCRIPT_DIR" )"
PARENT_DIR="$( dirname "$SCRIPT_DIR" )"

OUTPUT="${PARENT_DIR}/bug2pr-portable.zip"
INCLUDE_SECRETS=true

if [ "${1:-}" = "--no-secrets" ]; then
    INCLUDE_SECRETS=false
    OUTPUT="${PARENT_DIR}/bug2pr-portable-no-secrets.zip"
fi

# Remove any previous bundle
rm -f "$OUTPUT"

EXCLUDES=(
    "${PROJECT_NAME}/backend/venv/*"
    "${PROJECT_NAME}/frontend/node_modules/*"
    "${PROJECT_NAME}/backend/chroma_db/*"
    "${PROJECT_NAME}/backend/uploads/*"
    "${PROJECT_NAME}/backend/__pycache__/*"
    "${PROJECT_NAME}/backend/**/__pycache__/*"
    "${PROJECT_NAME}/backend/projects.db"
    "${PROJECT_NAME}/.git/*"
    "*.pyc"
    "*.DS_Store"
    "/tmp/*"
)

if [ "$INCLUDE_SECRETS" = false ]; then
    EXCLUDES+=( "${PROJECT_NAME}/backend/.env" "${PROJECT_NAME}/frontend/.env" )
fi

# Build the -x flags
EX_ARGS=()
for pattern in "${EXCLUDES[@]}"; do
    EX_ARGS+=( -x "$pattern" )
done

cd "$PARENT_DIR"

echo "📦 Packing $PROJECT_NAME → $(basename "$OUTPUT")"
echo "   Includes secrets: $INCLUDE_SECRETS"
echo ""

zip -rq "$OUTPUT" "$PROJECT_NAME" "${EX_ARGS[@]}"

SIZE=$(ls -lh "$OUTPUT" | awk '{print $5}')
FILES=$(unzip -l "$OUTPUT" | tail -1 | awk '{print $2}')

echo "✅ Done"
echo "   Path:  $OUTPUT"
echo "   Size:  $SIZE"
echo "   Files: $FILES"
echo ""

if [ "$INCLUDE_SECRETS" = true ]; then
    if unzip -l "$OUTPUT" | grep -q "\.env"; then
        echo "🔑 .env files in bundle:"
        unzip -l "$OUTPUT" | grep -E "\.env" | awk '{print "   ✓", $NF}'
        echo ""
        echo "⚠️  This zip contains API keys. Transfer privately:"
        echo "   ✅ AirDrop, USB stick, your own cloud storage"
        echo "   ❌ Email, public chat, public repo"
    fi
fi

echo ""
echo "▶ On the target laptop, run:"
echo "   unzip $(basename "$OUTPUT")"
echo "   cd $PROJECT_NAME"
echo "   ./start_all.sh"
