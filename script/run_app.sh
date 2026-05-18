#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

if [ ! -d "dist/TextLift.app" ]; then
  ./script/build_app.sh
fi

/usr/bin/pkill -x TextLift >/dev/null 2>&1 || true
/usr/bin/open -n "dist/TextLift.app"
