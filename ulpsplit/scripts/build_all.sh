#!/bin/sh
# 発注に使うデータを全部作る: 配列・厚さ → 輪郭・基板 → キーキャップ → ケース → ZMK → 3D 表示用の STL
set -eu
cd "$(dirname "$0")/../.."
PY=.venv/bin/python
ulpsplit/scripts/build_phase1.sh
ulpsplit/scripts/build_pcb.sh
$PY ulpsplit/scripts/gen_keycap.py ulpsplit/data/parts.json ulpsplit/build/keycaps 2>/dev/null
$PY ulpsplit/scripts/gen_case.py ulpsplit/data/parts.json ulpsplit/data/layout_params.json ulpsplit/build/case 2>/dev/null
$PY ulpsplit/scripts/gen_zmk.py ulpsplit/build/layout/matrix.json firmware/boards/shields/ulpsplit
$PY ulpsplit/scripts/export_3d.py ulpsplit/data/parts.json ulpsplit/data/layout_params.json ulpsplit/build/viewer 2>/dev/null
$PY -m pytest ulpsplit/tests -q | tail -1
