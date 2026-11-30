#!/bin/sh
# Fetch public Apache-2.0 OCR data, not inference or credentials.
set -eu
mkdir -p .tessdata
cd .tessdata
for lang in jpn eng; do
  curl -fsSL "https://raw.githubusercontent.com/tesseract-ocr/tessdata_fast/87416418657359cb625c412a48b6e1d6d41c29bd/$lang.traineddata" -o "$lang.traineddata"
done
sha256sum -c <<'SUMS'
7d4322bd2a7749724879683fc3912cb542f19906c83bcc1a52132556427170b2  eng.traineddata
1f5de9236d2e85f5fdf4b3c500f2d4926f8d9449f28f5394472d9e8d83b91b4d  jpn.traineddata
SUMS
