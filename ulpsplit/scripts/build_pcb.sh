#!/bin/sh
# 左右の基板: 生成 → 自動配線 → DRC → ガーバー zip（ペーストはダイオードだけ）・スイッチ用ステンシル zip・実装用 BOM・座標表 → 表の 1:1 図
set -eu
cd "$(dirname "$0")/../.."
K=/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli
OUT=ulpsplit/build/pcb
mkdir -p "$OUT"
.venv/bin/python ulpsplit/scripts/contour.py ulpsplit/data/parts.json ulpsplit/data/layout_params.json ulpsplit/build/layout/contour.json 2>/dev/null
for SIDE in left right; do
  PCB=ulpsplit/pcb/$SIDE.kicad_pcb
  echo "== $SIDE"
  # パイプにすると set -e が生成の失敗を見逃すので、ログに書いて終了コードを見る
  tools/pcb/kicad_python.sh ulpsplit/scripts/gen_pcb.py $SIDE ulpsplit/data/parts.json ulpsplit/data/layout_params.json "$PCB" \
    > "$OUT/gen-$SIDE.log" 2>&1 || { cat "$OUT/gen-$SIDE.log"; echo "gen_pcb failed ($SIDE)"; exit 1; }
  grep -v -e stdpbase -e "^未確認" "$OUT/gen-$SIDE.log" || true
  tools/pcb/kicad_python.sh macjis/scripts/route.py "$PCB" 300 > "$OUT/route-$SIDE.log" 2>&1 || { tail -20 "$OUT/route-$SIDE.log"; exit 1; }
  grep -E '^routed' "$OUT/route-$SIDE.log" || true
  $K pcb drc --format json --severity-error -o "$OUT/drc-$SIDE.json" "$PCB" >/dev/null
  python3 -I -c "import json,sys; d=json.load(open(sys.argv[1])); v=len(d.get('violations',[])); u=len(d.get('unconnected_items',[])); print(f'drc: {v} errors, {u} unconnected'); sys.exit(1 if v or u else 0)" "$OUT/drc-$SIDE.json"
  G="$OUT/gerber-$SIDE"
  rm -rf "$G" && mkdir -p "$G"
  $K pcb export gerbers --layers F.Cu,B.Cu,B.Paste,F.SilkS,B.SilkS,F.Mask,B.Mask,Edge.Cuts \
    --subtract-soldermask --no-x2 -o "$G" "$PCB" >/dev/null
  # ペーストは 2 つに分ける。基板の注文（JLCPCB の実装）にはダイオードの所だけ、
  # 自分で使うステンシルにはスイッチの所だけ。ファイル名をそろえるため同じ名前のコピーから出す
  T="$OUT/paste-$SIDE"
  rm -rf "$T" && mkdir -p "$T/d" "$T/sw"
  tools/pcb/kicad_python.sh ulpsplit/scripts/paste_only.py "$PCB" "$T/d/$SIDE.kicad_pcb" D 2>/dev/null
  tools/pcb/kicad_python.sh ulpsplit/scripts/paste_only.py "$PCB" "$T/sw/$SIDE.kicad_pcb" SW 2>/dev/null
  $K pcb export gerbers --layers F.Paste --no-x2 -o "$G" "$T/d/$SIDE.kicad_pcb" >/dev/null
  S="$OUT/stencil-$SIDE"
  rm -rf "$S" && mkdir -p "$S"
  $K pcb export gerbers --layers F.Paste,Edge.Cuts --no-x2 -o "$S" "$T/sw/$SIDE.kicad_pcb" >/dev/null
  rm -f "$S"/*.gbrjob
  (cd "$S" && rm -f "../ulpsplit-$SIDE-stencil.zip" && zip -q -r "../ulpsplit-$SIDE-stencil.zip" .)
  rm -rf "$T"
  $K pcb export drill --format excellon --excellon-separate-th --generate-map --map-format gerberx2 -o "$G/" "$PCB" >/dev/null
  (cd "$G" && rm -f "../ulpsplit-$SIDE-gerber.zip" && zip -q -r "../ulpsplit-$SIDE-gerber.zip" .)
  $K pcb export pos --format csv --units mm --side front -o "$OUT/pos-$SIDE.csv" "$PCB" >/dev/null
  python3 -I ulpsplit/scripts/assembly.py "$OUT/pos-$SIDE.csv" "$OUT/bom-$SIDE.csv" "$OUT/cpl-$SIDE.csv"
  "$K" pcb export svg --layers F.SilkS,F.Fab,Edge.Cuts --page-size-mode 2 --exclude-drawing-sheet -o "$OUT/front-$SIDE.svg" "$PCB" >/dev/null
done
echo "gerber: $OUT/ulpsplit-{left,right}-gerber.zip（ダイオードだけ実装）, stencil: $OUT/ulpsplit-{left,right}-stencil.zip（スイッチだけ）"
(
  cd "$OUT"
  rm -f ulpsplit-pg1316s-rfq.zip
  zip -q ulpsplit-pg1316s-rfq.zip ulpsplit-left-gerber.zip ulpsplit-right-gerber.zip \
    ulpsplit-left-stencil.zip ulpsplit-right-stencil.zip \
    bom-left.csv bom-right.csv cpl-left.csv cpl-right.csv front-left.svg front-right.svg
)
