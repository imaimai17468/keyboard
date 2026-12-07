#!/usr/bin/env python3
"""机の上に置く、立てて入れる仕切りの入れ物を作り、P2S の板に置いた Bambu Studio のプロジェクトの 3MF を書く。

usage: .venv/bin/python workshop/desk/cell_tray.py [出力フォルダ（既定 build/desk）]

セルの中は 80 × 40 mm（利用者の指定）で、横に 2 個、奥に 3 列の 6 個（机の上に置きやすい、正方形に近い形）。入れる物はテスター、やすりケース、電動ドライバーのケース、
紙やすり、ジャンパー線、刷ったノギス。高さ 60 mm（入れる物はどれも硬いケースで、背の 1/3 ほどが入れば立つ。90 mm から下げた）。外の大きさは P2S の板（256 mm 角）
に 1 回で刷れる大きさにする。サポートの要らない形（縦の壁と、板に載る底だけ）。
"""
import sys
from pathlib import Path

import numpy as np
from build123d import (Axis, BuildPart, BuildSketch, Locations, Mode, Plane, Rectangle, RectangleRounded, chamfer,
                       export_stl, extrude, fillet)

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "workshop/gridfinity"))
import make_plates as MP  # noqa: E402

CELL = (80.0, 40.0)          # セルの中（横、奥）
NX, NY = 2, 3
WALL = 2.0                   # 外の壁と仕切りの厚さ
FLOOR = 2.0
HEIGHT = 60.0
OUT_R = 5.0                  # 外の角の半径
IN_R = 2.0                   # セルの中の角の半径
TOP_CHAMFER = 0.6            # 上の縁の面取り
BED = 256.0


def outer():
    return NX * CELL[0] + (NX + 1) * WALL, NY * CELL[1] + (NY + 1) * WALL


def tray():
    w, d = outer()
    assert w <= BED - 6 and d <= BED - 6, (w, d)
    with BuildPart() as p:
        with BuildSketch():
            RectangleRounded(w, d, OUT_R)
        extrude(amount=HEIGHT)
        with BuildSketch(Plane.XY.offset(FLOOR)):
            for i in range(NX):
                for j in range(NY):
                    x = -w / 2 + WALL + CELL[0] / 2 + i * (CELL[0] + WALL)
                    y = -d / 2 + WALL + CELL[1] / 2 + j * (CELL[1] + WALL)
                    with Locations((x, y)):
                        RectangleRounded(*CELL, IN_R)
        extrude(amount=HEIGHT, mode=Mode.SUBTRACT)
        top = p.edges().filter_by_position(Axis.Z, HEIGHT - 0.01, HEIGHT + 0.01)
        chamfer(top, TOP_CHAMFER)
    return p.part


def mesh(shape):
    vs, ts = shape.tessellate(0.02, 0.2)
    v = np.array([[q.X, q.Y, q.Z] for q in vs])
    return v - [0, 0, v[:, 2].min()], np.array(ts)


def main():
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "build/desk"
    out.mkdir(parents=True, exist_ok=True)
    part = tray()
    bb = part.bounding_box()
    print(f"外: {bb.size.X:.1f} × {bb.size.Y:.1f} × {bb.size.Z:.1f} mm、セル {NX} × {NY}（中 {CELL[0]:.0f} × {CELL[1]:.0f}）、"
          f"塊 {len(part.solids())}、体積 {part.volume / 1000:.1f} cm³")
    export_stl(part, str(out / "cell_tray_2x3_h60.stl"))
    v, t = mesh(part)
    _, _, settings = MP.load(MP.SOURCES["lower"])
    dst = out / "机の仕切り入れ_80x40_2x3_h60.3mf"
    MP.write(dst, [("机の仕切り入れ", [("机の仕切り入れ", v, t, 0.0, 0.0)])], settings)
    print(dst)


if __name__ == "__main__":
    main()
