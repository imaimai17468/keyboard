#!/usr/bin/env python3
"""基板に載せる物の位置と、配線のつながり（ネット）を決める。KiCad に依存しないのでテストできる。

座標はケースの内側の領域（ulpsplit/scripts/outline.py の inner_area、向きは rotated）で、
原点は打つときの奥・左の内側の角、x は右、y は手前、単位 mm。奥の辺が左右の合わせ目。
- キーはキーキャップの囲みの左奥を、壁から case.joint_clear 離して置く
- XIAO nRF52840 Plus は主のキーの内側に表向きで置き、USB-C を左右とも奥の壁に向ける
- 電池は XIAO の手前、底板に直接置く。基板は電池の逃げを切り欠き、線は隣のパッド BT1 に付ける
- ダイオードは主のキーでは手前、親指のキーでは奥に表向きで置く
- col2row: スイッチのパッド 1 = 列、パッド 2 = ダイオードの陽極（2）、ダイオードの陰極（1）= 行
"""
from __future__ import annotations

import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from layout import _overlap, _poly_gap, _rot, keycap_corners  # noqa: E402
from matrix import COL_PINS, ROW_PINS  # noqa: E402
from outline import inner_area  # noqa: E402

SW_FP_W, SW_FP_D = 14.0, 12.0  # Cherry_ULP_TH の銅箔の外形（x, y）。パッド 3 は y = ±6.0 まで
DIODE_OFFSET_MM = 9.0  # スイッチの中心から手前へ（キーの向きに沿って）。段の間の隙間の中央
XIAO_W, XIAO_L = 17.8, 21.0  # XIAO の基板（y, x。フットプリントは長い辺が x）
XIAO_USB_MM = 12.6  # XIAO の中心から USB-C の口の先まで（macjis の scripts/gen_pcb.py と同じフットプリント）
# XIAO の端子 → フットプリントのパッド番号（macjis の scripts/matrix.py の表。D0〜D10 は Plus と共通）
XIAO_PAD = {"D0": "1", "D1": "2", "D2": "3", "D3": "4", "D4": "5", "D5": "6", "D6": "7",
            "D7": "8", "D8": "9", "D9": "10", "D10": "11"}
XIAO_POWER = {"28": "BAT+", "29": "GND", "13": "GND"}  # 裏の電池パッド（穴あき）と GND
PART_GAP_MM = 1.0
NOTCH_CLEAR_MM = 0.5  # 電池と基板の切り欠きのすき間
BAT_PAD_FROM_NOTCH_MM = 2.5
BACK_CORNER_R_MM = 1.0
KEY_TO_BATTERY_MM = 0.6
KEY_TO_XIAO_MM = 3.0  # キーキャップと XIAO 基板の端の間。窓の間にカバーを残す
ANTENNA_KEEPOUT_MM = 7.0  # XIAO のアンテナの先に部品と配線を置かない長さ（macjis と同じ）
COPPER_EDGE_MM = 0.5  # 銅箔と基板の端の距離（.kicad_pro の min_copper_edge_clearance と同じ）
XIAO_COPPER_HALF_Y = 8.255 + 2.032 / 2  # XIAO の中心から端子のパッドの外側まで（y）
# XIAO の手前の端子と電池の切り欠きの間に空ける、配線の通り道。XIAO は右が USB-C の壁、上が基板の端、
# 左がアンテナの下の配線禁止なので、キーへの配線はここを通って左へ出る
ROUTE_CHANNEL_MM = 5.0


# CHERRY ULP の TH フットプリント（ulpsplit/pcb/lib/ulp.pretty/Cherry_ULP_TH.kicad_mod）の穴とパッド。
# 中心からの位置と大きさ（回転 0°、mm）。基板の裏に半田の盛り上がりやピンが出る所
ULP_BOTTOM_PADS = [(-5.8, 1.2, 1.05, 1.05), (5.8, -3.26, 1.2, 1.2), (5.8, 3.26, 1.2, 1.2), (-0.6, 2.3, 1.0, 2.0),
                   (1.8, 2.3, 1.0, 2.0), (-6.2, -4.1, 1.6, 3.8), (-6.2, 4.5, 1.6, 3.0), (6.2, -5.075, 1.6, 1.8),
                   (6.2, 0.0, 1.6, 2.6), (6.2, 5.075, 1.6, 1.8)]


def switch_bottom_pads(s: dict) -> list[list[tuple[float, float]]]:
    """スイッチ s の、基板の裏に出るパッドと穴の四角（ゴム足の窓はここを避ける）。"""
    import math
    t = math.radians(s["rot_deg"])
    out = []
    for dx, dy, w, h in ULP_BOTTOM_PADS:
        x = s["x_mm"] + dx * math.cos(t) - dy * math.sin(t)
        y = s["y_mm"] + dx * math.sin(t) + dy * math.cos(t)
        out.append(rect_poly(x, y, w, h, s["rot_deg"]))
    return out


def rect_poly(cx: float, cy: float, w: float, h: float, rot_deg: float) -> list[tuple[float, float]]:
    return keycap_corners({"x_mm": cx, "y_mm": cy, "rot_deg": rot_deg}, {"keycap": {"w": w, "d": h}})


def poly_gap(a: list, b: list) -> float:
    return 0.0 if _overlap(a, b) else _poly_gap(a, b)


def _left_keys_in_case(keys: list[dict], parts: dict) -> list[dict]:
    """キーキャップは壁から case.joint_clear、スイッチの銅箔は基板の端から COPPER_EDGE_MM 離す。"""
    c = parts["case"]["joint_clear"]
    caps = [p for k in keys for p in keycap_corners(k, parts)]
    pads = [p for k in keys for p in rect_poly(k["x_mm"], k["y_mm"], SW_FP_W, SW_FP_D, k["rot_deg"])]
    dx = max(c - min(p[0] for p in caps), c + COPPER_EDGE_MM - min(p[0] for p in pads))
    dy = max(c - min(p[1] for p in caps), c + COPPER_EDGE_MM - min(p[1] for p in pads))
    return [{**k, "x_mm": k["x_mm"] + dx, "y_mm": k["y_mm"] + dy} for k in keys]


def _left_items(keys: list[dict], parts: dict) -> dict:
    iw, id_ = inner_area(parts, "rotated")
    c = parts["case"]["joint_clear"]
    ks = _left_keys_in_case(keys, parts)
    switches, diodes = [], []
    for i, k in enumerate(ks, start=1):
        switches.append({"ref": f"SW{i}", "x_mm": k["x_mm"], "y_mm": k["y_mm"], "rot_deg": k["rot_deg"]})
        # 親指は手前に出すと外形が iPad の半分からはみ出すので、奥側（主のキーとの間）に置く
        ox, oy = _rot(0.0, -DIODE_OFFSET_MM if k.get("kind") == "thumb" else DIODE_OFFSET_MM, k["rot_deg"])
        diodes.append({"ref": f"D{i}", "x_mm": k["x_mm"] + ox, "y_mm": k["y_mm"] + oy, "rot_deg": k["rot_deg"]})
    # XIAO は主のキーの右にすき間を空けて置き、USB-C を奥の壁（y = 0 が壁の内側の面）へ向ける。
    # KiCad の向き 90° で、フットプリントの +x（USB-C）が −y（奥）を向く。アンテナは手前を向く
    main_right = max(p[0] for k in ks if k.get("kind", "main") == "main" for p in keycap_corners(k, parts))
    xiao_x = main_right + KEY_TO_XIAO_MM + XIAO_W / 2
    xiao = {"x_mm": xiao_x, "y_mm": XIAO_USB_MM, "rot_deg": 90.0, "front": True}
    # 電池は XIAO の手前、アンテナの先 ANTENNA_KEEPOUT_MM を空けて縦に置く（主キーと親指の間）
    bx0 = main_right + KEY_TO_BATTERY_MM
    by0 = XIAO_USB_MM + XIAO_L / 2 + ANTENNA_KEEPOUT_MM + NOTCH_CLEAR_MM
    battery = (bx0, by0, bx0 + parts["battery"]["w"], by0 + parts["battery"]["l"])
    # 電池の線のパッドは電池の奥の端の右
    px = battery[2] + NOTCH_CLEAR_MM + BAT_PAD_FROM_NOTCH_MM
    bat_pads = [{"ref": "BT1", "pad": "1", "net": "BAT+", "x_mm": px, "y_mm": by0 + 2.0},
                {"ref": "BT1", "pad": "2", "net": "GND", "x_mm": px, "y_mm": by0 + 2.0 + 2.54}]
    r_front = max(parts["ipad"]["corner_r"] - parts["case"]["wall_t"] - c, BACK_CORNER_R_MM)
    outline = {"x0": c, "y0": c, "x1": iw - c, "y1": id_ - c, "r_front": r_front, "r_back": BACK_CORNER_R_MM,
               "notch": (battery[0] - NOTCH_CLEAR_MM, battery[1] - NOTCH_CLEAR_MM, iw - c, battery[3] + NOTCH_CLEAR_MM)}
    return {"switches": switches, "diodes": diodes, "xiao": xiao, "battery": battery,
            "bat_pads": bat_pads, "outline": outline}


def _mirror(items: dict, iw: float) -> dict:
    m = lambda d: {**d, "x_mm": iw - d["x_mm"], "rot_deg": -d["rot_deg"]}  # noqa: E731
    bx0, by0, bx1, by1 = items["battery"]
    o = items["outline"]
    nx0, ny0, nx1, ny1 = o["notch"]
    return {"switches": [m(s) for s in items["switches"]], "diodes": [m(d) for d in items["diodes"]],
            "xiao": {**items["xiao"], "x_mm": iw - items["xiao"]["x_mm"]},  # USB-C は左右とも奥（向きはそのまま）
            "battery": (iw - bx1, by0, iw - bx0, by1),
            "bat_pads": [{**p, "x_mm": iw - p["x_mm"]} for p in items["bat_pads"]],
            "outline": {**o, "x0": iw - o["x1"], "x1": iw - o["x0"], "notch": (iw - nx1, ny0, iw - nx0, ny1)}}


def board_items(side: str, left_keys: list[dict], parts: dict) -> dict:
    """左手側のキー（matrix.py の assign 済み）から、side の基板に載せる物の位置を返す。"""
    items = _left_items(left_keys, parts)
    return items if side == "left" else _mirror(items, inner_area(parts, "rotated")[0])


def xiao_placement(side: str, left_keys: list[dict], parts: dict) -> dict:
    return board_items(side, left_keys, parts)["xiao"]


def nets(keys: list[dict]) -> dict[str, list[tuple[str, str]]]:
    out: dict[str, list[tuple[str, str]]] = {}
    add = lambda net, ref, pad: out.setdefault(net, []).append((ref, pad))  # noqa: E731
    for i, k in enumerate(keys, start=1):
        add(f"COL{k['matrix_col']}", f"SW{i}", "1")
        add(f"K{i}_D", f"SW{i}", "2")
        add(f"K{i}_D", f"D{i}", "2")
        add(f"ROW{k['matrix_row']}", f"D{i}", "1")
    for i, p in enumerate(ROW_PINS):
        add(f"ROW{i}", "U1", XIAO_PAD[p])
    for i, p in enumerate(COL_PINS):
        add(f"COL{i}", "U1", XIAO_PAD[p])
    for pad, net in XIAO_POWER.items():
        add(net, "U1", pad)
    add("BAT+", "BT1", "1")
    add("GND", "BT1", "2")
    return out
