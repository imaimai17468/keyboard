#!/bin/sh
# 左右の基板の 1:1 印刷用 PDF を作る（ulpsplit/build/print/ulpsplit-1to1.pdf、A4 横、左右で 2 ページ）
set -eu
cd "$(dirname "$0")/../.."
KICAD_CLI=/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli
OUT=ulpsplit/build/print
mkdir -p "$OUT"
for side in left right; do
  tools/pcb/kicad_python.sh ulpsplit/scripts/print_1to1.py "ulpsplit/pcb/$side.kicad_pcb" "$OUT/$side.kicad_pcb"
  "$KICAD_CLI" pcb export pdf --mode-single --layers Edge.Cuts,F.Cu,F.SilkS,Cmts.User --black-and-white \
    --drill-shape-opt 2 -o "$OUT/1to1-$side.pdf" "$OUT/$side.kicad_pcb" > /dev/null
done
.venv/bin/python - "$OUT" <<'EOF'
import sys
from pathlib import Path
from pypdf import PdfWriter
out = Path(sys.argv[1])
w = PdfWriter()
for side in ("left", "right"):
    w.append(str(out / f"1to1-{side}.pdf"))
w.write(str(out / "ulpsplit-1to1.pdf"))
print(f"wrote {out / 'ulpsplit-1to1.pdf'}")
EOF
