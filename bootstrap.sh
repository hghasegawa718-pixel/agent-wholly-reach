#!/usr/bin/env bash
# Default: offline text-only smoke test. Optional deps: --core-only or --full.
# Runtime actions: --check | --install-yt-dlp | --windows-pack [--runtime-file ZIP | --runtime-repo OWNER/REPO]
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PYTHON_BIN="${PYTHON:-}"
REQ_FILE=""
SKIP_TESTS=0
ACTION=""
SOURCE_ARGS=()

while [[ $# -gt 0 ]]; do
  case "$1" in
    --python) PYTHON_BIN="${2:?missing Python executable}"; shift 2 ;;
    --core-only|--full)
      [[ -z "$REQ_FILE" ]] || { echo 'Choose one dependency tier.' >&2; exit 2; }
      if [[ "$1" == --core-only ]]; then REQ_FILE=requirements-core.txt; else REQ_FILE=requirements.txt; fi
      shift ;;
    --skip-tests) SKIP_TESTS=1; shift ;;
    --check|--install-yt-dlp|--windows-pack|--with-runtime)
      [[ -z "$ACTION" ]] || { echo 'Choose one runtime action.' >&2; exit 2; }
      ACTION="$1"; if [[ "$ACTION" == --with-runtime ]]; then ACTION=--windows-pack; fi
      shift ;;
    --runtime-repo|--runtime-file)
      [[ ${#SOURCE_ARGS[@]} -eq 0 ]] || { echo 'Choose one runtime source.' >&2; exit 2; }
      if [[ "$1" == --runtime-file ]]; then SOURCE_ARGS=(--from-file "${2:?missing path}"); else SOURCE_ARGS=(--repo "${2:?missing repository}"); fi
      shift 2 ;;
    *) echo "Unknown argument: $1" >&2; exit 2 ;;
  esac
done
if [[ ${#SOURCE_ARGS[@]} -gt 0 && "$ACTION" != --windows-pack ]]; then
  echo 'Runtime sources require --windows-pack.' >&2; exit 2
fi
if [[ "$ACTION" == --check && -n "$REQ_FILE" ]]; then
  echo '--check is diagnostic only.' >&2; exit 2
fi

if [[ -z "$PYTHON_BIN" ]]; then
  for cand in python3.13 python3.12 python3.11 python3.10 python3 python; do
    if command -v "$cand" >/dev/null 2>&1 && "$cand" -B -c 'import sys; sys.exit(sys.version_info < (3, 10))' 2>/dev/null; then
      PYTHON_BIN="$cand"; break
    fi
  done
fi
if [[ -z "$PYTHON_BIN" ]] || ! "$PYTHON_BIN" -B -c 'import sys; sys.exit(sys.version_info < (3, 10))'; then
  echo 'Python 3.10+ is required.' >&2; exit 1
fi

if [[ -n "$ACTION" ]]; then
  # Host validation and asset selection belong to the runtime installer.
  "$PYTHON_BIN" -B "$HERE/setup_runtime.py" "$ACTION" ${SOURCE_ARGS[@]+"${SOURCE_ARGS[@]}"}
  if [[ -z "$REQ_FILE" ]]; then exit 0; fi
fi
if [[ -z "$REQ_FILE" ]]; then
  "$PYTHON_BIN" -B "$HERE/capabilities/plan.py" audit
  echo 'Text-only mode: no packages installed. Optional dependencies: --core-only or --full.'
  exit 0
fi

VENV_DIR="$HERE/.venv"
if [[ ! -d "$VENV_DIR" ]]; then "$PYTHON_BIN" -m venv "$VENV_DIR"; fi
PY="$VENV_DIR/bin/python"
if [[ ! -x "$PY" ]]; then PY="$VENV_DIR/Scripts/python.exe"; fi
"$PY" -m pip install -r "$HERE/$REQ_FILE"
"$PY" -m pip install --no-deps -e "$HERE"
if [[ "$SKIP_TESTS" -eq 0 ]]; then
  (cd "$HERE" && "$PY" -m pytest -q tests/test_script_roots.py tests/test_agent_schema.py)
fi
echo '=== Bootstrap complete for agent-wholly-reach ==='
