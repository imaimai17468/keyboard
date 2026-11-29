#!/usr/bin/env python3
"""gen_case.py が書き出す輪郭とネジ穴から、銅なしの底板を作る。"""

import json
import sys
from pathlib import Path

import pcbnew

from gen_pcb import Builder, _mount_hole, _outline


def main() -> None:
    side, src, dst = sys.argv[1], Path(sys.argv[2]), Path(sys.argv[3])
    spec = json.loads(src.read_text())[side]
    builder = Builder()
    builder.board.GetDesignSettings().SetBoardThickness(pcbnew.FromMM(spec["thickness"]))
    _outline(builder, spec["outline"])
    for window in spec.get("windows", []):  # 鉄片の窓。JLCPCB は内側の Edge.Cuts を切り抜きとして読む
        _outline(builder, window)
    for x, y, d in spec.get("feet", []):  # ゴム足を貼る位置の目印（裏のシルク）
        c = pcbnew.PCB_SHAPE(builder.board, pcbnew.SHAPE_T_CIRCLE)
        c.SetCenter(pcbnew.VECTOR2I_MM(x, y))
        c.SetEnd(pcbnew.VECTOR2I_MM(x + d / 2, y))
        c.SetLayer(pcbnew.B_SilkS)
        c.SetWidth(pcbnew.FromMM(0.15))
        builder.board.Add(c)
    for index, (x, y) in enumerate(spec["screws"], start=1):
        _mount_hole(builder, f"H{index}", x, y)
    dst.parent.mkdir(parents=True, exist_ok=True)
    builder.board.Save(str(dst))
    print(f"wrote {dst}: {len(spec['screws'])} non-plated holes, {len(spec.get('windows', []))} windows")


if __name__ == "__main__":
    main()
