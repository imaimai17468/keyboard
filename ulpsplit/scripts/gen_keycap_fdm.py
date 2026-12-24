#!/usr/bin/env python3
"""Kailh PG1316S 用のキーキャップを、自分の FDM プリンター（Bambu Lab P2S、0.4 mm ノズル、透明 PETG）で刷る形にする。

2026-12-19 に使う人が、市販品（holykeebs）を買わずに自分で印刷すると決めた。外形と高さは純正
（Kailh BSPG1316S-06003、https://docs.holykeebs.com/datasheets/PG1316_1U.pdf）と同じにして、トップケースの穴と
本体の厚さを変えない。純正がスイッチをつかむ細い突起（厚さ約 0.2 mm）は 0.4 mm のノズルでは刷れないので、
突起は付けず、内側の壁でスイッチの上の板を直接つかむ。

つかむ寸法は、純正の突起の先の位置（横 13.80 − 突起 2 × 0.25 ＝ 13.30、縦 13.15）を基準にする。
純正の公差は ±0.03 mm だが FDM は ±0.1〜0.2 mm ずれるので、この基準から 0.05 mm ずつ変えた試し片を刷り、
届いたスイッチにはめて、抜けずに外せる寸法を選ぶ（POCKET_OFFSET_MM を決めて全部を刷る）。

刷る向き: 天面を印刷台に付ける（内側の穴が上に開くのでサポートが要らず、天面は台の面で平らになる）。
F・J の印は、天面に出っ張らせるとサポートが要るので、天面に彫った溝にする。
試し片は、どれがどの寸法か分かるよう、スカートの下端に切り欠きを 1〜7 個入れる（1 個が一番小さい）。

座標: 天面が Z = 0、スカートの下端が Z = −KEYCAP_H（実物の向き）。STL は刷る向き（天面が下）でも出す。

usage: .venv/bin/python ulpsplit/scripts/gen_keycap_fdm.py ulpsplit/build/keycaps_fdm [POCKET_OFFSET_MM]
"""
from __future__ import annotations

import sys
from pathlib import Path

from build123d import Axis, Box, Compound, Pos, Rot, export_stl, fillet

KEYCAP_W = 16.0  # 純正の外形（図面 16.00）
KEYCAP_H = 2.25  # 純正の高さ（図面 2.25）
TOP_T = 0.70  # 純正の天板（図面 0.70）。0.1 mm の層で 7 層
POCKET_W = 13.30  # 横。純正の内側 13.80 から突起 2 × 0.25 を引いた、突起の先の位置
POCKET_D = 13.15  # 縦。純正の断面 B-B の 13.15
CORNER_R = 1.0  # 外の縦の角
POCKET_R = 0.3  # 内側の縦の角（ノズル 0.4 mm の半径ほど）
TOP_EDGE_C = 0.3  # 天面のふち（台に付く側）の面取り。象の足（1 層目の広がり）を目立たせない
HOMING_GROOVE = (4.0, 1.0, 0.3)  # F・J の溝（横 × 縦 × 深さ）
NOTCH = (0.8, 0.5, 0.4)  # 試し片の印の切り欠き（幅 × 奥行き × 高さ）
COUPON_OFFSETS = (-0.15, -0.10, -0.05, 0.0, 0.05, 0.10, 0.15)
POCKET_OFFSET_MM = 0.0  # 試し片で選んだ値に直す
PLATE_COUNT = (40, 2)  # 全部を刷るときの数（ふつう 38 ＋ F・J 2。予備 4 を含む）
PLATE_PITCH = 19.0


def make_keycap(offset: float = POCKET_OFFSET_MM, homing: bool = False, notches: int = 0):
    """実物の向き（天面が Z = 0、下が −Z）のキーキャップ。"""
    outer = Pos(0, 0, -KEYCAP_H / 2) * Box(KEYCAP_W, KEYCAP_W, KEYCAP_H)
    outer = fillet(outer.edges().filter_by(Axis.Z), CORNER_R)
    outer = outer.chamfer(TOP_EDGE_C, None, outer.edges().group_by(Axis.Z)[-1])
    pw, pd = POCKET_W + offset, POCKET_D + offset
    depth = KEYCAP_H - TOP_T
    pocket = Pos(0, 0, -KEYCAP_H + depth / 2 - 0.01) * Box(pw, pd, depth + 0.02)
    pocket = fillet(pocket.edges().filter_by(Axis.Z), POCKET_R)
    part = outer - pocket
    if homing:
        gw, gd, gh = HOMING_GROOVE
        part = part - Pos(0, 0, -gh / 2 + 0.01) * Box(gw, gd, gh + 0.02)
    nw, nd, nh = NOTCH
    for i in range(notches):  # 手前（−y）のスカートの下端に、左から並べる
        x = (i - (notches - 1) / 2) * (nw + 0.8)
        part = part - Pos(x, -KEYCAP_W / 2 + nd / 2 - 0.01, -KEYCAP_H + nh / 2 - 0.01) * Box(nw, nd + 0.02, nh + 0.02)
    return part


def print_pose(part):
    """刷る向き（天面を台に付ける）。台の面が Z = 0。"""
    return Pos(0, 0, 0) * (Rot(180, 0, 0) * part)


def coupon():
    """試し片: 寸法を 0.05 mm ずつ変えた 7 個を、刷る向きで横に並べる。切り欠きの数が左からの番号。"""
    caps = [Pos(i * PLATE_PITCH, 0, 0) * print_pose(make_keycap(o, notches=i + 1)) for i, o in enumerate(COUPON_OFFSETS)]
    return Compound(children=caps)


def plate(offset: float):
    """全部を刷るとき: 刷る向きで 7 列に並べる。F・J の 2 個は最後の行に置く。"""
    n, n_homing = PLATE_COUNT
    caps = []
    for i in range(n):
        homing = i >= n - n_homing
        caps.append(Pos((i % 7) * PLATE_PITCH, (i // 7) * PLATE_PITCH, 0) * print_pose(make_keycap(offset, homing=homing)))
    return Compound(children=caps)


def main() -> None:
    out = Path(sys.argv[1])
    offset = float(sys.argv[2]) if len(sys.argv) > 2 else POCKET_OFFSET_MM
    out.mkdir(parents=True, exist_ok=True)
    export_stl(make_keycap(offset), str(out / "keycap.stl"))
    export_stl(make_keycap(offset, homing=True), str(out / "keycap_homing.stl"))
    export_stl(coupon(), str(out / "coupon.stl"))
    export_stl(plate(offset), str(out / "plate.stl"))
    sizes = ", ".join(f"{i + 1}: {POCKET_W + o:.2f} × {POCKET_D + o:.2f}" for i, o in enumerate(COUPON_OFFSETS))
    print(f"wrote {out}: keycap / keycap_homing / plate (offset {offset:+.2f}), coupon 切り欠きの数 → 内側の寸法 {sizes}")


if __name__ == "__main__":
    main()
