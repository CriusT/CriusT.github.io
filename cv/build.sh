#!/bin/sh
# Render cv/*.html to versioned PDFs in files/ using headless Chrome.
# Usage: sh cv/build.sh [YYMM]   (defaults to current year/month)
set -e
cd "$(dirname "$0")/.."
VER="${1:-$(date +%y%m)}"
CHROME="/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"

for lang in English Chinese; do
  "$CHROME" --headless --disable-gpu --no-pdf-header-footer \
    --print-to-pdf="files/boyu_CV_${lang}_${VER}.pdf" \
    "cv/boyu_CV_${lang}.html" 2>/dev/null
  echo "files/boyu_CV_${lang}_${VER}.pdf"
done
