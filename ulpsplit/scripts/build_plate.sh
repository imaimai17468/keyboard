#!/bin/sh
# 底板（FR-4 0.8 mm、銅なし）: gen_case.py の輪郭 → KiCad → JLCPCB 用ガーバー zip
set -eu
cd "$(dirname "$0")/../.."
K=/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli
OUT=ulpsplit/build/plate
mkdir -p "$OUT"
for SIDE in left right; do
  PCB=ulpsplit/pcb/plate_$SIDE.kicad_pcb
  tools/pcb/kicad_python.sh ulpsplit/scripts/gen_plate.py "$SIDE" ulpsplit/build/case/plate_layout.json "$PCB" > "$OUT/gen-$SIDE.log" 2>&1 \
    || { cat "$OUT/gen-$SIDE.log"; exit 1; }
  grep -v stdpbase "$OUT/gen-$SIDE.log" || true
  "$K" pcb drc --severity-error --exit-code-violations -o "$OUT/drc-$SIDE.txt" "$PCB"
  G="$OUT/gerber-$SIDE"
  rm -rf "$G" && mkdir -p "$G"
  $K pcb export gerbers --layers F.Cu,B.Cu,F.Mask,B.Mask,B.Silkscreen,Edge.Cuts --no-x2 -o "$G" "$PCB" >/dev/null
  "$K" pcb export drill --format excellon --excellon-separate-th -o "$G/" "$PCB" >/dev/null
  (cd "$G" && rm -f "../ulpsplit-plate-$SIDE-gerber.zip" && zip -q -r "../ulpsplit-plate-$SIDE-gerber.zip" .)
done
echo "plate gerber: $OUT/ulpsplit-plate-left-gerber.zip, $OUT/ulpsplit-plate-right-gerber.zip"
