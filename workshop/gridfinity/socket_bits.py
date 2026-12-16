#!/usr/bin/env python3
"""ソケットビット（CONTYU、1/4 インチの六角軸、全長 65 mm、6〜19 mm の 10 本。Amazon B0DWLD2QN1）を立てる Gridfinity の箱（3 × 1 マス、千鳥に 1 列）を作り、
P2S の板に置いた Bambu Studio のプロジェクトの 3MF を書く。

usage: .venv/bin/python workshop/gridfinity/socket_bits.py [出力フォルダ（既定 workshop/build/gridfinity）]

六角軸の側を箱の六角の穴に挿して立てる。軸は 10 本とも 1/4 インチ（二面幅 6.35 mm）なので穴は 1 種類。ソケットの側は上に出るので、
穴の間隔だけをソケットの外径で決める。外径は実物を測らず、ISO 2725-1:2017 の表の d1 max（差し込み角 6.3 と 10 の表の大きい方）
を使う。ソケットビットはこの規格の外なので、隣とのすき間を足しておく。

Gridfinity の寸法は公開の仕様（Zack Freedman）: 1 マス 42 mm、箱の外 42 × n − 0.5、角の半径 3.75、足の形は下から 45° の面
0.8、縦 1.8、45° の面 2.15（高さ 4.75）、高さの単位 7 mm。積み重ねの縁（stacking lip）は付けない（引き出しの中に置く）。
"""
import sys
from pathlib import Path

from build123d import (Align, Axis, BuildPart, BuildSketch, Location, Locations, Mode, Plane, RegularPolygon, Text, add,
                       chamfer, extrude, loft, Pos, RectangleRounded, Box, export_stl)

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
import make_plates as MP  # noqa: E402

GRID, UNIT = 42.0, 7.0
NX, NY, NU = 3, 1, 3                          # 3 × 1 マス、高さ 3u
OUT_R = 3.75
FOOT = (0.8, 1.8, 2.15)                       # 足の 45° の面、縦、45° の面
HEX_AF = 6.35 + 0.35                          # 1/4 インチの六角軸の穴の二面幅（FDM の穴は細く出る分を足す）
HOLE_DEPTH = 14.0
GAP = 1.5                                     # ソケットどうしのすき間
EDGE = 1.0                                    # ソケットと箱の縁のすき間（はみ出さない）
# ISO 2725-1:2017 の d1 max（mm）。二面幅 → 外径の上限
D1 = {6: 10.1, 7: 11.0, 8: 12.2, 10: 14.7, 12: 17.2, 13: 18.5, 14: 19.7, 15: 21.5, 17: 23.5, 19: 26.0}
ORDER = (19, 6, 17, 7, 15, 8, 14, 10, 13, 12)    # 太いのと細いのを交互に、奥と手前へ互い違いに置く（千鳥）
TEXT_H = 3.5


def layout():
    """各ソケットの穴の中心 (size, x, y)。ORDER の順に左から、奥と手前の縁に交互に寄せて、前に置いたどれとも当たらない
    いちばん左に置き、余った長さを均等に配る。"""
    w = GRID * NX - 0.5
    d = GRID * NY - 0.5
    xs, ys = [], []
    for i, s in enumerate(ORDER):
        r = D1[s] / 2
        ymax = d / 2 - EDGE - r
        assert ymax >= 0, f"{s} mm が奥行に入らない"
        y = ymax if i % 2 == 0 else -ymax
        x = max(EDGE + r, xs[-1] if xs else 0.0)          # 左から順に並べる
        for (xj, yj), sj in zip(zip(xs, ys), ORDER):
            need = (D1[sj] + D1[s]) / 2 + GAP
            dy = abs(y - yj)
            if need > dy:
                x = max(x, xj + (need ** 2 - dy ** 2) ** 0.5)
        xs.append(x)
        ys.append(y)
    length = max(x + D1[s] / 2 for x, s in zip(xs, ORDER)) + EDGE
    assert length <= w, f"長さが足りない: {length:.1f} > {w:.1f}"
    k = (w - 2 * EDGE - D1[ORDER[0]] / 2 - D1[ORDER[-1]] / 2) / (length - 2 * EDGE - D1[ORDER[0]] / 2 - D1[ORDER[-1]] / 2)
    x0 = xs[0]
    out = [(s, -w / 2 + x0 + (x - x0) * k, y) for s, x, y in zip(ORDER, xs, ys)]   # 間を広げて長さいっぱいに
    for i, (a, xa, ya) in enumerate(out):                 # どの 2 本も当たらないか
        for b, xb, yb in out[i + 1:]:
            dist = ((xa - xb) ** 2 + (ya - yb) ** 2) ** 0.5
            assert dist >= (D1[a] + D1[b]) / 2 + GAP - 1e-6, (a, b, dist)
    return out


def foot():
    """1 マスの足（下から 45° 0.8、縦 1.8、45° 2.15）。"""
    a, b, c = FOOT
    top = GRID - 0.5
    s0, s1 = top - 2 * (a + c), top - 2 * c
    r0, r1 = OUT_R - (a + c), OUT_R - c
    with BuildPart() as p:
        with BuildSketch(Plane.XY) as k0:
            RectangleRounded(s0, s0, r0)
        with BuildSketch(Plane.XY.offset(a)) as k1:
            RectangleRounded(s1, s1, r1)
        loft()
        with BuildSketch(Plane.XY.offset(a)):
            RectangleRounded(s1, s1, r1)
        extrude(amount=b)
        with BuildSketch(Plane.XY.offset(a + b)):
            RectangleRounded(s1, s1, r1)
        with BuildSketch(Plane.XY.offset(a + b + c)):
            RectangleRounded(top, top, OUT_R)
        loft()
    return p.part


def bin_shape():
    base_h = sum(FOOT)
    h = NU * UNIT
    w, d = GRID * NX - 0.5, GRID * NY - 0.5
    holes = layout()
    with BuildPart() as p:
        f = foot()
        for i in range(NX):
            for j in range(NY):
                add(f.moved(Location(((i - (NX - 1) / 2) * GRID, (j - (NY - 1) / 2) * GRID, 0))))
        with BuildSketch(Plane.XY.offset(base_h)):
            RectangleRounded(w, d, OUT_R)
        extrude(amount=h - base_h)
        with BuildSketch(Plane.XY.offset(h)):
            for s, x, y in holes:
                with Locations((x, y)):
                    RegularPolygon(HEX_AF / 2, 6, major_radius=False)
        extrude(amount=-HOLE_DEPTH, mode=Mode.SUBTRACT)
        with BuildSketch(Plane.XY.offset(h)):          # 数字はソケットの下に隠れる所（穴の、箱の中央の側）に彫る
            for s, x, y in holes:
                off = HEX_AF / 2 + 0.8 + TEXT_H / 2
                with Locations((x, y - off if y > 0 else y + off)):     # 箱の中央の側
                    Text(str(s), font_size=TEXT_H, align=(Align.CENTER, Align.CENTER))
        extrude(amount=-0.6, mode=Mode.SUBTRACT)
    return p.part


def mesh(shape):
    import numpy as np
    vs, ts = shape.tessellate(0.02, 0.2)
    v = np.array([[q.X, q.Y, q.Z] for q in vs])
    t = np.array(ts)
    return v - [0, 0, v[:, 2].min()], t


def main():
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "workshop/build/gridfinity"
    out.mkdir(parents=True, exist_ok=True)
    for s, x, y in layout():
        print(f"{s:2d} mm: 穴 ({x:6.1f}, {y:6.1f})  外径の上限 {D1[s]}")
    part = bin_shape()
    bb = part.bounding_box()
    print(f"箱: {bb.size.X:.1f} × {bb.size.Y:.1f} × {bb.size.Z:.1f} mm、塊 {len(part.solids())}、体積 {part.volume / 1000:.1f} cm³")
    export_stl(part, str(out / "socket_bits_3x1x3u.stl"))
    v, t = mesh(part)
    _, _, settings = MP.load(MP.SOURCES["lower"])
    dst = out / "ソケットビット立て_3x1x3u.3mf"
    MP.write(dst, [("ソケットビット立て", [("ソケットビット立て", v, t, 0.0, 0.0)])], settings)
    print(dst)


if __name__ == "__main__":
    main()
