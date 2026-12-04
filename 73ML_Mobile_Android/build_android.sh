#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
python -m py_compile main.py mobile_core.py
pytest -q tests/test_core.py
buildozer android debug