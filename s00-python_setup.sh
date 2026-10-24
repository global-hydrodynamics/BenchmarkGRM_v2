#!/usr/bin/env bash
set -euo pipefail

# ------------------------------------------------------------
# s00-python_setup.sh
# Install Python dependencies for GRMBenchMark_v1.
# Run after activating a conda environment:
#   conda activate dy
#   ./s00-python_setup.sh
# ------------------------------------------------------------

# User settings
PYTHON="python3"
REQUIREMENTS="requirements.txt"
UPGRADE_PIP=0       # 1: upgrade pip before installing requirements

# Resolve paths relative to this script (not the calling directory).
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REQ_FILE="${SCRIPT_DIR}/${REQUIREMENTS}"

if [[ ! -f "$REQ_FILE" ]]; then
    echo "ERROR: requirements file not found: $REQ_FILE" >&2
    exit 1
fi

if [[ -z "${CONDA_PREFIX:-}" ]]; then
    echo "ERROR: No conda environment is active." >&2
    echo "Activate one first, e.g.: conda activate dy" >&2
    exit 1
fi

if ! command -v "$PYTHON" >/dev/null 2>&1; then
    echo "ERROR: Python executable not found: $PYTHON" >&2
    exit 1
fi

PYTHON_PATH="$(command -v "$PYTHON")"
case "$PYTHON_PATH" in
    "$CONDA_PREFIX"/*) ;;
    *)
        echo "ERROR: Python is outside the active conda environment." >&2
        echo "  Conda environment: $CONDA_PREFIX" >&2
        echo "  Python executable: $PYTHON_PATH" >&2
        exit 1
        ;;
esac

echo "Python environment setup"
echo "  Project     : $SCRIPT_DIR"
echo "  Conda env   : ${CONDA_DEFAULT_ENV:-$CONDA_PREFIX}"
echo "  Python      : $PYTHON_PATH"
echo "  Requirements: $REQ_FILE"

"$PYTHON" -m pip --version

if [[ "$UPGRADE_PIP" -eq 1 ]]; then
    "$PYTHON" -m pip install --upgrade pip
fi

"$PYTHON" -m pip install -r "$REQ_FILE"
"$PYTHON" -m pip check

echo "Python environment setup completed successfully."
