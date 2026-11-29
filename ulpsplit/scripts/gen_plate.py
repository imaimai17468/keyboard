#!/usr/bin/env python3
"""底板（FR-4 0.8 mm、銅なし）の KiCad データを作る。輪郭は gen_case.py が書き出す plate_{side}.json。

KiCad 同梱の Python で実行する:
  scripts/kicad_python.sh ulpsplit/scripts/gen_plate.py ulpsplit/build/case/plate_left.json ulpsplit/pcb/plate_left.kicad_pcb
外形・肉抜きの窓・ネジ穴は、すべて Edge.Cuts の線（JLCPCB は内側の切り抜きも Edge.Cuts で読む）。
"""
import json
import sys
from pathlib import Path

import pcbnew


def main() -> None:
    src, dst = Path(sys.argv[1]), Path(sys.argv[2])
    loops = json.loads(src.read_text())["loops"]
    board = pcbnew.BOARD()
    board.GetDesignSettings().SetCopperLayerCount(2)
    for pts in loops:
        for (ax, ay), (bx, by) in zip(pts, pts[1:] + pts[:1]):
            s = pcbnew.PCB_SHAPE(board, pcbnew.SHAPE_T_SEGMENT)
            s.SetStart(pcbnew.VECTOR2I_MM(ax, ay))
            s.SetEnd(pcbnew.VECTOR2I_MM(bx, by))
            s.SetLayer(pcbnew.Edge_Cuts)
            s.SetWidth(pcbnew.FromMM(0.1))
            board.Add(s)
    dst.parent.mkdir(parents=True, exist_ok=True)
    board.Save(str(dst))
    print(f"wrote {dst}: {len(loops)} loops")


if __name__ == "__main__":
    main()
