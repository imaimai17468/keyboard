#!/usr/bin/env python3
"""机の上に置く、立てて入れる仕切りの入れ物を作り、P2S の板に置いた Bambu Studio のプロジェクトの 3MF を書く。

usage: .venv/bin/python workshop/desk/cell_tray.py [出力フォルダ（既定 workshop/build/desk）]

セルの中は 80 × 40 mm（利用者の指定）で、横に 2 個、奥に 3 列の 6 個（机の上に置きやすい、正方形に近い形）。入れる物はテスター、やすりケース、電動ドライバーのケース、
紙やすり、ジャンパー線、刷ったノギス。高さ 60 mm（入れる物はどれも硬いケースで、背の 1/3 ほどが入れば立つ。90 mm から下げた）。外の大きさは P2S の板（256 mm 角）
に 1 回で刷れる大きさにする。壁と底は 1.6 mm で、六角形の穴で肉抜きする（先を上下に向け、上の辺を山形にしてサポート無しで刷る）。
"""
import sys
from pathlib import Path

import numpy as np
from build123d import (Axis, BuildPart, BuildSketch, Locations, Mode, Plane, Rectangle, RectangleRounded, RegularPolygon, chamfer,
                       export_stl, extrude, fillet)

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "workshop/gridfinity"))
import make_plates as MP  # noqa: E402

CELL = (80.0, 40.0)          # セルの中（横、奥）
NX, NY = 2, 3
WALL = 1.6                   # 外の壁と仕切りの厚さ（外周の線 2 本ずつで埋まる）
FLOOR = 1.6
HEIGHT = 60.0
OUT_R = 5.0                  # 外の角の半径
IN_R = 2.0                   # セルの中の角の半径
TOP_CHAMFER = 0.4            # 上の縁の面取り
# 肉抜きの六角形の穴（先を上下に向け、上の辺を山形にしてサポート無しで刷る）: 外接円の半径、穴の間の桟、穴を開けない帯
HEX_R = 5.0
HEX_WEB = 2.4
BAND_TOP, BAND_BOTTOM, BAND_SIDE = 8.0, 5.0, 4.0
FLOOR_HOLES = True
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
        if HEX_R:
            for plane, rects in hex_faces(w, d):
                with BuildSketch(plane):
                    for u0, u1, v0, v1, rot in rects:
                        for u, v in hex_grid(u0, u1, v0, v1):
                            with Locations((u, v)):
                                RegularPolygon(HEX_R, 6, rotation=rot)
                extrude(amount=WALL / 2 + 0.6, both=True, mode=Mode.SUBTRACT)
    return p.part


def hex_grid(u0, u1, v0, v1):
    """長方形 (u0..u1, v0..v1) に、先を v の向きに向けた六角形（外接円の半径 HEX_R）を桟 HEX_WEB で並べた中心。真ん中に寄せる。"""
    fw = 3 ** 0.5 * HEX_R                                # 平らな辺どうしの幅（u の向き）
    px = fw + HEX_WEB
    py = px * 3 ** 0.5 / 2
    nu = int((u1 - u0 - fw) // px) + 1 if u1 - u0 >= fw else 0
    nv = int((v1 - v0 - 2 * HEX_R) // py) + 1 if v1 - v0 >= 2 * HEX_R else 0
    out = []
    for j in range(nv):
        shift = px / 2 if j % 2 else 0.0
        n = nu - 1 if (j % 2 and (nu - 1) * px + shift + fw > u1 - u0 + 1e-9) else nu
        width = (n - 1) * px + shift
        uc0 = (u0 + u1) / 2 - ((nu - 1) * px) / 2 + shift
        vc = (v0 + v1) / 2 - ((nv - 1) * py) / 2 + j * py
        for i in range(n):
            u = uc0 + i * px
            if u - fw / 2 >= u0 - 1e-9 and u + fw / 2 <= u1 + 1e-9:
                out.append((u, vc))
    return out


def hex_faces(w, d):
    """穴を開ける面ごとに (Plane, [(u0, u1, v0, v1, 回し方)])。壁は u が壁に沿う向き、v が高さ。底は u = x、v = y。"""
    z0, z1 = FLOOR + BAND_BOTTOM, HEIGHT - BAND_TOP
    xs = [-w / 2 + WALL + CELL[0] / 2 + i * (CELL[0] + WALL) for i in range(NX)]     # セルの真ん中
    ys = [-d / 2 + WALL + CELL[1] / 2 + j * (CELL[1] + WALL) for j in range(NY)]
    xseg = [(x - CELL[0] / 2 + BAND_SIDE, x + CELL[0] / 2 - BAND_SIDE, z0, z1, 90) for x in xs]
    yseg = [(y - CELL[1] / 2 + BAND_SIDE, y + CELL[1] / 2 - BAND_SIDE, z0, z1, 90) for y in ys]
    out = []
    # x に沿う壁（外の前と後ろ、行の間の仕切り）: 法線が y
    wall_ys = [-d / 2 + WALL / 2 + j * (CELL[1] + WALL) for j in range(NY + 1)]
    for yw in wall_ys:
        out.append((Plane(origin=(0, yw, 0), x_dir=(1, 0, 0), z_dir=(0, -1, 0)), xseg))   # 面の v が上（+z）を向く
    # y に沿う壁（外の左と右、列の間の仕切り）: 法線が x
    wall_xs = [-w / 2 + WALL / 2 + i * (CELL[0] + WALL) for i in range(NX + 1)]
    for xw in wall_xs:
        out.append((Plane(origin=(xw, 0, 0), x_dir=(0, 1, 0), z_dir=(1, 0, 0)), yseg))
    if FLOOR_HOLES:
        cells = [(x - CELL[0] / 2 + BAND_SIDE, x + CELL[0] / 2 - BAND_SIDE,
                  y - CELL[1] / 2 + BAND_SIDE, y + CELL[1] / 2 - BAND_SIDE, 90) for x in xs for y in ys]
        out.append((Plane(origin=(0, 0, FLOOR / 2), x_dir=(1, 0, 0), z_dir=(0, 0, 1)), cells))
    return out


def mesh(shape):
    vs, ts = shape.tessellate(0.02, 0.2)
    v = np.array([[q.X, q.Y, q.Z] for q in vs])
    return v - [0, 0, v[:, 2].min()], np.array(ts)


def main():
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "workshop/build/desk"
    out.mkdir(parents=True, exist_ok=True)
    part = tray()
    bb = part.bounding_box()
    print(f"外: {bb.size.X:.1f} × {bb.size.Y:.1f} × {bb.size.Z:.1f} mm、セル {NX} × {NY}（中 {CELL[0]:.0f} × {CELL[1]:.0f}）、"
          f"塊 {len(part.solids())}、体積 {part.volume / 1000:.1f} cm³")
    export_stl(part, str(out / "cell_tray_2x3_h60_hex.stl"))
    v, t = mesh(part)
    _, _, settings = MP.load(MP.SOURCES["lower"])
    dst = out / "机の仕切り入れ_80x40_2x3_h60_六角.3mf"
    MP.write(dst, [("机の仕切り入れ", [("机の仕切り入れ", v, t, 0.0, 0.0)])], settings)
    print(dst)


if __name__ == "__main__":
    main()
