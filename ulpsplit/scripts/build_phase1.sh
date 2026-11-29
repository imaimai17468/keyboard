#!/bin/sh
# 第 1 期: 厚さ → 配列 → iPad の半分に収まるか → マトリクス を順に実行する。出力は ulpsplit/build/layout
set -eu
cd "$(dirname "$0")/../.."
PY=.venv/bin/python
OUT=ulpsplit/build/layout
echo "== 厚さ"
$PY ulpsplit/scripts/stackup.py ulpsplit/data/parts.json
echo "== 配列"
$PY ulpsplit/scripts/layout.py ulpsplit/data/layout_params.json ulpsplit/data/parts.json "$OUT" 2>/dev/null
echo "== iPad の半分に収まるか"
$PY ulpsplit/scripts/outline.py "$OUT/keys.json" ulpsplit/data/parts.json 2>/dev/null
echo "== マトリクス"
$PY ulpsplit/scripts/matrix.py "$OUT/keys.json" "$OUT/matrix.json"
echo "1:1 で印刷する図: $OUT/layout.svg"
