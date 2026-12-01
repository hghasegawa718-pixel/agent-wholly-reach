#!/usr/bin/env bash
# bootstrap.sh — cross-platform POSIX environment bootstrap for agent-wholly-reach
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PYTHON_BIN="${PYTHON:-}"
CORE_ONLY=0
SKIP_TESTS=0
WITH_RUNTIME=0
RUNTIME_REPO=""
RUNTIME_FILE=""

while [[ $# -gt 0 ]]; do
  case "$1" in
    --python) PYTHON_BIN="$2"; shift 2 ;;
    --core-only) CORE_ONLY=1; shift ;;
    --skip-tests) SKIP_TESTS=1; shift ;;
    --with-runtime) WITH_RUNTIME=1; shift ;;
    --runtime-repo) RUNTIME_REPO="$2"; WITH_RUNTIME=1; shift 2 ;;
    --runtime-file) RUNTIME_FILE="$2"; WITH_RUNTIME=1; shift 2 ;;
    *) echo "Unknown argument: $1" >&2; exit 2 ;;
  esac
done

if [[ -z "$PYTHON_BIN" ]]; then
  for cand in python3.13 python3.12 python3.11 python3.10 python3 python; do
    if command -v "$cand" >/dev/null 2>&1 && "$cand" -c "import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)" 2>/dev/null; then
      PYTHON_BIN="$cand"
      break
    fi
  done
fi

if [[ -z "$PYTHON_BIN" ]]; then
  echo "Error: Python 3.10+ is required." >&2
  exit 1
fi

VENV_DIR="$HERE/.venv"
if [[ ! -d "$VENV_DIR" ]]; then
  echo "Creating virtualenv at $VENV_DIR ..."
  "$PYTHON_BIN" -m venv "$VENV_DIR"
fi

PY="$VENV_DIR/bin/python"
"$PY" -m pip install --upgrade pip

if [[ "$WITH_RUNTIME" -eq 1 ]]; then
  RT_ARGS=("$HERE/setup_runtime.py")
  if [[ -n "$RUNTIME_FILE" ]]; then
    RT_ARGS+=("--from-file" "$RUNTIME_FILE")
  elif [[ -n "$RUNTIME_REPO" ]]; then
    RT_ARGS+=("--repo" "$RUNTIME_REPO")
  fi
  "$PY" "${RT_ARGS[@]}"
fi

REQ_FILE="requirements.txt"
if [[ "$CORE_ONLY" -eq 1 ]]; then
  REQ_FILE="requirements-core.txt"
fi

grep -v 'sys_platform == "win32"' "$HERE/$REQ_FILE" > "$VENV_DIR/requirements-filtered.txt"
"$PY" -m pip install -r "$VENV_DIR/requirements-filtered.txt"
"$PY" -m pip install --no-deps -e "$HERE"

if [[ "$SKIP_TESTS" -eq 0 ]]; then
  (cd "$HERE" && "$PY" -m pytest -q tests/test_script_roots.py tests/test_agent_schema.py)
fi

echo "=== Bootstrap complete for agent-wholly-reach ==="
