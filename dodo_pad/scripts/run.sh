#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$ROOT"
if command -v pw-jack >/dev/null 2>&1; then
    exec pw-jack python3 main.py
fi
exec python3 main.py
