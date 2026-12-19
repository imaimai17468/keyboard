#!/usr/bin/env python3
"""基板を実寸（1:1）で紙に印刷するための PDF を作る。届いたスイッチと XIAO を紙の上に載せて、
端子・位置決め穴・向きが合うかを確かめるため（diy-keyboard の基板の段階の関門）。

KiCad 同梱の Python で実行する:
  tools/pcb/kicad_python.sh ulpsplit/scripts/print_1to1.py ulpsplit/pcb/left.kicad_pcb ulpsplit/build/print/left.kicad_pcb

基板の座標は原点の近くにあり、そのままでは A4 の紙からはみ出す。写しを作って紙の中に動かし、
印刷の倍率を確かめる 100 mm の線を足す。PDF にするのは kicad-cli（ulpsplit/scripts/build_print.sh）。
"""
import sys

import pcbnew

MARGIN_MM = 25.0
SCALE_BAR_MM = 100.0


def mm(v: float) -> int:
    return pcbnew.FromMM(v)


def main() -> None:
    src, dst = sys.argv[1], sys.argv[2]
    board = pcbnew.LoadBoard(src)
    bb = board.GetBoardEdgesBoundingBox()
    # 基板の左上を紙の余白の位置へ
    dx = mm(MARGIN_MM) - bb.GetX()
    dy = mm(MARGIN_MM + 15.0) - bb.GetY()
    delta = pcbnew.VECTOR2I(dx, dy)
    for item in list(board.GetDrawings()) + list(board.GetFootprints()) + list(board.GetTracks()) + list(board.Zones()):
        item.Move(delta)

    w_mm = pcbnew.ToMM(bb.GetWidth())
    h_mm = pcbnew.ToMM(bb.GetHeight())
    layer = pcbnew.Cmts_User
    y_bar = MARGIN_MM + 15.0 + h_mm + 12.0
    line = pcbnew.PCB_SHAPE(board, pcbnew.SHAPE_T_SEGMENT)
    line.SetStart(pcbnew.VECTOR2I(mm(MARGIN_MM), mm(y_bar)))
    line.SetEnd(pcbnew.VECTOR2I(mm(MARGIN_MM + SCALE_BAR_MM), mm(y_bar)))
    line.SetLayer(layer)
    line.SetWidth(mm(0.3))
    board.Add(line)
    for x in (MARGIN_MM, MARGIN_MM + SCALE_BAR_MM):  # 両端の縦線
        tick = pcbnew.PCB_SHAPE(board, pcbnew.SHAPE_T_SEGMENT)
        tick.SetStart(pcbnew.VECTOR2I(mm(x), mm(y_bar - 3)))
        tick.SetEnd(pcbnew.VECTOR2I(mm(x), mm(y_bar + 3)))
        tick.SetLayer(layer)
        tick.SetWidth(mm(0.3))
        board.Add(tick)

    def text(s: str, x: float, y: float, size: float = 3.0) -> None:
        t = pcbnew.PCB_TEXT(board)
        t.SetText(s)
        t.SetLayer(layer)
        t.SetTextSize(pcbnew.VECTOR2I(mm(size), mm(size)))
        t.SetTextThickness(mm(size * 0.15))
        t.SetHorizJustify(pcbnew.GR_TEXT_H_ALIGN_LEFT)
        t.SetPosition(pcbnew.VECTOR2I(mm(x), mm(y)))
        board.Add(t)

    name = src.rsplit("/", 1)[-1].replace(".kicad_pcb", "")
    text(f"ulpsplit {name}  1:1 (print at 100%, no fit-to-page)", MARGIN_MM, MARGIN_MM)
    text(f"board {w_mm:.2f} x {h_mm:.2f} mm, top view", MARGIN_MM, MARGIN_MM + 5.0, 2.5)
    text(f"this line = {SCALE_BAR_MM:.0f} mm", MARGIN_MM, y_bar + 7.0, 2.5)
    board.Save(dst)
    print(f"wrote {dst}: board {w_mm:.2f} x {h_mm:.2f} mm moved onto A4")


if __name__ == "__main__":
    main()
