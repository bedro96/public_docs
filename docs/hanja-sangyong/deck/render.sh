#!/usr/bin/env bash
# Render a pptx to PDF + JPG pages into a SCRATCH folder (never into the repo).
#   ./render.sh book.pptx [outdir] [dpi=60] [first-last page range, e.g. 1-12]
# Default outdir: ~/.copilot/session-state/7170f7dd-21a7-467e-88e0-fffba4ca5eef/files/hj/render/<name>/  (override with $HJ_RENDER_DIR or arg 2)
# dpi 0 = PDF only. Result: <outdir>/<name>.pdf and <outdir>/s-NNN.jpg
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
IN="$(realpath "$1")"
base="$(basename "${IN%.*}")"
OUT="${2:-${HJ_RENDER_DIR:-$HOME/.copilot/session-state/7170f7dd-21a7-467e-88e0-fffba4ca5eef/files/hj/render}/$base}"
DPI="${3:-60}"; RANGE="${4:-}"
case "$(realpath -m "$OUT")" in "$(realpath "$HERE/..")"/*) echo "refusing to write render output inside the repo: $OUT" >&2; exit 2;; esac
mkdir -p "$OUT"; OUT="$(realpath "$OUT")"
PROFILE="$(mktemp -d "$OUT/.lo_prof_XXXXXX")"
trap 'rm -rf "$PROFILE"' EXIT
export FONTCONFIG_FILE="$HERE/fonts.conf"
rm -f "$OUT"/s-*.jpg "$OUT/$base.pdf"
python3 "$HOME/.agents/skills/pptx/scripts/office/soffice.py" "-env:UserInstallation=file://$PROFILE" --headless --convert-to pdf --outdir "$OUT" "$IN" >/dev/null 2>&1
if [ "$DPI" != "0" ]; then
  RARGS=(); [ -n "$RANGE" ] && RARGS=(-f "${RANGE%-*}" -l "${RANGE#*-}")
  pdftoppm -jpeg -r "$DPI" "${RARGS[@]}" "$OUT/$base.pdf" "$OUT/s"; echo "pages rendered: $(ls "$OUT"/s-*.jpg | wc -l)  -> $OUT"
fi
