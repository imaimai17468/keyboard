#!/bin/sh
# 第 1 期: 厚さ → 配列 → iPad の半分に収まるか → マトリクス → 1:1 印刷用 PDF を順に実行する。出力は ulpsplit/build/layout
# 「未確認: …」の警告は parts.json の仮の値。消さずに読むこと
set -eu
cd "$(dirname "$0")/../.."
PY=.venv/bin/python
OUT=ulpsplit/build/layout
CHROME="/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
echo "== 厚さ"
$PY ulpsplit/scripts/stackup.py ulpsplit/data/parts.json
echo "== 配列"
$PY ulpsplit/scripts/layout.py ulpsplit/data/layout_params.json ulpsplit/data/parts.json "$OUT"
echo "== iPad の半分に収まるか"
$PY ulpsplit/scripts/outline.py "$OUT/keys.json" ulpsplit/data/parts.json
echo "== マトリクス"
$PY ulpsplit/scripts/matrix.py "$OUT/keys.json" "$OUT/matrix.json"
if [ -x "$CHROME" ]; then
  "$CHROME" --headless --disable-gpu --no-pdf-header-footer --print-to-pdf="$PWD/$OUT/layout_1to1.pdf" \
    "file://$PWD/$OUT/print.html" >/dev/null 2>&1
  echo "1:1 で印刷する PDF: $OUT/layout_1to1.pdf（拡大縮小なしで印刷する）"
else
  echo "Chrome が無いので PDF は作らない。$OUT/print.html をブラウザで開き、100% で印刷する"
fi
