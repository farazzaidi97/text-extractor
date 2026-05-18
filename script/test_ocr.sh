#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

if command -v brew >/dev/null 2>&1 && brew --prefix expat >/dev/null 2>&1; then
  export DYLD_LIBRARY_PATH="$(brew --prefix expat)/lib:${DYLD_LIBRARY_PATH:-}"
fi

if [ ! -x ".venv/bin/python" ]; then
  ./script/setup_env.sh
fi

set +e
.venv/bin/python tests/ocr_smoke.py
status=$?
set -e

if [ "$status" -eq 77 ]; then
  echo "OCR smoke skipped because Vision is unavailable in this shell session."
  exit 0
fi

exit "$status"
