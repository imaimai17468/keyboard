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

from build123d import Box, Circle, Cone, Cylinder, Kind, Plane, Pos, RectangleRounded, Rot, Vector, export_step, export_stl, extrude, \
    mirror, offset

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
# M2 のインサート（真鍮、外径 3 × 長さ 3 mm、macjis の残り）。カバーの柱の φ3.2 の穴に 5 分硬化エポキシで接着する。
# 樹脂（SLA）は熱で溶けないので熱圧入はしない。穴は contour.INSERT_HOLE_D（φ3.2）。ネジは M2 × 4 の低頭皿小ねじ（MISUMI 0 番 1 種、頭 φ3.0 × 0.6）
INSERT_D = 3.0
INSERT_L = 3.0
INSERT_Z0 = 1.0  # インサートの下の端（底板の下面から）。底板の上面から 0.2 mm 上
INSERT_TOP_SKIN = 0.5  # 穴の上に残す上面の厚さ
TIP_RELIEF_D = 2.2  # インサートの上の段より奥の、ネジの先の逃げ。段（幅 0.5）でインサートが止まる
INSERT_CHAMFER = 0.3  # 穴の入口の面取り（インサートを入れやすく）
SCREW_L = 4.0
PLATE_HOLE_D = 2.2
# ネジの頭を底板の中に沈める（底板より下に何も出さない）。M2 低頭皿ねじ（0 番、頭 φ3.0 × 高さ 0.6 mm、
# MISUMI）。JLCPCB の 90° 皿穴は、残りの厚さを 0.2 mm より多く残す決まり
SCREW_HEAD_D = 3.0
SCREW_HEAD_H = 0.6
CSK_D = 3.3  # 皿穴の入口の径。頭 ＋ 片側 0.15
CSK_DEPTH = (CSK_D - PLATE_HOLE_D) / 2  # 90° なので 0.55 mm。残り 0.25 mm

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
    from contour import BOSS_D, INSERT_HOLE_D, contour, screw_positions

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
    # ネジの柱とインサートの穴。柱は外側の壁と一体で、底板から上面まで。外周からはみ出す分は削る
    top = z["deck_top"] - INSERT_TOP_SKIN
    for sx, sy in screw_positions(li, parts, shp):
        boss = Pos(sx, sy, (z["plate_t"] + z["deck_bot"]) / 2 + 0.01) * Cylinder(BOSS_D / 2, z["deck_bot"] - z["plate_t"] + 0.02)
        shell = shell + (boss & Pos(0, 0, z["plate_t"]) * extrude(outer, h))
        # インサートの穴は筒の形: 奥まで押し込むと段で止まり、高さが INSERT_Z0〜INSERT_Z0 + INSERT_L にそろう
        stop = INSERT_Z0 + INSERT_L
        shell = shell - Pos(sx, sy, (z["plate_t"] - 1 + stop) / 2) * Cylinder(INSERT_HOLE_D / 2, stop - z["plate_t"] + 1)
        shell = shell - Pos(sx, sy, (stop - 0.01 + top) / 2) * Cylinder(TIP_RELIEF_D / 2, top - stop + 0.01)
        shell = shell - Pos(sx, sy, z["plate_t"] + INSERT_CHAMFER / 2 - 0.005) * Cone(
            INSERT_HOLE_D / 2 + INSERT_CHAMFER, INSERT_HOLE_D / 2, INSERT_CHAMFER + 0.01)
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


FOOT_D = 8.0  # ゴム足（粘着付きシリコンゴム 1 mm を φ8 に抜く）。底板の下面に貼る
FOOT_T = 1.0  # 市販の 2 mm のゴム足に替えるときはここを変える
FOOT_EDGE = 1.5  # 足の縁から底板の外周まで
FOOT_SCREW_GAP = 7.0  # 足の中心からネジの中心まで（足の半径 4 ＋ 皿穴の半径 1.65 ＋ 余裕）
FOOT_LONG_EDGE = 90.0  # これより長い辺は、中ほどにも足を置く


def foot_positions(side: str, parts: dict, items: dict) -> list[tuple[float, float]]:
    """ゴム足の中心（side の座標）。外形の角の内側に置き、ネジの頭と鉄片の窓を避けて辺に沿ってずらす。
    長い辺は中ほどにも置く。左手側で決めて、右は鏡写し。"""
    import numpy as np

    from contour import contour, screw_positions

    li = _left_items(side, items, parts)
    shp = contour(li, parts, "left")
    outline = _cover_outer(parts, shp)
    poly = np.array([(p.X, p.Y) for p in outline.outer_wire().positions([i / 400 for i in range(400)])])
    hull = np.array(_hull_points(poly))
    # 短い辺（丸めた角）を 1 つの角にまとめる
    keep = [hull[0]]
    for p in hull[1:]:
        if np.linalg.norm(p - keep[-1]) > 4:
            keep.append(p)
    if np.linalg.norm(keep[0] - keep[-1]) <= 4:
        keep.pop()
    hull = np.array(keep)
    inset = FOOT_D / 2 + FOOT_EDGE
    screws = [np.array(p) for p in screw_positions(li, parts, shp)]
    wb = _ipad_window("left", parts, shp["outer"]).bounding_box()

    def cross(a, b):
        return a[0] * b[1] - a[1] * b[0]

    def inside(q):
        n, c = len(poly), False
        for k in range(n):
            a, b = poly[k], poly[(k + 1) % n]
            if (a[1] > q[1]) != (b[1] > q[1]) and q[0] < a[0] + (q[1] - a[1]) * (b[0] - a[0]) / (b[1] - a[1]):
                c = not c
        return c

    def edge_dist(q):
        d = np.inf
        for k in range(len(poly)):
            a, b = poly[k], poly[(k + 1) % len(poly)]
            t = np.clip(np.dot(q - a, b - a) / max(np.dot(b - a, b - a), 1e-12), 0, 1)
            d = min(d, np.linalg.norm(q - (a + t * (b - a))))
        return d

    def ok(q):
        if not inside(q) or edge_dist(q) < inset - 1e-6:
            return False
        if any(np.linalg.norm(q - p) < FOOT_SCREW_GAP for p in screws):
            return False
        r = FOOT_D / 2 + 0.5
        return not (wb.min.X - r < q[0] < wb.max.X + r and wb.min.Y - r < q[1] < wb.max.Y + r)

    def place(q0, dirs):
        for d in np.arange(0, 30, 0.5):
            for v in dirs:
                if ok(q0 + d * v):
                    return q0 + d * v
        return None

    feet = []
    n = len(hull)
    for k in range(n):
        a, b, c = hull[k - 1], hull[k], hull[(k + 1) % n]
        u, w = (a - b) / np.linalg.norm(a - b), (c - b) / np.linalg.norm(c - b)
        if abs(cross(u, w)) < 0.05:  # ほぼまっすぐな所（3° 未満）は角ではない
            continue
        bis = (u + w) / np.linalg.norm(u + w)
        q = place(b + bis * inset / max(abs(cross(u, bis)), 0.3), (u, w))
        if q is not None:
            feet.append(q)
    for k in range(n):
        a, c = hull[k], hull[(k + 1) % n]
        e = c - a
        if np.linalg.norm(e) > FOOT_LONG_EDGE:
            t = e / np.linalg.norm(e)
            nrm = np.array([-t[1], t[0]])
            m = (a + c) / 2
            if not inside(m + nrm):
                nrm = -nrm
            q = place(m + nrm * inset, (t, -t))
            if q is not None:
                feet.append(q)
    merged = []  # 丸めた角で近くに 2 つできたものは 1 つにする
    for q in feet:
        if all(np.linalg.norm(q - m) > FOOT_D + 2 for m in merged):
            merged.append(q)
    out = [(round(float(x), 3), round(float(y), 3)) for x, y in merged]
    if side == "right":
        iw = inner_area(parts, "rotated")[0]
        out = [(round(iw - x, 3), y) for x, y in out]
    return out


def _hull_points(pts):
    pts = sorted(set(map(tuple, pts)))
    if len(pts) <= 2:
        return pts

    def half(seq):
        h = []
        for p in seq:
            while len(h) >= 2 and (h[-1][0] - h[-2][0]) * (p[1] - h[-2][1]) - (h[-1][1] - h[-2][1]) * (p[0] - h[-2][0]) <= 0:
                h.pop()
            h.append(p)
        return h

    lower, upper = half(pts), half(reversed(pts))
    return lower[:-1] + upper[:-1]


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
    from contour import contour, screw_positions

    p = extrude(plate_face(side, parts, items), z["plate_t"])
    if p.bounding_box().min.Z < -1e-6:  # 鏡写しで面の向きが逆になったとき
        p = Pos(0, 0, z["plate_t"]) * p
    for sx, sy in screw_positions(items, parts, contour(items, parts, side)):
        p = p - Pos(sx, sy, CSK_DEPTH / 2) * Cone(CSK_D / 2, PLATE_HOLE_D / 2, CSK_DEPTH)
        p = p - Pos(sx, sy, -0.5) * Cylinder(CSK_D / 2, 1.0)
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
            "feet": [[x, y, FOOT_D] for x, y in foot_positions(side, parts, items)],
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
