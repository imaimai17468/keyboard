#!/usr/bin/env python3
"""CHERRY MX ULP 用の、折れにくい単純なキーキャップを作る（JLC3DP の Imagine Black、SLA）。

内側（スイッチの 4 つの角をつかむ所、抜け止めの爪、裏のカムと消音のヒレ以外の形）は、CHERRY が配る
ulp_cap.stp（Keeb Supply 配布、ulpsplit/build/ref/cherry/）をそのまま使う。カムの向きを間違えると
スイッチの台座を傷めるので（CHERRY MX ULP Design Guideline 4 章）、形を描き直さない。
外側だけ肉を足して折れにくくする:
- 外形を outer_w × outer_d に削り、壁を四方とも KEYCAP_MIN_WALL_MM 以上にする。純正の横の壁の中央にある
  逃げ（内側 14.0 mm）は埋めて、内側を 13.2 mm にそろえる（スイッチの幅は最大 13.08 mm）
- 天板の上に 0.4 mm 足して TOP_T_MM にする（純正は 0.4 mm）
- 外の縦の角と天面のふちを丸める
カムの側（+x）のスカートの下端に、向きの印の小さな切り欠きを付ける。
homing が True なら、天面に F・J の突起（4.0 × 1.0 × 高さ 0.5 mm、macjis と同じ）を足す。

座標: 天面が +Z、スイッチ側（開いた側）が −Z。原点は内側の中心、Z = 0 が純正の天板の下面。

usage: .venv/bin/python ulpsplit/scripts/gen_keycap.py ulpsplit/data/parts.json ulpsplit/build/keycaps
"""
from __future__ import annotations

import sys
from functools import lru_cache
from pathlib import Path

from build123d import (Axis, Box, Location, Plane, Pos, Rot, export_step, export_stl, fillet, import_step,
                       section)

ROOT = Path(__file__).resolve().parent.parent
CHERRY_STEP = ROOT / "build/ref/cherry/ulp_cap.stp"

KEYCAP_MIN_WALL_MM = 0.8  # JLC3DP の SLA の推奨（10 × 10 mm 以上の部品で 0.8 mm、3D Printing Design Guideline）
TOP_T_MM = 0.8
INNER_W_MM = 13.2  # 横（スイッチの 13.08 mm の方向）。CHERRY Schnittstelle MX-ULP D-D
INNER_D_MM = 13.85  # 奥行き（スイッチの 13.6 mm の方向）。同 C-C
CORNER_R_MM = 0.6
TOP_EDGE_R_MM = 0.3
HOMING = (4.0, 1.0, 0.5)
FUSE_TOL_MM = 1e-3
# 向きの印: カムの側（+x）の壁の下端の中央に付ける切り欠き（幅 y, 奥行き x, 高さ z）。
# 180° 逆にもはまるので、付けるときにこの印でカムの側を見分ける（向きを間違えるとスイッチを傷める）
NOTCH = (1.2, 0.4, 0.4)


@lru_cache(maxsize=1)
def _cherry():
    """純正のキャップを、天面 +Z・内側の中心が原点になるように置いた物と、その天面・下端の Z を返す。"""
    # STEP は Y が天面の向きで、内側の 13.85 mm（スイッチの 13.6 mm の方向）が X に来る。
    # 天面を +Z にしてから Z まわりに 90° 回し、13.2 mm（4 つの角でつかむ方向）を X（基板の 13.08 mm の方向）に合わせる
    cap = Rot(0, 0, 90) * (Rot(90, 0, 0) * import_step(str(CHERRY_STEP)))
    bb = cap.bounding_box()
    sec = section(cap, Plane.XY.offset(bb.min.Z + 0.7))
    face = max(sec.faces(), key=lambda f: f.area)
    hole = max(face.inner_wires(), key=lambda w: w.bounding_box().size.X * w.bounding_box().size.Y).bounding_box()
    c = hole.center()
    cap = Pos(-c.X, -c.Y, 0) * cap
    bb = cap.bounding_box()
    return cap, bb.max.Z, bb.min.Z


def make_keycap(outer_w: float, outer_d: float, homing: bool):
    cap, top, bottom = _cherry()
    new_top = TOP_T_MM  # 純正の天板の下面が Z = 0 なので、天面を TOP_T_MM に上げる
    height = new_top - bottom
    outer = Pos(0, 0, bottom + height / 2) * Box(outer_w, outer_d, height)
    outer = fillet(outer.edges().filter_by(Axis.Z), CORNER_R_MM)
    outer = fillet(outer.edges().group_by(Axis.Z)[-1], TOP_EDGE_R_MM)
    cavity = Pos(0, 0, bottom / 2 - 0.05) * Box(INNER_W_MM, INNER_D_MM, -bottom + 0.1)
    # 純正の内側の面と、足した肉の面がぴったり重なるので、許容誤差つきで結合する（無いと結合に失敗する）
    part = (cap & outer).solids()[0].fuse(outer - cavity, tol=FUSE_TOL_MM)
    nw, nd, nh = NOTCH
    part = part - Pos(outer_w / 2 - nd / 2 + 0.01, 0, bottom + nh / 2 - 0.01) * Box(nd + 0.02, nw, nh + 0.02)
    if homing:
        hw, hd, hh = HOMING
        part = part.fuse(Pos(0, 0, new_top + hh / 2) * Box(hw, hd, hh), tol=FUSE_TOL_MM)
    return part


def keycap_min_wall(part) -> float:
    """スカートの中ほどの断面で、外の輪郭と内側の穴の、四方の距離の最小（mm）。"""
    bb = part.bounding_box()
    sec = section(part, Plane.XY.offset(bb.min.Z + 0.7))
    face = max(sec.faces(), key=lambda f: f.area)
    o = face.outer_wire().bounding_box()
    i = max(face.inner_wires(), key=lambda w: w.bounding_box().size.X * w.bounding_box().size.Y).bounding_box()
    return min(o.max.X - i.max.X, i.min.X - o.min.X, o.max.Y - i.max.Y, i.min.Y - o.min.Y)


def keycap_top_thickness(part, at: tuple[float, float] = (3.5, 3.0)) -> float:
    """天板だけを通る細い柱（0.2 mm 角）で切り取った体積から、天板の厚さを求める。"""
    bb = part.bounding_box()
    col = Pos(at[0], at[1], (bb.min.Z + bb.max.Z) / 2) * Box(0.2, 0.2, bb.size.Z + 1)
    return (part & col).volume / 0.04


def main() -> None:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from parts import load_parts

    p = load_parts(Path(sys.argv[1]))["keycap"]
    out = Path(sys.argv[2])
    out.mkdir(parents=True, exist_ok=True)
    for name, homing in (("keycap", False), ("keycap_homing", True)):
        part = make_keycap(p["w"], p["d"], homing)
        assert len(part.solids()) == 1, f"{name}: {len(part.solids())} solids"
        export_step(part, str(out / f"{name}.step"))
        export_stl(part, str(out / f"{name}.stl"))
        bb = part.bounding_box()
        print(f"{name}: {bb.size.X:.2f} × {bb.size.Y:.2f} × {bb.size.Z:.2f} mm, wall {keycap_min_wall(part):.2f}, "
              f"top {keycap_top_thickness(part):.2f}")


if __name__ == "__main__":
    main()
