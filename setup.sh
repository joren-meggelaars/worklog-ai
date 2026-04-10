#!/bin/bash
set -e

echo "Setting up WorkLog AI..."

# Create and activate venv
python3 -m venv .venv
source .venv/bin/activate

# Install dependencies
pip install --upgrade pip -q
pip install -r requirements.txt -q

echo ""
echo "✅ Done! To run the app:"
echo ""
echo "  source .venv/bin/activate"
echo "  python app.py"
echo ""
echo "On first launch, click the ⏱ in your menubar → 'Set API Key'"
echo "then 'Start Tracking'."
echo ""
echo "Note: macOS will ask for Screen Recording permission the first time."
echo "Grant it in System Settings → Privacy & Security → Screen Recording."
