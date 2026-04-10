#!/bin/bash
set -e

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$SCRIPT_DIR"

echo "WorkLog AI — App Builder"
echo "========================"

# Create venv if missing
if [ ! -d ".venv" ]; then
  echo "Creating virtual environment..."
  python3 -m venv .venv
fi

source .venv/bin/activate

echo "Installing dependencies..."
pip install --upgrade pip -q
pip install -r requirements.txt -q

echo "Cleaning previous build..."
rm -rf build dist

echo "Building .app bundle..."
python setup.py py2app 2>&1 | grep -v "^$"

APP_PATH="$SCRIPT_DIR/dist/WorkLog AI.app"

if [ -d "$APP_PATH" ]; then
  echo ""
  echo "Signing app bundle (ad-hoc)..."
  # Ad-hoc signing gives macOS a stable identity so Screen Recording
  # permission is remembered between launches instead of re-prompting.
  codesign --force --deep --sign - "$APP_PATH"
  echo "Signed."
  echo ""
  read -p "Copy to /Applications? (y/n): " COPY
  if [[ "$COPY" == "y" || "$COPY" == "Y" ]]; then
    rm -rf "/Applications/WorkLog AI.app"
    cp -r "$APP_PATH" /Applications/
    echo "Installed to /Applications/WorkLog AI.app"
    echo "You can now launch it from Spotlight or Launchpad."
  else
    echo "App is at: $APP_PATH"
    echo "Drag it to /Applications manually when ready."
  fi
  open dist/
else
  echo "Build failed — check output above."
  exit 1
fi
