#!/usr/bin/env python3
"""左右のケース（トップケース ＋ ボトムプレート）を作る。2026-11-29 に、使う人と決めた構造（案 A）。

- トップケース（PETG、自分の Bambu Lab P2S で FDM 印刷。2026-11-30 に JLC3DP の樹脂から変更）: 壁と上面が一体。上面にはキーごとの開口と XIAO の窓を設け、
  キーの間と電池の上を覆う。壁の内側の縁の出っ張り（LIP）で基板の縁を上から押さえる
- ボトムプレート（PETG 0.8 mm、自分の P2S で FDM 印刷。2026-12-19 に JLCPCB の FR-4 から変更）: 外形はトップケースの外周と同じ
  （iPad 側の広い縁の下まで）。ネジ穴とゴム足・重ねる磁石の窓以外は閉じ、基板と電池の裏を覆う。上面に高さ 0.5 mm の
  柱（FLOOR_POST）を一体で刷り、基板をその上に載せる（2026-12-19 にクッション材をやめた。0.5 mm のシートが
  遊舎工房・ふもっふに無く、使う人がボトムプレート側の柱を選んだ）。柱の間の 0.5 mm のすき間に、基板の裏のはんだの盛り上がりを逃がす
- 基板は、ボトムプレートの柱とトップケースの縁の出っ張りではさむ。縁は LIP_PRESS だけ低く作り、ネジを締めると縁がたわんで
  基板を柱に押し付ける（硬い柱は FDM の高さのずれを吸わないため）
- ネジ（M2 タッピング）はボトムプレートの下からトップケースへ。片側 8 本、どれも外側の壁に置く（contour.screw_positions）。
  手前のネジは基板の穴も通る
- 電池は基板の切り欠きからボトムプレートの上に直接置く。上面は電池の上にふくらみの分（BAT_SWELL）を空ける
- USB-C は奥の壁（合わせ目の側）。上も下も開いた切り欠き（下はボトムプレートがふさぐ）
- 合わせ目: 左の奥の面に凸（TONGUE）、右に凹（凸 ＋ すき間 JOINT_CLEAR）。凸凹と磁石の位置は左手側で決め、右は鏡写し。
  持ち歩くときは左右を 90° 回して奥の辺どうしを合わせる（右から見ると左を 180° 回した向き）
- iPad 側の固定: 片方の長辺にある画面側の磁石に、鉄片を吸着させる。鉄片はボトムプレートの窓に入れてトップケースの下面に貼り、
  下面をボトムプレートの下面にそろえる（画面に最も近い所に置く）。磁石ではなく鉄にするのは、iPad の磁石と極の向きを
  合わせる必要がなく、トップケースの開閉を検知するセンサーを磁石で反応させないため

座標は ulpsplit/scripts/netlist.py と同じ（上から見て x 右、y 手前、z 上、mm。z = 0 がボトムプレートの下面）。
書き出すときだけ physical() で y を反転して、実物の向き（右手系）にする（そのままだと鏡像）。

usage: .venv/bin/python ulpsplit/scripts/gen_case.py ulpsplit/data/parts.json ulpsplit/data/layout_params.json ulpsplit/build/case
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

from build123d import Box, Circle, Cone, Cylinder, Kind, Plane, Pos, RectangleRounded, Rot, Vector, export_step, export_stl, extrude, \
    mirror, offset

sys.path.insert(0, str(Path(__file__).resolve().parent))
from outline import JOINT_DEPTH_MM, inner_area  # noqa: E402
from contour import back_wall_t  # noqa: E402

PCB_FIT_ALLOWANCE = 0.2  # トップケース側を片側 0.2 mm 広げ、基板外形には手を加えない
# FDM の丸穴は小さく出来やすい。トップケースに開ける丸穴（インサート、ネジの先の逃げ）だけ直径をこれだけ大きく切る。
# 試し片（case_left_coupon）を印刷して測り、合わせ直す
FDM_HOLE_COMP = 0.2
BAT_SWELL = 0.3  # 電池のふくらみに空ける分
DECK_T = 1.0  # 上面の厚さ
LIP_W = 0.8  # 縁の出っ張りが基板の縁にかかる幅
LIP_H = 0.5
LIP_PRESS = 0.1  # 縁を基板の上面より低くする量。試し片で合わせる
LIP_FILL_W = 4.7  # XIAO の窓の左右の角で、縁の上を天面まで埋める長さ（窓の辺から外へ）
USB_HOLE = (13.6, 7.6)  # 幅（x）× 高さ（z）。AGENTS.md の 13 × 7 mm 以上に、XIAO の半田付けの位置のずれを足す
USB_H = 3.2
USB_RELIEF_MM = 1.6  # 壁の内面から奥へ削り込み、プラグの樹脂部を通す
TONGUE = (8.0, 33.0, JOINT_DEPTH_MM, 2.0)  # 1 つ目の凸の x の範囲（空洞の左端から）、出っ張り、高さ
TONGUE_2 = (48.0, 65.0)  # 2 つ目の凸。2026-12-26 に 40 から 48 へ縮め、空いた所に奥の壁のネジ（contour.BACK_SCREW_X）を入れた
# 横につなぐ磁石の x（空洞の左端から、左手側）。右手側の凹（凸 ＋ joint_clear）、USB の切り欠き、奥の壁のネジを避ける。
# 2026-12-26 に 2 個から 4 個に増やした（使う人が決めた）。凸凹の間（36.5）、凹と USB の間（70、88）、USB の右（112）
SIDE_MAGNET_X = (36.5, 70.0, 88.0, 112.0)
# 横につなぐ磁石: 奥の壁の中の部屋に閉じ込める（2026-12-24 に接着の穴から変更。使う人が皮 0.4 で決めた）。
# トップケースは天面を台に付けて刷るので、奥の面は縦に立つ。部屋の上の端まで刷ったところで止め、磁石を立てて落とし込む
SIDE_MAGNET_SKIN = 0.5  # 磁石と奥の面の間に残す皮。0.4 は線の幅 0.42 より細く、Bambu Studio が壁を作らず部屋が外に開いた（2026-12-24）。磁石の面どうし 1.4 mm で 1 組約 60 gf（計算）
SIDE_MAGNET_CLEAR = 0.15  # 部屋と磁石のすき間（幅・奥行きは片側。上はこれ以上で層の境まで）
COVER_LAYER = 0.2  # トップケースの層の厚さ。部屋の下と上の端を層の境にそろえる
# M2 のインサート（真鍮、外径 3 × 長さ 3 mm、macjis の残り）。トップケースの柱の φ3.2 の穴に 5 分硬化エポキシで接着する。
# PETG なら熱圧入もできるが、使う人の判断で接着のままにした（2026-11-30）。穴は contour.INSERT_HOLE_D（φ3.2）に FDM_HOLE_COMP を足して切る。ネジは M2 × 4 の低頭皿小ねじ（MISUMI 0 番 1 種、頭 φ3.0 × 0.6）
INSERT_D = 3.0
INSERT_L = 3.0
INSERT_Z0 = 1.0  # インサートの下の端（ボトムプレートの下面から）。ボトムプレートの上面から 0.2 mm 上
INSERT_TOP_SKIN = 0.5  # 穴の上に残す上面の厚さ
TIP_RELIEF_D = 2.2  # インサートの上の段より奥の、ネジの先の逃げ。段（幅 0.5）でインサートが止まる
INSERT_CHAMFER = 0.3  # 穴の入口の面取り（インサートを入れやすく）
SCREW_L = 4.0
PLATE_HOLE_D = 2.2  # ボトムプレートのネジ穴の仕上がり。FDM なので CAD では FDM_HOLE_COMP を足して切る
# 遊舎工房のスリムヘッド小ねじ M2 × 4（2026-12-19 に使う人が選んだ。遊舎工房に皿ねじが無いため。2026-12-27 に黒から銀へ。形は同じ）。
# ボトムプレートは素通しの穴で、頭はボトムプレートの裏に当たって下に出る。頭の寸法は店のページに無く未確認なので、
# 一般的なスリムヘッドの値を仮に置き、届いたら測って直す。頭がゴム足（FOOT_PROUD）より低ければ、机と画面に触れない
SCREW_HEAD_D = 3.8
SCREW_HEAD_H = 0.6

# Apple iPad mini 6 寸法図 PDF p.5。縦向きの左下からの X・Y と、鉄片用ポケットの長さ。
# https://developer.apple.com/download/files/accessories/dimensional-drawings/ipad-mini-6th-generation.pdf
IPAD_FRONT_MAGNETS = {"left": (130.52, 56.09, 12.0), "right": (130.80, 133.45, 5.0)}
IPAD_EDGE_END_Y = 61.0  # 側縁の直線部分が親指側の斜辺につながる位置
IPAD_WINDOW_W = 3.6  # ボトムプレートの鉄片の窓の幅。鉄片は片側 0.2 mm 小さく（3.2 mm 幅、長さは窓 − 0.4 mm、厚さ 0.8 mm）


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
    mags = [x0 + x for x in SIDE_MAGNET_X]
    return {"tongues": [(x0 + TONGUE[0], x0 + TONGUE[1]), (x0 + TONGUE_2[0], x0 + TONGUE_2[1])], "magnets": mags}


def side_magnet_positions(side: str, parts: dict, items: dict) -> list[tuple[float, float, float]]:
    """横につなぐ磁石の中心（side の座標、軸は y）。部屋の中で、刷るときの下（天面の側）の端に立ち、
    相手の磁石に引かれて皮に当たった位置。"""
    z = zlevels(parts)
    back_t = back_wall_t(parts)
    y = -back_t + SIDE_MAGNET_SKIN + parts["magnet"]["t"] / 2
    zm = z["deck_top"] - side_magnet_room(parts)["print_z"][0] - parts["magnet"]["d"] / 2
    xs = joint_layout(parts, _left_items(side, items, parts))["magnets"]
    if side == "right":
        xs = [inner_area(parts, "rotated")[0] - mx for mx in xs]
    return [(mx, y, zm) for mx in xs]


def side_magnet_room(parts: dict) -> dict:
    """横につなぐ磁石の部屋。y は奥の面の側から、print_z は刷るときの台からの高さ（下の端、上の端）。"""
    z = zlevels(parts)
    d, t = parts["magnet"]["d"], parts["magnet"]["t"]
    back_t = back_wall_t(parts)
    center = z["deck_top"] - (z["plate_t"] + z["deck_top"]) / 2  # 壁の高さの中ほど
    # 切り捨てる: 壁の高さが 6.0 で中ほどがちょうど層の半分にかかると、round（偶数への丸め）が天面の側へ寄せ、
    # トップケースの下の端の側の肉が 0.4 になった（2026-12-27、基板の下を 1.6 にしたとき）
    lo = math.floor((center - d / 2) / COVER_LAYER + 1e-9) * COVER_LAYER
    hi = lo + math.ceil((d + SIDE_MAGNET_CLEAR) / COVER_LAYER - 1e-9) * COVER_LAYER  # 磁石の上に層の境まで空ける
    y0 = -back_t + SIDE_MAGNET_SKIN
    return {"w": d + 2 * SIDE_MAGNET_CLEAR, "y": (y0, y0 + t + 2 * SIDE_MAGNET_CLEAR),
            "print_z": (round(lo, 3), round(hi, 3)), "z": (z["deck_top"] - hi, z["deck_top"] - lo)}


def side_magnet_pause_z(parts: dict) -> float:
    """トップケースを刷るとき、ここ（台からの高さ）まで刷って止まる。部屋の上の端。"""
    return side_magnet_room(parts)["print_z"][1]


def _left_items(side: str, items: dict, parts: dict) -> dict:
    from contour import _unmirror

    return items if side == "left" else _unmirror(items, inner_area(parts, "rotated")[0])


def _mirror_x(shape, parts: dict):
    return mirror(shape, Plane.YZ.offset(inner_area(parts, "rotated")[0] / 2))


def _shell_left(side: str, parts: dict, li: dict):
    from contour import BOSS_D, INSERT_HOLE_D, XIAO_W, XIAO_WINDOW_CLEAR, _rect, contour, screw_positions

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
    # 押し切るとキャップの裾が基板の高さまで下がる。天面と同じ開口で押さえ縁を逃がす。
    lip_outline = ring - shp["opening"]
    lip = Pos(0, 0, z["pcb_top"] - LIP_PRESS) * extrude(lip_outline, LIP_H + LIP_PRESS)
    bx0, by0, bx1, by1 = li["battery"]
    lip = lip - Pos((bx0 + bx1) / 2, (by0 + by1) / 2, 0) * Box(bx1 - bx0 + 1.0, by1 - by0 + 1.0, 20)
    for p in li["bat_pads"]:
        lip = lip - Pos(p["x_mm"], p["y_mm"], 0) * Box(4.0, 4.0, 20)
    shell = shell + lip
    # XIAO の窓の左右の角で、縁の上から天面の下までを埋める。窓で切った縁の端が空中に出て、刷ると糸を引いたため
    # （2026-12-20、左のトップケースで窓の右の角に糸が出た）。埋めると端は天面から下へ続く柱になり、裏返して刷っても宙に浮かない
    x = li["xiao"]
    w2 = XIAO_W / 2 + XIAO_WINDOW_CLEAR
    back_lip = PCB_FIT_ALLOWANCE + c + LIP_W  # 奥の縁の幅（空洞の奥の辺から手前へ）
    corners = _rect(x["x_mm"] - w2 - LIP_FILL_W, -2.0, x["x_mm"] - w2, back_lip) + \
        _rect(x["x_mm"] + w2, -2.0, x["x_mm"] + w2 + LIP_FILL_W, back_lip)
    fill_h = z["deck_bot"] - (z["pcb_top"] - LIP_PRESS) + 0.01
    shell = shell + Pos(0, 0, z["pcb_top"] - LIP_PRESS) * extrude(lip_outline & corners, fill_h)
    # ネジの柱とインサートの穴。柱は外側の壁と一体で、ボトムプレートから上面まで。外周からはみ出す分は削る
    top = z["deck_top"] - INSERT_TOP_SKIN
    for sx, sy in screw_positions(li, parts, shp):
        if (sx, sy) in shp["screws"]:  # 奥と手前に足したネジは厚い壁の中に入るので柱は要らない
            boss = Pos(sx, sy, (z["plate_t"] + z["deck_bot"]) / 2 + 0.01) * Cylinder(BOSS_D / 2, z["deck_bot"] - z["plate_t"] + 0.02)
            shell = shell + (boss & Pos(0, 0, z["plate_t"]) * extrude(outer, h))
        # インサートの穴は筒の形: 奥まで押し込むと段で止まり、高さが INSERT_Z0〜INSERT_Z0 + INSERT_L にそろう
        stop = INSERT_Z0 + INSERT_L
        hole_r, tip_r = (INSERT_HOLE_D + FDM_HOLE_COMP) / 2, (TIP_RELIEF_D + FDM_HOLE_COMP) / 2
        shell = shell - Pos(sx, sy, (z["plate_t"] - 1 + stop) / 2) * Cylinder(hole_r, stop - z["plate_t"] + 1)
        shell = shell - Pos(sx, sy, (stop - 0.01 + top) / 2) * Cylinder(tip_r, top - stop + 0.01)
        shell = shell - Pos(sx, sy, z["plate_t"] + INSERT_CHAMFER / 2 - 0.005) * Cone(
            hole_r + INSERT_CHAMFER, hole_r, INSERT_CHAMFER + 0.01)
    # USB-C（奥の壁、上も下も開いた切り欠き）
    x = li["xiao"]
    zc = z["pcb_top"] + parts["xiao"]["h_total"] - USB_H / 2
    back_t = back_wall_t(parts)
    # 下もボトムプレートまで切り抜く。プラグの下に残る壁は 0.36 mm で 2 層より薄く、刷るとぺらぺらの帯になるため（2026-12-20）。
    # 下はボトムプレートがふさぐ
    z_lo = z["plate_t"] - 1.0
    y_out, y_in = -back_t - 1.0, USB_RELIEF_MM
    z_hi = z["deck_top"] + 1.0
    plug_relief = Pos(x["x_mm"], (y_out + y_in) / 2, (z_lo + z_hi) / 2) * Box(
        USB_HOLE[0], y_in - y_out, z_hi - z_lo,
    )
    shell = shell - plug_relief
    # 左右を引き付ける磁石の部屋（奥の壁の中に閉じた箱）
    room = side_magnet_room(parts)
    (ry0, ry1), (rz0, rz1) = room["y"], room["z"]
    for mx in joint_layout(parts, li)["magnets"]:
        shell = shell - Pos(mx, (ry0 + ry1) / 2, (rz0 + rz1) / 2) * Box(room["w"], ry1 - ry0, rz1 - rz0)
    return shell


def _cover_outer(parts: dict, shp: dict, back_extra: float | None = None):
    """トップケースの外周（左手側の座標）。手前に足したネジのまわりまで外へ広げる。
    back_extra を渡すと、角の 4 本のネジの位置を決めた、奥の壁を厚くする前・手前を広げる前の外周を返す。"""
    from contour import HOLE_WALL, INSERT_HOLE_D, _hull, face_from_points, outer_with_back

    bb = shp["outer"].bounding_box()
    center = (bb.min.X + bb.max.X) / 2
    magnet_x = max(location[0] for location in IPAD_FRONT_MAGNETS.values())
    edge = center + magnet_x - parts["ipad"]["w"] / 2 + IPAD_WINDOW_W / 2 + 0.9
    profile_edge = edge - parts["case"]["wall_t"]
    points = [(v.X, v.Y) for v in shp["profile"].vertices()]
    if back_extra is None:  # 外周の壁を足す前の輪郭なので、壁の分を引いた円の点を囲む
        r = (INSERT_HOLE_D + FDM_HOLE_COMP) / 2 + HOLE_WALL - parts["case"]["wall_t"]
        points += [(x + r * math.cos(k * math.pi / 12), y + r * math.sin(k * math.pi / 12))
                   for x, y in shp["front_screws"] for k in range(24)]
    profile = face_from_points(_hull(points + [(profile_edge, 0.0), (profile_edge, IPAD_EDGE_END_Y)]))
    return outer_with_back(profile, parts) if back_extra is None else outer_with_back(profile, parts, back_extra)


def _ipad_window(side: str, parts: dict, core_outline):
    # 合体時はケースの奥辺が iPad の長手方向の中央に来る。右トップケースの形は後で x 方向に反転する。
    bb = core_outline.bounding_box()
    magnet_x, magnet_y, length = IPAD_FRONT_MAGNETS[side]
    x = (bb.min.X + bb.max.X) / 2 + magnet_x - parts["ipad"]["w"] / 2
    joint_wall = back_wall_t(parts)
    y = abs(magnet_y - parts["ipad"]["h"] / 2) - joint_wall
    return Pos(x, y) * RectangleRounded(IPAD_WINDOW_W, length, 0.45)


def _in_side(side: str, parts: dict, face):
    return face if side == "left" else _mirror_x(face, parts)


def cover_outline(side: str, parts: dict, items: dict):
    """トップケースの外周（合わせ目の凸を除く）。ボトムプレートの外形もこれ。"""
    from contour import contour

    li = _left_items(side, items, parts)
    return _in_side(side, parts, _cover_outer(parts, contour(li, parts, "left")))


def ipad_windows(side: str, parts: dict, items: dict):
    """ボトムプレートの鉄片の窓（side の座標）。"""
    from contour import contour

    li = _left_items(side, items, parts)
    return _in_side(side, parts, _ipad_window(side, parts, contour(li, parts, "left")["outer"]))


def make_case(side: str, parts: dict, items: dict):
    """トップケース（side の座標）。"""
    z = zlevels(parts)
    li = _left_items(side, items, parts)
    shell = _shell_left(side, parts, li)
    if side == "right":
        shell = _mirror_x(shell, parts)
    cl = parts["case"]["joint_clear"]
    joint_y = -back_wall_t(parts)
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


COUPON_MARGIN = 4.0  # 試し片を切り出す範囲の余白


def _coupon_box(parts: dict, items: dict):
    """試し片を切り出す範囲（左手側の座標）。XIAO の窓・USB-C の穴・奥のネジの柱 1 本・隣の主キーの開口に加え、
    横につなぐ磁石の部屋 1 つを含む（2026-12-24 に使う人が入れると決めた）。トップケースとボトムプレートで同じ範囲。"""
    from contour import contour, screw_positions

    z = zlevels(parts)
    li = _left_items("left", items, parts)
    xiao = li["xiao"]
    screws = screw_positions(li, parts, contour(li, parts, "left"))
    sx, sy = min((p for p in screws if p[1] < 10), key=lambda p: abs(p[0] - xiao["x_mm"]))
    mags = joint_layout(parts, li)["magnets"]
    mx = min(mags, key=lambda m: abs(m - xiao["x_mm"]))  # XIAO にいちばん近い磁石
    x0 = min(xiao["x_mm"] - 26.0, sx, mx - side_magnet_room(parts)["w"] / 2) - COUPON_MARGIN  # 左へ主キー 1 列分（18 mm ＋ キャップ半分）
    x1 = max(xiao["x_mm"] + 12.0, sx, mx + side_magnet_room(parts)["w"] / 2) + COUPON_MARGIN
    y0, y1 = -20.0, 30.0
    return Pos((x0 + x1) / 2, (y0 + y1) / 2, z["deck_top"] / 2) * Box(x1 - x0, y1 - y0, z["deck_top"] + 2)


def make_coupon(parts: dict, items: dict):
    """左のトップケースから、XIAO の窓・USB-C の穴・奥のネジの柱 1 本・隣の主キーの開口・横につなぐ磁石の部屋 1 つを含む
    角を切り出した試し片。トップケース全体を印刷する前に、インサート・ネジ・ケーブル・キーキャップ・基板の角・
    磁石の落とし込みと皮が合うかを確かめる。"""
    return make_case("left", parts, items) & _coupon_box(parts, items)


def make_plate_coupon(parts: dict, items: dict):
    """トップケースの試し片と同じ範囲の、柱付きのボトムプレートの角。重ねてネジを締め、基板の切れ端（または基板）をはさんで、
    縁が基板を柱に押し付けるか（LIP_PRESS）を確かめる。"""
    return make_plate("left", parts, items) & _coupon_box(parts, items)


# ゴム足: ボトムプレートの下から掘ったくぼみに市販のゴム足を貼る（2026-12-24 に基板の裏に貼るのをやめた。使う人が
# 基板に何も貼りたくないと決めた）。くぼみの上は基板の裏まで盛り上げた輪（FOOT_BOSS_D）で、天井を FOOT_CEIL_T 残す。
# ボトムプレートの裏から foot_proud だけ出て、自重で少しつぶれて滑り止めになる。出し入れする部品は無い。
# 鉄片はボトムプレートの裏とそろうので、iPad では画面とのすき間が FOOT_PROUD しか空かない
FOOT_D = 7.9  # 3M しっかりつくクッションゴム CS-01（丸形 φ7.9 × 2.2 mm、ポリウレタン、使う人の手元にある）
RUBBER_T = 2.2
FOOT_WINDOW_D = 8.3  # ボトムプレートのくぼみ。ゴム ＋ 片側 0.2（印刷の誤差、ゴムの径の誤差）
FOOT_CEIL_T = 1.1  # くぼみの天井（刷るときは幅 8.3 mm のブリッジになる）。2026-12-24 に基板の下を 1.1 にしたとき、ゴムの出を 0.9 にそろえて 0.4 から 0.6 に、2026-12-27 に基板の下を 1.6 にしたとき 1.1 に厚くした（くぼみの深さ 1.3 は変えない）
# くぼみのまわりの輪（壁 0.5 mm）。基板の裏まで立ち、柱を兼ねる。天井の上の面は基板の裏に当たるので、ゴムを押す力は
# 基板が受け、輪は細くてよい。位置はくぼみの縁で決める（くぼみの縁から基板の外周まで FOOT_PCB_EDGE、パッドまで
# FOOT_PAD_GAP）。輪の縁は基板の外周いっぱいまで来て、パッド・穴からは 0.3 mm 離れる。基板の裏に貼っていたときと同じ位置
FOOT_BOSS_D = FOOT_WINDOW_D + 2 * 0.5
FOOT_PCB_EDGE = 0.5  # くぼみの縁から基板の外周まで（＝輪の壁。輪は基板の内側に収まり、トップケースの壁に当たらない）
FOOT_PAD_GAP = 0.8  # くぼみ・磁石の輪・柱の縁から、基板の裏のパッド・穴まで
FOOT_LONG_EDGE = 90.0  # これより長い辺は、中ほどにも足を置く
FOOT_N = 5  # 角と辺の中ほどの候補から選ぶ数（2026-12-21 に 8 個から減らした。市販の分割キーボードと同じくらい）


def foot_proud(parts: dict) -> float:
    """ゴムがボトムプレートの裏から出る高さ。くぼみの深さは、ボトムプレートの裏から基板の裏まで − 天井。"""
    return RUBBER_T - (parts["case"]["floor_t"] + parts["pcb"]["underside_clear"] - FOOT_CEIL_T)


def _free_centers(li: dict, parts: dict, r: float, edge_gap: float = FOOT_PCB_EDGE):
    """左手側の座標で、半径 r の窓の中心を置ける所（0.25 mm の格子）。基板の裏で受けられ、基板の裏に抜ける穴と
    パッド（スイッチの位置決め穴、XIAO、電池の線）から FOOT_PAD_GAP 以上離れた所。"""
    import numpy as np

    from contour import _dist_to_poly, _pts_in_poly, contour, polygon_points
    from netlist import XIAO_COPPER_HALF_Y, XIAO_L, rect_poly, switch_locator_holes

    shp = contour(li, parts, "left")
    bb = shp["pcb"].bounding_box()
    gx, gy = np.meshgrid(np.arange(bb.min.X, bb.max.X, 0.25), np.arange(bb.min.Y, bb.max.Y, 0.25))
    px, py = gx.ravel(), gy.ravel()
    ok = np.zeros(len(px), bool)
    for f in shp["pcb"].faces():
        pts = polygon_points(f, 0.5)
        ok |= _pts_in_poly(px, py, pts) & (_dist_to_poly(px, py, pts) >= r + edge_gap + 0.05)
    # 電池の切り欠き（外周に開いていない穴）の中と縁の近くにも置かない
    from netlist import NOTCH_CLEAR_MM
    bx0, by0, bx1, by1 = li["battery"]
    notch = [(bx0 - NOTCH_CLEAR_MM, by0 - NOTCH_CLEAR_MM), (bx1 + NOTCH_CLEAR_MM, by0 - NOTCH_CLEAR_MM),
             (bx1 + NOTCH_CLEAR_MM, by1 + NOTCH_CLEAR_MM), (bx0 - NOTCH_CLEAR_MM, by1 + NOTCH_CLEAR_MM)]
    ok &= ~_pts_in_poly(px, py, notch) & (_dist_to_poly(px, py, notch) >= r + edge_gap + 0.05)
    # 位置決め穴は左右非対称で、右の基板でも基板表から同じ向きのフットプリントを使う。
    # 左の座標系に両側の穴を重ね、どちらの穴にも掛からない位置に鏡写しで置く。
    obstacles = [hole for s in li["switches"] for mirrored in (False, True)
                 for hole in switch_locator_holes(s, mirrored)]
    x = li["xiao"]
    obstacles.append(rect_poly(x["x_mm"], x["y_mm"], XIAO_L, 2 * XIAO_COPPER_HALF_Y, x["rot_deg"]))
    for p in li["bat_pads"]:
        obstacles.append(rect_poly(p["x_mm"], p["y_mm"], 3.0, 3.0, 0.0))
    for o in obstacles:
        ok &= ~_pts_in_poly(px, py, o) & (_dist_to_poly(px, py, o) >= r + FOOT_PAD_GAP + 0.05)
    return np.stack([px[ok], py[ok]], axis=1), shp


def _to_side(side: str, parts: dict, pts) -> list[tuple[float, float]]:
    out = [(round(float(a), 3), round(float(b), 3)) for a, b in pts]
    if side == "right":
        iw = inner_area(parts, "rotated")[0]
        out = [(round(iw - a, 3), b) for a, b in out]
    return out


def foot_positions(side: str, parts: dict, items: dict) -> list[tuple[float, float]]:
    """ゴム足の中心（side の座標）。基板の裏の空いている所のうち、外形の角と長い辺の中ほどにいちばん近い所を候補にし、
    その中から、囲む範囲にキーの中心がいちばん多く入り、面積がいちばん広い FOOT_N 個を選ぶ。
    左手側で決めて、右は鏡写し（底どうしを重ねると、左右のゴム足が向かい合う）。"""
    import numpy as np

    li = _left_items(side, items, parts)
    free, shp = _free_centers(li, parts, FOOT_WINDOW_D / 2)
    outline = _cover_outer(parts, shp)
    poly = np.array([(p.X, p.Y) for p in outline.outer_wire().positions([i / 400 for i in range(400)])])
    hull = np.array(_hull_points(poly))
    keep = [hull[0]]  # 短い辺（丸めた角）を 1 つの角にまとめる
    for p in hull[1:]:
        if np.linalg.norm(p - keep[-1]) > 4:
            keep.append(p)
    if np.linalg.norm(keep[0] - keep[-1]) <= 4:
        keep.pop()
    hull = np.array(keep)

    def cross(a, b):
        return a[0] * b[1] - a[1] * b[0]

    targets = []
    n = len(hull)
    for k in range(n):
        a, b, c = hull[k - 1], hull[k], hull[(k + 1) % n]
        u, w = (a - b) / np.linalg.norm(a - b), (c - b) / np.linalg.norm(c - b)
        if abs(cross(u, w)) >= 0.05:  # 3° 以上曲がっている所が角
            targets.append(b)
    for k in range(n):
        a, c = hull[k], hull[(k + 1) % n]
        if np.linalg.norm(c - a) > FOOT_LONG_EDGE:
            targets.append((a + c) / 2)
    cands = []
    for t in targets:
        q = free[np.argmin(np.hypot(*(free - t).T))]
        if all(np.linalg.norm(q - m) > FOOT_WINDOW_D + 4 for m in cands):
            cands.append(q)
    keys = np.array([(s["x_mm"], s["y_mm"]) for s in li["switches"]])

    def score(idx):
        """足が囲む範囲に入るキーの中心の数と、その範囲の面積。"""
        h = np.array(_hull_points(np.array([cands[i] for i in idx])))
        x, y = h[:, 0], h[:, 1]
        s = np.dot(x, np.roll(y, -1)) - np.dot(y, np.roll(x, -1))
        e = np.roll(h, -1, axis=0) - h
        cr = e[:, 0][:, None] * (keys[:, 1] - h[:, 1][:, None]) - e[:, 1][:, None] * (keys[:, 0] - h[:, 0][:, None])
        inside = np.all(cr * np.sign(s) >= -1e-6, axis=0).sum()
        return int(inside), abs(s) / 2

    from itertools import combinations
    n_feet = min(FOOT_N, len(cands))
    best = max(combinations(range(len(cands)), n_feet), key=score)
    return _to_side(side, parts, [cands[i] for i in sorted(best)])


# 底どうしを重ねて持ち歩くための磁石（2026-12-19）。ボトムプレートの中に閉じ込める（2026-12-24 に基板の裏に貼るのをやめた）。
# ボトムプレートを刷る途中、磁石の部屋が開いた所で止め、磁石を入れてから続きを刷る（床 STACK_MAGNET_FLOOR、ふた STACK_MAGNET_CAP）。
# 部屋のまわりは基板の裏まで盛り上げた輪。接着剤は要らない。
# 左右の位置は鏡写しなので、
# 片方を裏返して底を合わせると向かい合う。左は N、右は S を下に向けて入れる。磁石はボトムプレートの裏から床の厚さだけ奥にある。
# 磁石は横につなぐ用と同じ品（parts.json の magnet）
STACK_MAGNET_N = 4  # 角のネジ 1 本に 1 個（φ3 × 1.5 mm、面どうし 2.2 mm で 1 組約 29 gf、4 組で約 116 gf、計算値）。2026-12-26 に 6 個から減らした。
# 重心のまわりに散らした 6 個では、ネジから遠い磁石が厚さ 0.8 mm のボトムプレートを引き、重ねて引き離すとネジの間が開いた
STACK_MAGNET_CLEAR = 0.15  # 部屋と磁石のすき間（片側）。止めたときに指で落とし込める（FDM の穴は小さく出来る）
STACK_MAGNET_FLOOR = 0.2  # 磁石の下の床（層 1 枚）
STACK_MAGNET_CAP = 0.2  # 磁石の上のふた（0.2 mm の層 1 枚。0.1 mm × 2 層では線が磁石の上に載らない所があった、2026-12-26）
STACK_MAGNET_BOSS_WALL = 0.8  # 穴のまわりの輪の壁
STACK_MAGNET_FOOT_GAP = 2.0  # ゴム足のくぼみとの間に残すボトムプレートの幅


def stack_magnet_window_d(parts: dict) -> float:
    return parts["magnet"]["d"] + 2 * STACK_MAGNET_CLEAR


def stack_magnet_boss_d(parts: dict) -> float:
    return stack_magnet_window_d(parts) + 2 * STACK_MAGNET_BOSS_WALL


def stack_magnet_proud(parts: dict) -> float:
    """磁石の下の面がボトムプレートの裏から出る高さ。埋め込むので、床の厚さだけ負になる。"""
    return -STACK_MAGNET_FLOOR


def stack_magnet_pause_z(parts: dict) -> float:
    """磁石を入れるために印刷を止める高さ（部屋の上の端。ここから上がふた）。"""
    return STACK_MAGNET_FLOOR + parts["magnet"]["t"]


def stack_magnet_positions(side: str, parts: dict, items: dict) -> list[tuple[float, float]]:
    """重ねる磁石の中心（side の座標）。置ける所のうち、電池の下を避け、ゴム足の窓とネジの頭から離した所で、
    角の 4 本のネジ 1 本ごとにいちばん近い所（引く力をネジで受け、ボトムプレートがトップケースから離れないようにする）。"""
    import numpy as np

    li = _left_items(side, items, parts)
    r = stack_magnet_window_d(parts) / 2
    rb = stack_magnet_boss_d(parts) / 2
    free, shp = _free_centers(li, parts, rb)
    bx0, by0, bx1, by1 = li["battery"]
    free = free[~((free[:, 0] > bx0 - rb - 1) & (free[:, 0] < bx1 + rb + 1) & (free[:, 1] > by0 - rb - 1) & (free[:, 1] < by1 + rb + 1))]
    left_feet = np.array(_to_side("left", parts, foot_positions("left", parts, li)))
    d_feet = np.min(np.hypot(free[:, None, 0] - left_feet[None, :, 0], free[:, None, 1] - left_feet[None, :, 1]), axis=1)
    free = free[d_feet >= max(FOOT_WINDOW_D / 2 + r + STACK_MAGNET_FOOT_GAP, FOOT_BOSS_D / 2 + rb + 1.0)]
    sx, sy = zip(*[(a, b) for a, b in _screws_left(li, parts, shp)])
    d_screw = np.min(np.hypot(free[:, None, 0] - np.array(sx)[None], free[:, None, 1] - np.array(sy)[None]), axis=1)
    free = free[d_screw >= rb + 4.0]
    # 角の 4 本（柱のあるネジ）に 1 個ずつ。奥と手前に足した 4 本は頭を避けるだけ（2026-12-26 の、角に寄せる決定のまま）
    mags = [free[np.argmin(np.hypot(free[:, 0] - x, free[:, 1] - y))] for x, y in shp["screws"]]
    assert len(mags) == STACK_MAGNET_N
    return _to_side(side, parts, mags)


# ボトムプレートの柱（2026-12-19）: 基板とボトムプレートの間（pcb.underside_clear、1.1 mm）を、ボトムプレートと一体で刷った柱で受ける。
# 縁の柱はトップケースの縁の出っ張りがある所の真下に並べて、基板の縁を縁と柱ではさむ（キーの開口などで縁を切った所には置かない）。内側の柱は、柱・ゴム足・磁石から遠い所を埋める。
# どれも基板の裏のパッドと穴（_free_centers）、電池、ゴム足と磁石の窓、ネジを避ける。左手側で決めて右は鏡写し
FLOOR_POST_D = 3.0
FLOOR_POST_EDGE_PITCH = 14.0  # 縁の柱の間隔（これより近くに置かない）
FLOOR_POST_INNER_GAP = 16.0  # 内側で、これより広く空いている所に柱を足す
FLOOR_POST_WINDOW_GAP = 1.0  # ゴム足・磁石の輪の縁から
FLOOR_POST_SCREW_GAP = 3.0  # ネジの中心から柱の縁まで


def _under_lip(li: dict, shp: dict, pts):
    """縁の柱の候補のうち、真上にトップケースの縁の出っ張りがあるもの。柱の中で基板の外周から 0.3 mm の点
    （縁の出っ張りの帯の中）が、キーの開口・XIAO の窓・電池と電池の線のパッドのまわり（縁を切った所）に入らないか見る。"""
    import numpy as np

    from contour import _pts_in_poly, polygon_points

    edge_pts = np.vstack([polygon_points(f, 0.3) for f in shp["pcb"].faces()])
    near = edge_pts[np.argmin(np.hypot(pts[:, None, 0] - edge_pts[None, :, 0], pts[:, None, 1] - edge_pts[None, :, 1]), axis=1)]
    v = pts - near
    q = near + v / np.linalg.norm(v, axis=1)[:, None] * 0.3
    ok = np.ones(len(pts), bool)
    for f in shp["opening"].faces():
        ok &= ~_pts_in_poly(q[:, 0], q[:, 1], polygon_points(f, 0.3))
    bx0, by0, bx1, by1 = li["battery"]
    ok &= ~((q[:, 0] > bx0 - 0.5) & (q[:, 0] < bx1 + 0.5) & (q[:, 1] > by0 - 0.5) & (q[:, 1] < by1 + 0.5))
    for pad in li["bat_pads"]:
        ok &= ~((abs(q[:, 0] - pad["x_mm"]) < 2.0) & (abs(q[:, 1] - pad["y_mm"]) < 2.0))
    return ok


def floor_post_positions(side: str, parts: dict, items: dict) -> list[tuple[float, float]]:
    """ボトムプレートの柱の中心（side の座標）。縁の柱が先、内側の柱が後。"""
    import numpy as np

    from contour import _dist_to_poly, polygon_points

    li = _left_items(side, items, parts)
    r = FLOOR_POST_D / 2
    # 縁の出っ張りが基板に掛かるのは外周から約 0.5 mm なので、縁の柱は基板の外周いっぱいまで寄せる
    free, shp = _free_centers(li, parts, r, edge_gap=0.0)
    bx0, by0, bx1, by1 = li["battery"]
    free = free[~((free[:, 0] > bx0 - r - 1) & (free[:, 0] < bx1 + r + 1) & (free[:, 1] > by0 - r - 1) & (free[:, 1] < by1 + r + 1))]

    def away(pts, centers, dist):
        c = np.asarray(centers, float)
        d = np.min(np.hypot(pts[:, None, 0] - c[None, :, 0], pts[:, None, 1] - c[None, :, 1]), axis=1)
        return pts[d >= dist]

    feet = np.array(_to_side("left", parts, foot_positions("left", parts, li)))
    mags = np.array(_to_side("left", parts, stack_magnet_positions("left", parts, li)))
    free = away(free, feet, FOOT_BOSS_D / 2 + r + FLOOR_POST_WINDOW_GAP)
    free = away(free, mags, stack_magnet_boss_d(parts) / 2 + r + FLOOR_POST_WINDOW_GAP)
    free = away(free, _screws_left(li, parts, shp), r + FLOOR_POST_SCREW_GAP)
    edge_d = np.min(np.stack([_dist_to_poly(free[:, 0], free[:, 1], polygon_points(f, 0.5)) for f in shp["pcb"].faces()]), axis=0)
    edge = free[edge_d <= edge_d.min() + 0.3]
    edge = edge[_under_lip(li, shp, edge)]
    posts = [edge[np.argmin(edge[:, 0] + edge[:, 1] * 1e-3)]]
    while True:
        d = np.min(np.stack([np.hypot(*(edge - p).T) for p in posts]), axis=0)
        if d.max() < FLOOR_POST_EDGE_PITCH:
            break
        posts.append(edge[np.argmax(d)])
    while True:
        c = np.vstack([np.array(posts), feet, mags])
        d = np.min(np.hypot(free[:, None, 0] - c[None, :, 0], free[:, None, 1] - c[None, :, 1]), axis=1)
        if d.max() < FLOOR_POST_INNER_GAP:
            break
        posts.append(free[np.argmax(d)])
    return _to_side(side, parts, posts)


def _screws_left(li: dict, parts: dict, shp: dict):
    from contour import screw_positions

    return screw_positions(li, parts, shp)


def stack_magnet_windows(side: str, parts: dict, items: dict):
    """ボトムプレートの重ねる磁石の窓（side の座標）。"""
    d = stack_magnet_window_d(parts)
    return _union_faces([Pos(x, y) * Circle(d / 2) for x, y in stack_magnet_positions(side, parts, items)])


def foot_windows(side: str, parts: dict, items: dict):
    """ボトムプレートのゴム足のくぼみの外形（side の座標）。素通しではなく、上に天井が残る。"""
    return _union_faces([Pos(x, y) * Circle(FOOT_WINDOW_D / 2) for x, y in foot_positions(side, parts, items)])


def _union_faces(faces):
    out = faces[0]
    for f in faces[1:]:
        out = out + f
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
    """トップケースの外周と同じ外形のボトムプレート。素通しの開口はネジ穴だけ（ゴム足のくぼみと磁石の部屋は make_plate で作る）。"""
    from contour import contour, screw_positions

    shp = contour(items, parts, side)
    face = cover_outline(side, parts, items)
    for sx, sy in screw_positions(items, parts, shp):
        face = face - Pos(sx, sy) * Circle((PLATE_HOLE_D + FDM_HOLE_COMP) / 2)
    return face


def make_plate(side: str, parts: dict, items: dict):
    z = zlevels(parts)

    p = extrude(plate_face(side, parts, items), z["plate_t"])
    if p.bounding_box().min.Z < -1e-6:  # 鏡写しで面の向きが逆になったとき
        p = Pos(0, 0, z["plate_t"]) * p
    h = z["pcb_z0"] - z["plate_t"]
    for x, y in floor_post_positions(side, parts, items):
        p = p + Pos(x, y, z["plate_t"] + h / 2 - 0.005) * Cylinder(FLOOR_POST_D / 2, h + 0.01)
    # 磁石の穴とゴム足のくぼみのまわりの輪（基板の裏まで立つ）
    mags = stack_magnet_positions(side, parts, items)
    feet = foot_positions(side, parts, items)
    for (x, y), d in [(m, stack_magnet_boss_d(parts)) for m in mags] + [(f, FOOT_BOSS_D) for f in feet]:
        p = p + Pos(x, y, z["plate_t"] + h / 2 - 0.005) * Cylinder(d / 2, h + 0.01)
    room_h = stack_magnet_pause_z(parts) - STACK_MAGNET_FLOOR
    assert stack_magnet_pause_z(parts) + STACK_MAGNET_CAP <= z["pcb_z0"] + 1e-9, "磁石の部屋とふたが基板の下に収まらない"
    for x, y in mags:  # 閉じた部屋（床とふたの間）
        p = p - Pos(x, y, STACK_MAGNET_FLOOR + room_h / 2) * Cylinder(stack_magnet_window_d(parts) / 2, room_h)
    depth = z["pcb_z0"] - FOOT_CEIL_T
    for x, y in feet:  # 下から掘るくぼみ。天井は基板の裏から FOOT_CEIL_T
        p = p - Pos(x, y, (depth - 1) / 2) * Cylinder(FOOT_WINDOW_D / 2, depth + 1)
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
    from layout import generate
    from matrix import assign
    from netlist import board_items
    from parts import load_parts

    parts = load_parts(Path(sys.argv[1]))
    left = assign(generate(json.loads(Path(sys.argv[2]).read_text()), parts, "left"))
    out = Path(sys.argv[3])
    out.mkdir(parents=True, exist_ok=True)
    for side in ("left", "right"):
        items = board_items(side, left, parts)
        for name, shape in ((f"case_{side}", make_case(side, parts, items)), (f"plate_{side}", make_plate(side, parts, items))):
            assert len(shape.solids()) == 1, f"{name}: {len(shape.solids())} solids"
            ph = physical(shape)
            export_step(ph, str(out / f"{name}.step"))
            export_stl(ph, str(out / f"{name}.stl"))
            bb = shape.bounding_box()
            print(f"{name}: {bb.size.X:.2f} × {bb.size.Y:.2f} × {bb.size.Z:.2f} mm, {shape.volume / 1000:.1f} cm³")
    coupon = make_coupon(parts, board_items("left", left, parts))
    assert len(coupon.solids()) == 1, f"coupon: {len(coupon.solids())} solids"
    export_stl(physical(coupon), str(out / "case_left_coupon.stl"))
    bb = coupon.bounding_box()
    print(f"case_left_coupon: {bb.size.X:.2f} × {bb.size.Y:.2f} × {bb.size.Z:.2f} mm, {coupon.volume / 1000:.1f} cm³")
    pc = make_plate_coupon(parts, board_items("left", left, parts))
    export_stl(physical(pc), str(out / "plate_left_coupon.stl"))
    print(f"plate_left_coupon: {len(pc.solids())} solids, {len(floor_post_positions('left', parts, board_items('left', left, parts)))} posts on the left plate")


if __name__ == "__main__":
    main()
