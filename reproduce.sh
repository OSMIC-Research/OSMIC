#!/usr/bin/env bash
# Regenerate the numbers, table bodies and figures from the recorded data. Usage: reproduce.sh OUTPUT_DIR [--pdf] [--font-dir DIR]
set -euo pipefail
here="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)"
unset PYTHONOPTIMIZE PYTHONPATH PYTHONSAFEPATH PYTHONSTARTUP
export PYTHONDONTWRITEBYTECODE=1
python="${PYTHON:-python3}"
refuse() { printf '%s\nNo file was written.\n' "$1" >&2; exit 2; }
[[ $# -ge 1 ]] || refuse 'usage: reproduce.sh OUTPUT_DIR [--pdf] [--font-dir DIR]'
target="$1"; shift
options=()
while [[ $# -gt 0 ]]; do
  case "$1" in
    --pdf) options+=(--pdf); shift ;;
    --font-dir) [[ $# -ge 2 && -d "$2" ]] || refuse 'the font directory does not exist'; options+=(--font-dir "$(cd -- "$2" && pwd -P)"); shift 2 ;;
    *) refuse "unknown option $1" ;;
  esac
done
out="$("$python" -B "$here/paper/scripts/output_dir.py" "$here" "$target")" || refuse 'the output directory is not usable'
"$python" -B "$here/checks/integrity.py" "$here" || refuse 'the package is not intact'
scratch="$(mktemp -d "${TMPDIR:-/tmp}/osmic.XXXXXXXX")"
trap 'rm -rf -- "$scratch"' EXIT
export MPLCONFIGDIR="$scratch"
data=("$here/results" "$here/protocols/published_rq1.csv")
"$python" -B "$here/paper/figures/src/make_figures.py" "${data[@]}" "$out/figures" ${options[@]+"${options[@]}"} --probe || refuse 'the fonts are not usable'
"$python" -B "$here/code/check.py"
"$python" -B "$here/paper/scripts/make_tables.py" "${data[@]}" --out "$out/tables"
"$python" -B "$here/paper/figures/src/make_figures.py" "${data[@]}" "$out/figures" ${options[@]+"${options[@]}"}
for f in "$here"/paper/tables/*.tex; do cmp -- "$f" "$out/tables/${f##*/}"; done
printf 'PASS regenerated output in %s\n' "$out"
