#!/usr/bin/env bash
# dev_reset.sh — DEV ONLY
# Clears all runtime data so the app starts completely fresh.
# Does NOT touch source code, settings.json, or photos/.
#
# Usage:
#   bash dev_reset.sh

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

echo "WARNING: This will delete all enrolled people and annotations."
echo "Source code, settings.json, and photos/ are NOT affected."
read -r -p "Are you sure? (yes/N): " confirm

if [[ "$confirm" != "yes" ]]; then
    echo "Aborted."
    exit 0
fi

# Remove annotations
if [[ -f "data/annotations.json" ]]; then
    rm "data/annotations.json"
    echo "  Removed data/annotations.json"
fi

# Remove any __pycache__ trees
find . -type d -name "__pycache__" -not -path "./venv/*" -exec rm -rf {} + 2>/dev/null || true
echo "  Cleared __pycache__"

echo ""
echo "Reset complete. The app will start fresh on next launch."
