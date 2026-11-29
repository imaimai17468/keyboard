#!/usr/bin/env python3
"""ケースの空洞・基板・ケースの外形の輪郭を、キーの形に沿って作る（iPad の半分の長方形にしない）。

座標は ulpsplit/scripts/netlist.py と同じ（左手側。原点は奥の辺の左端、x 右、y 手前、mm）。
- 空洞 = 次を合わせた形を、半径 CLOSE_R で「広げてから縮め」（クロージング）、隙間を埋めて丸めたもの
  - キーキャップ ＋ 壁とのすき間（case.joint_clear）
  - スイッチ・ダイオードの銅箔 ＋ 基板の端の 0.5 mm ＋ すき間
  - XIAO と USB-C の口、電池、電池の線のパッド
  - 奥の帯（キーの奥の辺から XIAO と配線の通り道の手前まで、全幅）。奥の辺を合わせ目としてまっすぐにする
  その後、奥（y < 0）と USB-C の口より外（左手側は x > iw）を切る。USB-C の口の先が壁の内側の面に来る
- 基板 = 空洞を joint_clear だけ内側へ縮め、電池の所（＋0.5 mm）を切り欠いたもの
- 外形 = 空洞を壁の厚さだけ広げ、奥に合わせ目の厚い壁（壁 ＋ 凸の出っ張り ＋ すき間）を足したもの
右手側は左手側の鏡写し。

usage: .venv/bin/python ulpsplit/scripts/contour.py ulpsplit/data/parts.json ulpsplit/data/layout_params.json ulpsplit/build/layout/contour.json
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

from build123d import Face, Kind, Plane, Polyline, Pos, Rectangle, make_face, mirror, offset

sys.path.insert(0, str(Path(__file__).resolve().parent))
from layout import keycap_corners  # noqa: E402
from netlist import (COPPER_EDGE_MM, ROUTE_CHANNEL_MM, SW_FP_D, SW_FP_W, XIAO_COPPER_HALF_Y, XIAO_L,  # noqa: E402
                     XIAO_USB_MM, rect_poly)
from outline import JOINT_DEPTH_MM, inner_area  # noqa: E402

CLOSE_R = 20.0  # 大きくして、キーの段差の凸凹と XIAO の横の切れ込みを埋める（2026-11-29）
CHORD_MM = 0.1
NOTCH_CLEAR_MM = 0.5
DIODE_PAD = (4.6, 1.4)


def face_from_points(pts) -> Face:
    pts = [(float(x), float(y)) for x, y in pts]
    return make_face(Polyline(*pts, close=True)).faces()[0]


def _rect(x0, y0, x1, y1) -> Face:
    return (Pos((x0 + x1) / 2, (y0 + y1) / 2) * Rectangle(x1 - x0, y1 - y0)).faces()[0]


def _fuse(faces: list[Face]) -> Face:
    s = faces[0]
    for f in faces[1:]:
        s = s.fuse(f)
    s = s.clean()
    return max(s.faces(), key=lambda f: f.area)


def _union(faces: list[Face]):
    """離れた島も残したまま合わせる（一番大きい面だけにしない）。"""
    s = faces[0]
    for f in faces[1:]:
        s = s.fuse(f)
    return s.clean()


def _grow(shape, r: float) -> Face:
    return _fuse(offset(shape, r, kind=Kind.ARC).faces())


def _left(items: dict, parts: dict) -> dict:
    iw, _ = inner_area(parts, "rotated")
    c = parts["case"]["joint_clear"]
    wall = parts["case"]["wall_t"]
    m = COPPER_EDGE_MM + c + CHORD_MM  # 輪郭を 0.5 mm ごとの点で結ぶと曲がった所で内側に入る分を足す
    parts_list = []
    for s in items["switches"]:
        parts_list.append(_grow(face_from_points(keycap_corners(s, parts)), c))
        parts_list.append(_grow(face_from_points(rect_poly(s["x_mm"], s["y_mm"], SW_FP_W, SW_FP_D, s["rot_deg"])), m))
    for d in items["diodes"]:
        parts_list.append(_grow(face_from_points(rect_poly(d["x_mm"], d["y_mm"], *DIODE_PAD, d["rot_deg"])), m))
    x = items["xiao"]
    xiao_back = x["y_mm"] - XIAO_COPPER_HALF_Y
    channel_end = x["y_mm"] + XIAO_COPPER_HALF_Y + COPPER_EDGE_MM + ROUTE_CHANNEL_MM
    parts_list.append(_rect(x["x_mm"] - XIAO_L / 2 - m, xiao_back - m, x["x_mm"] + XIAO_USB_MM, channel_end))
    bx0, by0, bx1, by1 = items["battery"]
    parts_list.append(_rect(bx0 - c, by0 - c, bx1 + c, by1 + c))
    for p in items["bat_pads"]:
        parts_list.append(_rect(p["x_mm"] - 1.5 - m, p["y_mm"] - 1.5 - m, p["x_mm"] + 1.5 + m, p["y_mm"] + 1.5 + m))
    parts_list.append(_rect(0.0, 0.0, iw, channel_end))  # 奥の帯（全幅）
    raw = _union(parts_list)
    closed = _fuse(offset(_grow(raw, CLOSE_R), -CLOSE_R, kind=Kind.ARC).faces())
    cavity = _fuse((closed & _rect(0.0, 0.0, iw, 1000.0)).faces())

    pcb = _fuse(offset(cavity, -c, kind=Kind.ARC).faces())
    pcb = _fuse((pcb - _rect(bx0 - NOTCH_CLEAR_MM, by0 - NOTCH_CLEAR_MM, bx1 + 10.0, by1 + NOTCH_CLEAR_MM)).faces())

    back_t = wall + JOINT_DEPTH_MM + c
    outer = _grow(cavity, wall)
    outer = _fuse((outer & _rect(-wall - 1, -wall, iw + wall + 1, 1000.0)).faces())
    outer = _fuse([outer, _rect(-wall, -back_t, iw + wall, 0.0)])
    return {"cavity": cavity, "pcb": pcb, "outer": outer}


def contour(items: dict, parts: dict, side: str) -> dict:
    """side の基板に載せる物の位置（board_items の結果）から、空洞・基板・外形の輪郭（Face）を返す。
    右手側でも、鏡写しの前の左手側の位置から作って鏡写しにする（左右で同じ形にするため）。"""
    if side == "left":
        return _left(items, parts)
    iw, _ = inner_area(parts, "rotated")
    left = _left(_unmirror(items, iw), parts)
    plane = Plane.YZ.offset(iw / 2)
    out = {}
    for k, v in left.items():
        f = mirror(v, plane).faces()[0]
        if f.normal_at().Z < 0:  # 鏡写しで表裏が逆になるので、押し出しの向き（+Z）にそろえる
            f = Face(f.wrapped.Reversed())
        out[k] = f
    return out


def _unmirror(items: dict, iw: float) -> dict:
    m = lambda d: {**d, "x_mm": iw - d["x_mm"], "rot_deg": -d["rot_deg"]}  # noqa: E731
    bx0, by0, bx1, by1 = items["battery"]
    return {**items, "switches": [m(s) for s in items["switches"]], "diodes": [m(d) for d in items["diodes"]],
            "xiao": {**items["xiao"], "x_mm": iw - items["xiao"]["x_mm"], "rot_deg": 0.0},
            "battery": (iw - bx1, by0, iw - bx0, by1),
            "bat_pads": [{**p, "x_mm": iw - p["x_mm"]} for p in items["bat_pads"]]}


def polygon_points(face: Face, step: float = 0.5) -> list[tuple[float, float]]:
    """外の輪郭を、ほぼ step mm ごとの点の列にする（KiCad の外形線や図に使う）。"""
    w = face.outer_wire()
    n = max(int(w.length / step), 8)
    pts = [w.position_at(i / n) for i in range(n)]
    return [(round(p.X, 4), round(p.Y, 4)) for p in pts]


def main() -> None:
    from layout import generate
    from matrix import assign
    from netlist import board_items
    from parts import load_parts

    parts = load_parts(Path(sys.argv[1]))
    left = assign(generate(json.loads(Path(sys.argv[2]).read_text()), parts, "left"))
    out = {}
    for side in ("left", "right"):
        shp = contour(board_items(side, left, parts), parts, side)
        out[side] = {k: polygon_points(v) for k, v in shp.items()}
        print(f"contour {side}: outer {shp['outer'].area / 100:.1f} cm², pcb {shp['pcb'].area / 100:.1f} cm²")
    Path(sys.argv[3]).write_text(json.dumps(out))


if __name__ == "__main__":
    main()
