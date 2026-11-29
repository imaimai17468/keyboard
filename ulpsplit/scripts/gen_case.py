#!/usr/bin/env python3
"""左右のケース（上面カバー ＋ 底板）を作る。2026-11-29 に、使う人と決めた構造（案 A）。

- 上面カバー（樹脂の 3D 造形、JLC3DP）: 壁と上面が一体。上面にはキーごとの開口と XIAO の窓を設け、
  キーの間と電池の上を覆う。壁の内側の縁の出っ張り（LIP）で基板の縁を上から押さえる
- 底板（FR-4 0.8 mm、JLCPCB で銅の無い基板として作る）: 外形は上面カバーの外周と同じ（iPad 側の広い縁の下まで）。
  ネジ穴と鉄片の窓以外は閉じ、基板と電池の裏を覆う
- 基板は底板の上の絶縁フォーム（0.5 mm）に載り、上面カバーの縁の出っ張りと、手前のネジの柱で押さえられる
- ネジ（M2 タッピング）は底板の下から上面カバーへ。奥の厚い壁に 2 本、手前は部品を避けた所に 1〜2 本（contour.screw_positions）。
  手前のネジは基板の穴も通る
- 電池は基板の切り欠きから底板の上に直接置く。上面は電池の上にふくらみの分（BAT_SWELL）を空ける
- USB-C は奥の壁（合わせ目の側）。上が開いた切り欠き
- 合わせ目: 左の奥の面に凸（TONGUE）、右に凹（凸 ＋ すき間 JOINT_CLEAR）。凸凹と磁石の位置は左手側で決め、右は鏡写し。
  持ち歩くときは左右を 90° 回して奥の辺どうしを合わせる（右から見ると左を 180° 回した向き）
- iPad 側の固定: 片方の長辺にある画面側の磁石に、鉄片を吸着させる。鉄片は底板の窓に入れてカバーの下面に貼り、
  下面を底板の下面にそろえる（画面に最も近い所に置く）。磁石ではなく鉄にするのは、iPad の磁石と極の向きを
  合わせる必要がなく、カバーの開閉を検知するセンサーを磁石で反応させないため

座標は ulpsplit/scripts/netlist.py と同じ（上から見て x 右、y 手前、z 上、mm。z = 0 が底板の下面）。
書き出すときだけ physical() で y を反転して、実物の向き（右手系）にする（そのままだと鏡像）。

usage: .venv/bin/python ulpsplit/scripts/gen_case.py ulpsplit/data/parts.json ulpsplit/data/layout_params.json ulpsplit/build/case
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

from build123d import Box, Circle, Cylinder, Kind, Plane, Pos, RectangleRounded, Rot, export_step, export_stl, extrude, mirror, \
    offset

sys.path.insert(0, str(Path(__file__).resolve().parent))
from outline import JOINT_DEPTH_MM, inner_area  # noqa: E402

PCB_FIT_ALLOWANCE = 0.2  # 樹脂カバー側を片側 0.2 mm 広げ、基板外形には手を加えない
BAT_SWELL = 0.3  # 電池のふくらみに空ける分
DECK_T = 1.0  # 上面の厚さ
LIP_W = 0.8  # 縁の出っ張りが基板の縁にかかる幅
LIP_H = 0.5
USB_HOLE = (13.6, 7.6)  # 幅（x）× 高さ（z）。AGENTS.md の 13 × 7 mm 以上に、XIAO の半田付けの位置のずれを足す
USB_H = 3.2
USB_RELIEF_MM = 1.6  # 壁の内面から奥へ削り込み、プラグの樹脂部を通す
TONGUE = (8.0, 33.0, JOINT_DEPTH_MM, 2.0)  # 1 つ目の凸の x の範囲（空洞の左端から）、出っ張り、高さ
TONGUE_2 = (40.0, 65.0)  # 2 つ目の凸
MAGNET_POCKET_CLEAR = 0.3
PILOT_D = 1.6  # M2 タッピングネジの下穴
PLATE_HOLE_D = 2.2

# Apple iPad mini 6 寸法図 PDF p.5。縦向きの左下からの X・Y と、鉄片用ポケットの長さ。
# https://developer.apple.com/download/files/accessories/dimensional-drawings/ipad-mini-6th-generation.pdf
IPAD_FRONT_MAGNETS = {"left": (130.52, 56.09, 12.0), "right": (130.80, 133.45, 5.0)}
IPAD_EDGE_END_Y = 61.0  # 側縁の直線部分が親指側の斜辺につながる位置
IPAD_WINDOW_W = 3.6  # 底板の鉄片の窓の幅。鉄片は片側 0.2 mm 小さく（3.2 mm 幅、長さは窓 − 0.4 mm、厚さ 0.8 mm）


def zlevels(parts: dict) -> dict:
    plate_t = parts["case"]["floor_t"]
    pcb_z0 = plate_t + parts["pcb"]["underside_clear"]
    pcb_top = pcb_z0 + parts["pcb"]["t"]
    deck_bot = max(plate_t + parts["battery"]["t"] + BAT_SWELL, pcb_top + LIP_H + 0.5)
    return {"plate_t": plate_t, "pcb_z0": pcb_z0, "pcb_top": pcb_top, "deck_bot": deck_bot, "deck_top": deck_bot + DECK_T}


def joint_layout(parts: dict, left_items: dict) -> dict:
    """左手側の座標で、合わせ目の凸・磁石の位置（右はこの鏡写し）。"""
    from contour import contour

    cb = contour(left_items, parts, "left")["cavity"].bounding_box()
    x0 = cb.min.X
    ux = left_items["xiao"]["x_mm"]
    mags = [x0 + (TONGUE[1] + TONGUE_2[0]) / 2]
    m2 = x0 + TONGUE_2[1] + 7.0
    if abs(m2 - ux) > USB_HOLE[0] / 2 + 3:
        mags.append(m2)
    return {"tongues": [(x0 + TONGUE[0], x0 + TONGUE[1]), (x0 + TONGUE_2[0], x0 + TONGUE_2[1])], "magnets": mags}


def _left_items(side: str, items: dict, parts: dict) -> dict:
    from contour import _unmirror

    return items if side == "left" else _unmirror(items, inner_area(parts, "rotated")[0])


def _mirror_x(shape, parts: dict):
    return mirror(shape, Plane.YZ.offset(inner_area(parts, "rotated")[0] / 2))


def _shell_left(side: str, parts: dict, li: dict):
    from contour import BOSS_D, contour, screw_positions

    z = zlevels(parts)
    wall = parts["case"]["wall_t"]
    shp = contour(li, parts, "left")
    cavity = offset(shp["cavity"], PCB_FIT_ALLOWANCE, kind=Kind.ARC)
    outer = _cover_outer(parts, shp)
    h = z["deck_top"] - z["plate_t"]
    shell = Pos(0, 0, z["plate_t"]) * extrude(outer, h)
    shell = shell - Pos(0, 0, z["plate_t"] - 1) * extrude(cavity, z["deck_bot"] - z["plate_t"] + 1)
    # 上面の開口（空洞の中だけを切る）
    shell = shell - Pos(0, 0, z["deck_bot"] - 1) * extrude(shp["opening"] & cavity, DECK_T + 2)
    # 縁の出っ張り: 空洞の内周から LIP_W + すき間の幅、基板の上面から LIP_H。電池と電池の線のパッドのまわりは切る
    c = parts["case"]["joint_clear"]
    ring = cavity - offset(shp["cavity"], -(c + LIP_W), kind=Kind.ARC)
    lip = Pos(0, 0, z["pcb_top"]) * extrude(ring, LIP_H)
    bx0, by0, bx1, by1 = li["battery"]
    lip = lip - Pos((bx0 + bx1) / 2, (by0 + by1) / 2, 0) * Box(bx1 - bx0 + 1.0, by1 - by0 + 1.0, 20)
    for p in li["bat_pads"]:
        lip = lip - Pos(p["x_mm"], p["y_mm"], 0) * Box(4.0, 4.0, 20)
    shell = shell + lip
    # ネジ: 手前は上面から下がる柱（基板の上面まで）、奥は厚い壁。どちらも下穴
    for sx, sy in screw_positions(li, parts, shp):
        if sy > 0:
            shell = shell + Pos(sx, sy, (z["pcb_top"] + z["deck_bot"]) / 2 + 0.01) * Cylinder(BOSS_D / 2, z["deck_bot"] - z["pcb_top"] + 0.02)
        top = z["deck_top"] - 0.5
        shell = shell - Pos(sx, sy, (z["plate_t"] - 1 + top) / 2) * Cylinder(PILOT_D / 2, top - z["plate_t"] + 1)
    # USB-C（奥の壁、上が開いた切り欠き）
    x = li["xiao"]
    zc = z["pcb_top"] + parts["xiao"]["h_total"] - USB_H / 2
    back_t = wall + JOINT_DEPTH_MM + c
    z_lo = zc - USB_HOLE[1] / 2
    y_out, y_in = -back_t - 1.0, USB_RELIEF_MM
    z_hi = z["deck_top"] + 1.0
    plug_relief = Pos(x["x_mm"], (y_out + y_in) / 2, (z_lo + z_hi) / 2) * Box(
        USB_HOLE[0], y_in - y_out, z_hi - z_lo,
    )
    shell = shell - plug_relief
    # 左右を引き付ける磁石の穴（奥の面）
    md = parts["magnet"]["d"] + MAGNET_POCKET_CLEAR
    mt = parts["magnet"]["t"] + 0.2
    zm = (z["plate_t"] + z["deck_top"]) / 2
    for mx in joint_layout(parts, li)["magnets"]:
        shell = shell - Pos(mx, -back_t + mt / 2 - 0.01, zm) * (Rot(90, 0, 0) * Cylinder(md / 2, mt + 0.02))
    return shell


def _cover_outer(parts: dict, shp: dict):
    from contour import _hull, face_from_points, outer_with_back

    bb = shp["outer"].bounding_box()
    center = (bb.min.X + bb.max.X) / 2
    magnet_x = max(location[0] for location in IPAD_FRONT_MAGNETS.values())
    edge = center + magnet_x - parts["ipad"]["w"] / 2 + IPAD_WINDOW_W / 2 + 0.9
    profile_edge = edge - parts["case"]["wall_t"]
    points = [(v.X, v.Y) for v in shp["profile"].vertices()]
    profile = face_from_points(_hull(points + [(profile_edge, 0.0), (profile_edge, IPAD_EDGE_END_Y)]))
    return outer_with_back(profile, parts)


def _ipad_window(side: str, parts: dict, core_outline):
    # 合体時はケースの奥辺が iPad の長手方向の中央に来る。右カバーの形は後で x 方向に反転する。
    bb = core_outline.bounding_box()
    magnet_x, magnet_y, length = IPAD_FRONT_MAGNETS[side]
    x = (bb.min.X + bb.max.X) / 2 + magnet_x - parts["ipad"]["w"] / 2
    joint_wall = parts["case"]["wall_t"] + JOINT_DEPTH_MM + parts["case"]["joint_clear"]
    y = abs(magnet_y - parts["ipad"]["h"] / 2) - joint_wall
    return Pos(x, y) * RectangleRounded(IPAD_WINDOW_W, length, 0.45)


def _in_side(side: str, parts: dict, face):
    return face if side == "left" else _mirror_x(face, parts)


def cover_outline(side: str, parts: dict, items: dict):
    """上面カバーの外周（合わせ目の凸を除く）。底板の外形もこれ。"""
    from contour import contour

    li = _left_items(side, items, parts)
    return _in_side(side, parts, _cover_outer(parts, contour(li, parts, "left")))


def ipad_windows(side: str, parts: dict, items: dict):
    """底板の鉄片の窓（side の座標）。"""
    from contour import contour

    li = _left_items(side, items, parts)
    return _in_side(side, parts, _ipad_window(side, parts, contour(li, parts, "left")["outer"]))


def make_case(side: str, parts: dict, items: dict):
    """上面カバー（side の座標）。"""
    z = zlevels(parts)
    li = _left_items(side, items, parts)
    shell = _shell_left(side, parts, li)
    if side == "right":
        shell = _mirror_x(shell, parts)
    cl = parts["case"]["joint_clear"]
    joint_y = -(parts["case"]["wall_t"] + JOINT_DEPTH_MM + cl)
    zm = (z["plate_t"] + z["deck_top"]) / 2
    depth, th = TONGUE[2], TONGUE[3]
    iw = inner_area(parts, "rotated")[0]
    for a, b in joint_layout(parts, li)["tongues"]:
        if side == "left":
            shell = shell + Pos((a + b) / 2, joint_y - depth / 2, zm) * Box(b - a, depth + 0.02, th)
        else:
            a, b = iw - b, iw - a
            shell = shell - Pos((a + b) / 2, joint_y + (depth + cl) / 2 - 0.01, zm) * Box(b - a + 2 * cl, depth + cl + 0.02, th + 2 * cl)
    return shell


def plate_face(side: str, parts: dict, items: dict):
    """上面カバーの外周と同じ外形の底板。開口はネジ穴と鉄片の窓だけ。"""
    from contour import contour, screw_positions

    shp = contour(items, parts, side)
    face = cover_outline(side, parts, items) - ipad_windows(side, parts, items)
    for sx, sy in screw_positions(items, parts, shp):
        face = face - Pos(sx, sy) * Circle(PLATE_HOLE_D / 2)
    return face


def make_plate(side: str, parts: dict, items: dict):
    z = zlevels(parts)
    p = extrude(plate_face(side, parts, items), z["plate_t"])
    if p.bounding_box().min.Z < -1e-6:  # 鏡写しで面の向きが逆になったとき
        p = Pos(0, 0, z["plate_t"]) * p
    return p


def physical(shape):
    """配列・基板の座標（上から見て y が手前、KiCad と同じ）で作った形を、実物の向き（Z が上の右手系、
    y は奥が正）にする。そのままの座標で Z を上にすると鏡像になるので、書き出す前に y を反転する。"""
    return mirror(shape, Plane.XZ)


def _wire_points(wire):
    """短い線や角を落とさないよう各辺の端から点を取る。"""
    points = []
    for edge in wire.order_edges():
        steps = max(1, int(edge.length / 0.3) + 1)
        for i in range(steps):
            pt = edge.position_at(i / steps)
            points.append([round(pt.X, 5), round(pt.Y, 5)])
    return points


def main() -> None:
    from contour import contour, screw_positions
    from layout import generate
    from matrix import assign
    from netlist import board_items
    from parts import load_parts

    parts = load_parts(Path(sys.argv[1]))
    left = assign(generate(json.loads(Path(sys.argv[2]).read_text()), parts, "left"))
    out = Path(sys.argv[3])
    out.mkdir(parents=True, exist_ok=True)
    plate_layout = {}
    for side in ("left", "right"):
        items = board_items(side, left, parts)
        face = plate_face(side, parts, items).faces()[0]
        plate_layout[side] = {
            "thickness": zlevels(parts)["plate_t"],
            "outline": _wire_points(face.outer_wire()),
            "windows": [_wire_points(w.outer_wire()) for w in ipad_windows(side, parts, items).faces()],
            "screws": screw_positions(items, parts, contour(items, parts, side)),
        }
        for name, shape in ((f"case_{side}", make_case(side, parts, items)), (f"plate_{side}", make_plate(side, parts, items))):
            assert len(shape.solids()) == 1, f"{name}: {len(shape.solids())} solids"
            ph = physical(shape)
            export_step(ph, str(out / f"{name}.step"))
            export_stl(ph, str(out / f"{name}.stl"))
            bb = shape.bounding_box()
            print(f"{name}: {bb.size.X:.2f} × {bb.size.Y:.2f} × {bb.size.Z:.2f} mm, {shape.volume / 1000:.1f} cm³")
    (out / "plate_layout.json").write_text(json.dumps(plate_layout))


if __name__ == "__main__":
    main()
