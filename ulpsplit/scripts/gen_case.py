#!/usr/bin/env python3
"""左右のケース（樹脂の 3D 造形、JLC3DP）を作る。

座標は ulpsplit/scripts/netlist.py と同じ（ケースの内側の左奥の角が原点、x 右、y 手前、z 上、mm）。
書き出すときだけ physical() で y を反転して、実物の向き（右手系）にする（そのままだと鏡像）。
z = 0 がケースの底面。外形は iPad mini の半分（向きは rotated）: 幅 = 短い辺、奥行き = 長い辺 / 2。
- 外形・空洞はキーの形に沿う（ulpsplit/scripts/contour.py）。奥の辺だけはまっすぐで、左右の合わせ目
- 奥の壁の厚さ = 壁 + 凸の出っ張り + すき間（outline.py の inner_area と同じ）
- 底は肉抜きの窓を開け、柱を通るリブと横のリブを残す（floor_windows）
- 基板は内周の段（幅 LEDGE_W）と、キーの間の柱（φ2）に載せ、薄い両面テープ（TAPE_T）で留める。ネジは使わない
- 電池の所は段を切り、電池は底に直接置く
- 壁は低く（基板の上 WALL_ABOVE_PCB まで）、キーキャップを囲まない。持ち歩くときはキーを外に向け、底を画面に当てる
- USB-C の穴（USB_HOLE）は XIAO の口の前の壁を、上が開いた切り欠きにする。口の先は壁の内側の面
- 合わせ目: 左の奥の面に凸（TONGUE）、右の奥の面に凹（凸 ＋ すき間 JOINT_CLEAR）。持ち歩くときは右を 180° 回して
  奥の辺どうしを合わせる。凸凹の間に、左右を引き付ける磁石の穴（MAGNET_X）。左右で極を逆にして入れる

usage: .venv/bin/python ulpsplit/scripts/gen_case.py ulpsplit/data/parts.json ulpsplit/data/layout_params.json ulpsplit/build/case
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

from build123d import Axis, Box, Cylinder, Pos, Rot, export_step, export_stl, fillet

sys.path.insert(0, str(Path(__file__).resolve().parent))
from outline import JOINT_DEPTH_MM, inner_area  # noqa: E402
from stackup import stackup  # noqa: E402

FLOOR_T = 1.0  # parts.json の case.floor_t と同じ（テストで使うので定数にも置く）
JOINT_CLEAR = 0.4  # case.joint_clear と同じ
TAPE_T = 0.1  # 基板を留める両面テープの厚さ
LEDGE_W = 0.8
LEDGE_TOP = FLOOR_T + 0.5 - TAPE_T  # 底 ＋ 裏のはんだのすき間（pcb.underside_clear）− テープ
POST_D = 2.0
POST_CLEAR = 0.8  # 柱とスイッチの銅箔の距離
USB_HOLE = (13.6, 7.6)  # 幅（y）× 高さ（z）。AGENTS.md の 13 × 7 mm 以上に、XIAO の半田付けの位置のずれ（±0.3）を足す
USB_H = 3.2  # USB-C の口の高さ（XIAO の h_total の上端から下へ半分が口の中心）
TONGUE = (20.0, 50.0, JOINT_DEPTH_MM, 2.0)  # 凸の x の範囲（左端から。右端からも同じ）、出っ張り、高さ
MAGNET_POCKET_CLEAR = 0.3
BACK_R = 1.0


WALL_ABOVE_PCB = 2.0  # 壁の上端は基板の上 2 mm まで。キーキャップとスイッチの上半分は壁より上に出る


def case_height(parts: dict) -> float:
    """ケースの壁の上端の高さ（底面から）。本体の厚さ（キーキャップの天面まで）は stackup の total。"""
    return LEDGE_TOP + TAPE_T + parts["pcb"]["t"] + WALL_ABOVE_PCB


def _magnet_x(iw: float) -> tuple[float, float]:
    return (iw / 2 - 12.0, iw / 2 + 12.0)


MAGNET_X = _magnet_x(134.75 - 2 * 1.2)  # テスト用（parts.json の値での位置）


def _rounded_box(x0: float, y0: float, x1: float, y1: float, z0: float, z1: float, r_front: float, r_back: float):
    b = Pos((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2) * Box(x1 - x0, y1 - y0, z1 - z0)
    verts = b.edges().filter_by(Axis.Z)
    front = [e for e in verts if e.center().Y > (y0 + y1) / 2]
    back = [e for e in verts if e.center().Y <= (y0 + y1) / 2]
    b = fillet(front, r_front)
    if r_back > 0:
        b = fillet([e for e in b.edges().filter_by(Axis.Z) if e.center().Y <= (y0 + y1) / 2], r_back)
    return b


def post_positions(items: dict, parts: dict) -> list[tuple[float, float]]:
    """主のキーの 2 × 2 の組の真ん中に柱を立てる。スイッチの銅箔と電池から離れた所だけ。"""
    from netlist import SW_FP_D, SW_FP_W, poly_gap, rect_poly

    sw = items["switches"]
    out = []
    for c in range(4):
        for r in range(2):
            ks = [sw[(c + dc) * 3 + (r + dr)] for dc in (0, 1) for dr in (0, 1)]
            x = sum(k["x_mm"] for k in ks) / 4
            y = sum(k["y_mm"] for k in ks) / 4
            post = rect_poly(x, y, POST_D, POST_D, 0.0)
            if any(poly_gap(post, rect_poly(s["x_mm"], s["y_mm"], SW_FP_W, SW_FP_D, s["rot_deg"])) < POST_CLEAR
                   for s in sw):
                continue
            bx0, by0, bx1, by1 = items["battery"]
            if bx0 - 1 < x < bx1 + 1 and by0 - 1 < y < by1 + 1:
                continue
            out.append((x, y))
    return out


WINDOW_MARGIN = 1.5  # 窓と段・柱・電池の間に残す底の幅
RIB_W = 1.6  # 柱を通る縦のリブと、横のリブの幅
RIB_PITCH_Y = 22.0  # 横のリブの間隔


def floor_windows(items: dict, parts: dict, side: str):
    """底に開ける窓（肉抜き）の面。段の内側から WINDOW_MARGIN 離し、電池の下と柱のまわりは残す。
    柱は縦のリブ（柱の x を通る）で前後の枠につながり、横のリブで縦のリブどうしをつなぐ。"""
    from build123d import Circle, Kind, Rectangle, offset

    from contour import contour

    cav = contour(items, parts, side)["cavity"]
    region = offset(cav, -(LEDGE_W + WINDOW_MARGIN), kind=Kind.ARC)
    bx0, by0, bx1, by1 = items["battery"]
    m = WINDOW_MARGIN
    keep = [Pos((bx0 + bx1) / 2, (by0 + by1) / 2) * Rectangle(bx1 - bx0 + 2 * m, by1 - by0 + 2 * m)]
    bb = cav.bounding_box()
    for x, y in post_positions(items, parts):
        keep.append(Pos(x, y) * Circle(POST_D / 2 + m))
        keep.append(Pos(x, (bb.min.Y + bb.max.Y) / 2) * Rectangle(RIB_W, bb.size.Y + 10))
    y = bb.min.Y + RIB_PITCH_Y
    while y < bb.max.Y:
        keep.append(Pos((bb.min.X + bb.max.X) / 2, y) * Rectangle(bb.size.X + 10, RIB_W))
        y += RIB_PITCH_Y
    w = region
    for k in keep:
        w = w - k
    return w


def make_case(side: str, parts: dict, items: dict):
    from build123d import Kind, extrude, offset

    from contour import contour

    iw, id_ = inner_area(parts, "rotated")
    wall = parts["case"]["wall_t"]
    h = case_height(parts)
    joint_y = -(wall + JOINT_DEPTH_MM + JOINT_CLEAR)  # 奥の外の面
    shp = contour(items, parts, side)

    case = extrude(shp["outer"], h)
    case = case - Pos(0, 0, FLOOR_T) * extrude(shp["cavity"], h)
    # 段（空洞の内周、幅 LEDGE_W）。電池の所は切る
    ring = shp["cavity"] - offset(shp["cavity"], -LEDGE_W, kind=Kind.ARC)
    ledge = Pos(0, 0, FLOOR_T - 0.01) * extrude(ring, LEDGE_TOP - FLOOR_T + 0.01)
    bx0, by0, bx1, by1 = items["battery"]
    m = 0.5
    ledge = ledge - Pos((bx0 + bx1) / 2, (by0 + by1) / 2, 0) * Box(bx1 - bx0 + 2 * m + 2 * LEDGE_W, by1 - by0 + 2 * m, 20)
    case = case + ledge
    for x, y in post_positions(items, parts):
        case = case + Pos(x, y, (FLOOR_T + LEDGE_TOP) / 2) * Cylinder(POST_D / 2, LEDGE_TOP - FLOOR_T + 0.02)
    # 底の肉抜き
    case = case - Pos(0, 0, -0.1) * extrude(floor_windows(items, parts, side), FLOOR_T + 0.2)

    # USB-C の穴
    x = items["xiao"]
    zc = FLOOR_T + parts["pcb"]["underside_clear"] + parts["pcb"]["t"] + parts["xiao"]["h_total"] - USB_H / 2
    xw = iw + wall / 2 if side == "left" else -wall / 2
    # 壁が口より低いので、上が開いた切り欠きにする（穴の上端より上は全部切る）
    case = case - Pos(xw, x["y_mm"], (zc - USB_HOLE[1] / 2 + h + 1) / 2) * Box(wall + 2.0, USB_HOLE[0], h + 1 - (zc - USB_HOLE[1] / 2))

    # 合わせ目の凸凹（左が凸、右が凹）と磁石の穴
    t0, t1, depth, th = TONGUE
    for a, b in ((t0, t1), (iw - t1, iw - t0)):
        if side == "left":
            case = case + Pos((a + b) / 2, joint_y - depth / 2, h / 2) * Box(b - a, depth + 0.02, th)
        else:
            c = JOINT_CLEAR
            case = case - Pos((a + b) / 2, joint_y + (depth + c) / 2 - 0.01, h / 2) * Box(b - a + 2 * c, depth + c + 0.02, th + 2 * c)
    md = parts["magnet"]["d"] + MAGNET_POCKET_CLEAR
    mt = parts["magnet"]["t"] + 0.2
    for mx in _magnet_x(iw):
        case = case - Pos(mx, joint_y + mt / 2 - 0.01, h / 2) * (Rot(90, 0, 0) * Cylinder(md / 2, mt + 0.02))
    return case


def physical(shape):
    """配列・基板の座標（上から見て y が手前、KiCad と同じ）で作った形を、実物の向き（Z が上の右手系、
    y は奥が正）にする。そのままの座標で Z を上にすると鏡像になるので、書き出す前に y を反転する。"""
    from build123d import Plane, mirror

    return mirror(shape, Plane.XZ)


def main() -> None:
    from layout import generate
    from matrix import assign
    from netlist import board_items
    from parts import load_parts

    parts = load_parts(Path(sys.argv[1]))
    left = assign(generate(json.loads(Path(sys.argv[2]).read_text()), parts, "left"))
    out = Path(sys.argv[3])
    out.mkdir(parents=True, exist_ok=True)
    for side in ("left", "right"):
        c = physical(make_case(side, parts, board_items(side, left, parts)))
        assert len(c.solids()) == 1, f"{side}: {len(c.solids())} solids"
        export_step(c, str(out / f"case_{side}.step"))
        export_stl(c, str(out / f"case_{side}.stl"))
        bb = c.bounding_box()
        print(f"case {side}: {bb.size.X:.2f} × {bb.size.Y:.2f} × {bb.size.Z:.2f} mm, {c.volume / 1000:.1f} cm³")


if __name__ == "__main__":
    main()
