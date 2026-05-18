#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

if command -v brew >/dev/null 2>&1 && brew --prefix expat >/dev/null 2>&1; then
  export DYLD_LIBRARY_PATH="$(brew --prefix expat)/lib:${DYLD_LIBRARY_PATH:-}"
fi

export PYINSTALLER_CONFIG_DIR="$ROOT_DIR/pyinstaller-cache"
mkdir -p "$PYINSTALLER_CONFIG_DIR"

if [ ! -x ".venv/bin/python" ]; then
  ./script/setup_env.sh
fi

.venv/bin/python -m PyInstaller --clean --noconfirm TextLift.spec
/usr/bin/codesign --force --deep --sign - "dist/TextLift.app"

echo "Built dist/TextLift.app"
