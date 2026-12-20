#!/bin/sh
# 左右を 1 枚にまとめた基板（比べるための版、2026-12-20）: build_pcb.sh で配線した左右の基板から作る。
# 外形 → まとめる → DRC → ガーバー zip（ペーストはダイオードだけ）・スイッチ用ステンシル zip・BOM・座標表
set -eu
cd "$(dirname "$0")/../.."
K=/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli
OUT=ulpsplit/build/pcb
PCB=ulpsplit/pcb/panel.kicad_pcb
.venv/bin/python ulpsplit/scripts/panel_outline.py ulpsplit/build/layout/contour.json ulpsplit/build/layout/panel.json
cp ulpsplit/pcb/left.kicad_pro ulpsplit/pcb/panel.kicad_pro
tools/pcb/kicad_python.sh ulpsplit/scripts/panel.py ulpsplit/pcb/left.kicad_pcb ulpsplit/pcb/right.kicad_pcb \
  ulpsplit/build/layout/panel.json "$PCB" 2>/dev/null | grep '^panel'
$K pcb drc --format json --severity-error -o "$OUT/drc-panel.json" "$PCB" >/dev/null
python3 -I -c "import json,sys; d=json.load(open(sys.argv[1])); v=len(d.get('violations',[])); u=len(d.get('unconnected_items',[])); print(f'drc: {v} errors, {u} unconnected'); sys.exit(1 if v or u else 0)" "$OUT/drc-panel.json"
G="$OUT/gerber-panel"
rm -rf "$G" && mkdir -p "$G"
$K pcb export gerbers --layers F.Cu,B.Cu,B.Paste,F.SilkS,B.SilkS,F.Mask,B.Mask,Edge.Cuts \
  --subtract-soldermask --no-x2 -o "$G" "$PCB" >/dev/null
T="$OUT/paste-panel"
rm -rf "$T" && mkdir -p "$T/d" "$T/sw"
tools/pcb/kicad_python.sh ulpsplit/scripts/paste_only.py "$PCB" "$T/d/panel.kicad_pcb" D 2>/dev/null
tools/pcb/kicad_python.sh ulpsplit/scripts/paste_only.py "$PCB" "$T/sw/panel.kicad_pcb" SW 2>/dev/null
$K pcb export gerbers --layers F.Paste --no-x2 -o "$G" "$T/d/panel.kicad_pcb" >/dev/null
S="$OUT/stencil-panel"
rm -rf "$S" && mkdir -p "$S"
$K pcb export gerbers --layers F.Paste,Edge.Cuts --no-x2 -o "$S" "$T/sw/panel.kicad_pcb" >/dev/null
rm -f "$S"/*.gbrjob
(cd "$S" && rm -f ../ulpsplit-panel-stencil.zip && zip -q -r ../ulpsplit-panel-stencil.zip .)
rm -rf "$T"
$K pcb export drill --format excellon --excellon-separate-th --generate-map --map-format gerberx2 -o "$G/" "$PCB" >/dev/null
(cd "$G" && rm -f ../ulpsplit-panel-gerber.zip && zip -q -r ../ulpsplit-panel-gerber.zip .)
$K pcb export pos --format csv --units mm --side front -o "$OUT/pos-panel.csv" "$PCB" >/dev/null
python3 -I ulpsplit/scripts/assembly.py "$OUT/pos-panel.csv" "$OUT/bom-panel.csv" "$OUT/cpl-panel.csv" panel
"$K" pcb export svg --layers F.SilkS,F.Fab,Edge.Cuts --page-size-mode 2 --exclude-drawing-sheet -o "$OUT/front-panel.svg" "$PCB" >/dev/null
echo "panel: $OUT/ulpsplit-panel-gerber.zip, $OUT/ulpsplit-panel-stencil.zip, bom-panel.csv, cpl-panel.csv"
