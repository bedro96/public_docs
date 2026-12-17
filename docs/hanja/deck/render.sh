#!/usr/bin/env bash
# Render a pptx to PDF + JPG pages (private LibreOffice profile, Noto CJK font mapping from fonts.conf).
#   ./render.sh out/book.pptx out/book_img [dpi=60]     (dpi 0 = PDF only)
# Result: <outdir>/<name>.pdf and <outdir>/s-NNN.jpg
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
IN="$(realpath "$1")"; OUT="$2"; DPI="${3:-60}"
mkdir -p "$OUT" "$HERE/out"; OUT="$(realpath "$OUT")"
PROFILE="$(mktemp -d "$HERE/out/.lo_prof_XXXXXX")"
trap 'rm -rf "$PROFILE"' EXIT
export FONTCONFIG_FILE="$HERE/fonts.conf"
base="$(basename "${IN%.*}")"
rm -f "$OUT"/s-*.jpg "$OUT/$base.pdf"
python3 "$HOME/.agents/skills/pptx/scripts/office/soffice.py" "-env:UserInstallation=file://$PROFILE" --headless --convert-to pdf --outdir "$OUT" "$IN" >/dev/null 2>&1
if [ "$DPI" != "0" ]; then pdftoppm -jpeg -r "$DPI" "$OUT/$base.pdf" "$OUT/s"; ls "$OUT"/s-*.jpg | wc -l | xargs echo "pages rendered:"; fi
