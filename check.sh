#!/usr/bin/env bash
# Offline checks of this package. Usage: check.sh [--all]
set -euo pipefail
here="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)"
unset PYTHONOPTIMIZE PYTHONPATH PYTHONSAFEPATH PYTHONSTARTUP
export PYTHONDONTWRITEBYTECODE=1
exec "${PYTHON:-python3}" -B "$here/checks/run.py" "$@"
