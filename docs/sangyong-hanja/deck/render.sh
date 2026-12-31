#!/usr/bin/env bash
# Render the pptx to PDF (and optional JPG pages for review) with LibreOffice and Noto CJK fonts.
#   ./render.sh ../상용_한자_박살내기_KO_v1.pptx [outdir=..] [jpg dpi=0]
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
IN="$(realpath "$1")"; OUT="$(mkdir -p "${2:-$HERE/..}" && realpath "${2:-$HERE/..}")"; DPI="${3:-0}"
PROFILE="$(mktemp -d)"
trap 'rm -rf "$PROFILE"' EXIT
export FONTCONFIG_FILE="$HERE/fonts.conf"
base="$(basename "${IN%.*}")"
soffice "-env:UserInstallation=file://$PROFILE" --headless --convert-to pdf --outdir "$OUT" "$IN" >/dev/null
if [ "$DPI" != "0" ]; then pdftoppm -jpeg -r "$DPI" "$OUT/$base.pdf" "$OUT/s"; fi
