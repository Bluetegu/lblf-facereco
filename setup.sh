#!/usr/bin/env bash
# Creates a virtual environment and installs all dependencies.
set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

echo "==> Creating virtual environment in ./venv ..."
python3 -m venv venv

echo "==> Activating virtual environment ..."
source venv/bin/activate

echo "==> Upgrading pip ..."
pip install --upgrade pip

echo "==> Installing dependencies ..."
pip install -r requirements.txt

echo ""
echo "Setup complete."
echo "To run the app:"
echo "  source venv/bin/activate"
echo "  python run.py"
echo ""
echo "On first launch InsightFace will download ~300 MB of model weights"
echo "to ~/.insightface/models/buffalo_l/ — this only happens once."
