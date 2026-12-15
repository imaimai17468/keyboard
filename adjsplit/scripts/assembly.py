#!/usr/bin/env python3
"""ズレを変えられる分割キーボード（片手 5 列 × 3 段 + 親指 3）を組み、ぶつかりを確かめる。

  .venv/bin/python adjsplit/scripts/assembly.py

形は Corne のような、キーの並びに沿った外形のサンドイッチ型。底板の上に、列の台・親指の台・モジュールが載る。
列と親指は底板の裏の長穴からネジで締める（調整は本体を裏返して緩める）。電線は基板に直接はんだ付けし、
台の開いた底から真下へ下ろして、底板の中の溝を Pico まで通す。

座標は mm。x は右（左手の小指 → 人差し指）、y は奥、z は上。底板の下面が z = 0。
全部の部品の組み合わせ（一緒に動く部品の中も含む）で共通部分の体積を測り、作りとして触れる組み合わせ
（ALLOWED）以外で 0 を超えたものを「ぶつかり」とする。部品の形は parts.py。
"""
from __future__ import annotations

import math
import sys
import time
from dataclasses import dataclass
from pathlib import Path

from build123d import Kind, Location, Pos, Rectangle, Rot, Shape, extrude, offset

sys.path.insert(0, str(Path(__file__).resolve().parent))
import parts as PT  # noqa: E402
from parts import box, cyl  # noqa: E402

# ---- 寸法 ----------------------------------------------------------------------------------------
P = 19.05
KEY = 3 * P
END = 5.0                  # 列の両端の塊（インサートが入る）
LS = KEY + 2 * END         # 列の台の長さ
GAP = 0.6
W = P - GAP
TRAVEL = 6.0
THUMB_TRAVEL_X = 8.0

BASE_T = 5.0
Z0 = BASE_T
WALL = 1.2
PLATE_T = 1.5
Z_PLATE_TOP = Z0 + 11.6    # 台の上面（底板の上から 11.6）
Z_PCB = Z_PLATE_TOP - 5.0 - 1.6
PCB_T = 1.6
Z_PCB_TOP = Z_PCB + PCB_T

# 底板の裏から締めるネジ（M2 なべ頭 × 6）
CB_D = 1.6                 # 底の座ぐり（頭 1.3 が沈む）
SLOT_W, SLOT_LEN = 2.4, 2 * TRAVEL + 2.2
CB_W = 4.4
SCREW_LEN = 6.0
COL_SCREW_X = -5.5         # 列のネジは台の中心から左へ（右は電線）
WIRE_PAD_X = 1.5           # 電線をはんだ付けする穴の並びの中心（列の中心から）
WIRE_PAD_Y = -10.0         # 1 段目と 2 段目のあいだ

# 底板の中の電線の溝
GROOVE_Z = BASE_T - 2.2
GROOVE_HW = 2.6            # 4 本の束の溝の半幅

STAGGER = [-9.0, -2.0, 0.0, -3.0, -5.0]   # 初期のズレ（仮の値）
NAMES = ["小指", "薬指", "中指", "人差し指", "内側"]

# 親指
T_KEYS = 3
T_END = 9.0
T_W = T_KEYS * P + 2 * T_END
T_D = P + 0.45
T_SLOT_X = T_W / 2 - 4.5
T_PAD_X = -9.5             # 電線の穴（1 個目と 2 個目のキーのあいだ）

UNVERIFIED = {
    "MX スイッチ": "全高 18.5・幅 15.63 は Cherry のデータシート。プレート上面から基板上面 5.0、上のハウジング 6.6、軸の先端 11.6、ピン 3.3 は一般的な値",
    "キーキャップ": "DSA の一般的な形（下 18.2 角、上 12.7 角、高さ 7.6）",
    "トラックパッド": "φ40 は資料どおり。厚さ 2.8 と裏の部品は仮の値",
    "液晶モジュールのピン": "基板の下に 8.5 出るとした（外形図の読み取り）",
    "M2 × 6・× 8 のなべネジ": "秋月での扱いは未確認",
}


@dataclass
class Part:
    name: str
    shape: Shape
    color: tuple
    category: str


ALLOWED = {frozenset(p) for p in [
    ("col_screws", "col_inserts"), ("bay_screws", "inserts"), ("thumb_screws", "thumb_nuts"),
    ("switches", "pcb"), ("diodes", "pcb"), ("thumb_switches", "thumb_pcb"), ("thumb_diodes", "thumb_pcb"),
    ("cables", "pcb"), ("cables", "thumb_pcb"), ("cables", "hub"),
    ("pico", "hub"), ("spacers", "bay"), ("spacers", "lcd"), ("trackpad", "bay"), ("col_inserts", "sled"),
]}


def slot_y(x, y, w, length, z0, z1):
    s = box(x - w / 2, x + w / 2, y - (length - w) / 2, y + (length - w) / 2, z0, z1)
    return s + cyl(x, y - (length - w) / 2, z0, z1, w) + cyl(x, y + (length - w) / 2, z0, z1, w)


def slot_x(x, y, w, length, z0, z1):
    s = box(x - (length - w) / 2, x + (length - w) / 2, y - w / 2, y + w / 2, z0, z1)
    return s + cyl(x - (length - w) / 2, y, z0, z1, w) + cyl(x + (length - w) / 2, y, z0, z1, w)


def union(shapes):
    out = None
    for s in shapes:
        out = s if out is None else out + s
    return out


def pcb_holes(shape, holes, z0, z1):
    for (x, y, d) in holes:
        shape -= cyl(x, y, z0 - 0.01, z1 + 0.01, d)
    return shape


def diodes(positions) -> Shape:
    d = Rot(180, 0, 0) * PT.diode_sod123()
    return union(Pos(x, y, Z_PCB) * d for (x, y) in positions)


WIRE_PADS = [(WIRE_PAD_X + (k - 1.5) * 1.0, WIRE_PAD_Y) for k in range(4)]


# ---- 列（中心が原点） -----------------------------------------------------------------------------
def column_sled() -> Shape:
    """底は開いている。両端の塊にインサートの穴（下から）。キーの範囲は壁と上面のプレート。"""
    s = box(-W / 2, W / 2, -LS / 2, LS / 2, Z0, Z_PLATE_TOP)
    s -= box(-W / 2 + WALL, W / 2 - WALL, -KEY / 2, KEY / 2, Z0 - 0.01, Z_PLATE_TOP - PLATE_T)
    for sx in (-1, 1):   # 基板を載せる棚（厚さ 1.0）
        x_in = sx * (W / 2 - WALL)
        s += box(min(x_in, x_in - sx * 1.0), max(x_in, x_in - sx * 1.0), -KEY / 2, KEY / 2, Z_PCB - 1.0, Z_PCB)
    for r in (-1, 0, 1):
        s -= box(-7.0, 7.0, r * P - 7.0, r * P + 7.0, Z_PLATE_TOP - PLATE_T - 0.01, Z_PLATE_TOP + 0.01)
    for e in (-1, 1):
        y = e * (KEY / 2 + END / 2)
        s -= cyl(COL_SCREW_X, y, Z0 - 0.01, Z0 + 3.2, 3.2) + cyl(COL_SCREW_X, y, Z0 + 3.19, Z0 + 4.5, 2.4)
    return s


def column_pcb() -> Shape:
    c = 0.4
    body = box(-W / 2 + WALL + c, W / 2 - WALL - c, -KEY / 2 + c, KEY / 2 - c, Z_PCB, Z_PCB_TOP)
    holes = [(x, r * P + y, d) for r in (-1, 0, 1) for (x, y, d) in PT.MX_HOLES]
    holes += [(x, y, 1.0) for (x, y) in WIRE_PADS]
    return pcb_holes(body, holes, Z_PCB, Z_PCB_TOP)


def column_parts():
    sw = union(Pos(0, r * P, 0) * PT.mx_switch(Z_PCB_TOP, Z_PLATE_TOP) for r in (-1, 0, 1))
    caps = union(Pos(0, r * P, 0) * PT.keycap(Z_PLATE_TOP) for r in (-1, 0, 1))
    ins = union(Pos(COL_SCREW_X, e * (KEY / 2 + END / 2), Z0) * PT.insert_m2() for e in (-1, 1))
    return [
        Part("sled", column_sled(), (0.62, 0.70, 0.80), "列・親指の台"),
        Part("col_inserts", ins, (0.80, 0.62, 0.25), "ネジ"),
        Part("pcb", column_pcb(), (0.10, 0.42, 0.25), "基板"),
        Part("diodes", diodes([(0, r * P - 6.0) for r in (-1, 0, 1)]), (0.15, 0.15, 0.15), "基板"),
        Part("switches", sw, (0.35, 0.35, 0.38), "スイッチ"),
        Part("caps", caps, (0.93, 0.93, 0.90), "キーキャップ"),
    ]


# ---- 親指（中心が原点） ---------------------------------------------------------------------------
T_NUT_Z = Z0 + 1.2         # ナットの溝の下面（その下 1.2 は、ネジが通る細い溝）


def thumb_sled() -> Shape:
    s = box(-T_W / 2, T_W / 2, -T_D / 2, T_D / 2, Z0, Z_PLATE_TOP)
    s -= box(-T_KEYS * P / 2, T_KEYS * P / 2, -T_D / 2 + WALL, T_D / 2 - WALL, Z0 - 0.01, Z_PLATE_TOP - PLATE_T)
    for sy in (-1, 1):
        y_in = sy * (T_D / 2 - WALL)
        s += box(-T_KEYS * P / 2, T_KEYS * P / 2, min(y_in, y_in - sy * 1.0), max(y_in, y_in - sy * 1.0), Z_PCB - 1.0, Z_PCB)
    for k in range(T_KEYS):
        x = (k - 1) * P
        s -= box(x - 7.0, x + 7.0, -7.0, 7.0, Z_PLATE_TOP - PLATE_T - 0.01, Z_PLATE_TOP + 0.01)
    for sx in (-1, 1):
        x = sx * T_SLOT_X
        # 両端の塊: y 向きのナットの溝（奥の面へ開く。ナットはそこから入れる）、下からネジが通る細い溝、その上の逃げ
        s -= box(x - 2.2, x + 2.2, -TRAVEL - 2.6, T_D / 2 + 0.01, T_NUT_Z, T_NUT_Z + 2.0)
        s -= slot_y(x, 0, SLOT_W, SLOT_LEN, Z0 - 0.01, T_NUT_Z + 0.01)
        s -= slot_y(x, 0, SLOT_W, SLOT_LEN, T_NUT_Z + 1.99, T_NUT_Z + 4.0)
    return s


T_WIRE_PADS = [(T_PAD_X, (k - 1.5) * 1.0) for k in range(4)]


def thumb_pcb() -> Shape:
    c = 0.4
    body = box(-T_KEYS * P / 2 + c, T_KEYS * P / 2 - c, -T_D / 2 + WALL + c, T_D / 2 - WALL - c, Z_PCB, Z_PCB_TOP)
    holes = [((k - 1) * P + x, y, d) for k in range(T_KEYS) for (x, y, d) in PT.MX_HOLES]
    holes += [(x, y, 1.0) for (x, y) in T_WIRE_PADS]
    return pcb_holes(body, holes, Z_PCB, Z_PCB_TOP)


def thumb_parts():
    sw = union(Pos((k - 1) * P, 0, 0) * PT.mx_switch(Z_PCB_TOP, Z_PLATE_TOP) for k in range(T_KEYS))
    caps = union(Pos((k - 1) * P, 0, 0) * PT.keycap(Z_PLATE_TOP) for k in range(T_KEYS))
    return [
        Part("thumb", thumb_sled(), (0.62, 0.70, 0.80), "列・親指の台"),
        Part("thumb_pcb", thumb_pcb(), (0.10, 0.42, 0.25), "基板"),
        Part("thumb_diodes", diodes([((k - 1) * P, -6.0) for k in range(T_KEYS)]), (0.15, 0.15, 0.15), "基板"),
        Part("thumb_switches", sw, (0.35, 0.35, 0.38), "スイッチ"),
        Part("thumb_caps", caps, (0.93, 0.93, 0.90), "キーキャップ"),
    ]


# ---- 配置 -----------------------------------------------------------------------------------------
MARGIN = 2.0               # 外形と、動く部品の届く範囲とのあいだ
X0 = 4.0
COL_X = [X0 + 0.3 + W / 2 + i * P for i in range(5)]
# 親指の電線の溝は、人差し指の列の電線の溝と、内側の列のネジのあいだを通す
T_GROOVE_X = (COL_X[3] + WIRE_PAD_X + GROOVE_HW + COL_X[4] + COL_SCREW_X - CB_W / 2) / 2
THUMB_X = T_GROOVE_X - T_PAD_X
THUMB_GAP = 1.5
ROT_DROP = 7.0             # 親指を回したときに角が上下へ動く分


def layout():
    t_x0 = THUMB_X - T_W / 2 - THUMB_TRAVEL_X
    t_x1 = THUMB_X + T_W / 2 + THUMB_TRAVEL_X
    over = [i for i in range(5) if COL_X[i] + W / 2 > t_x0 and COL_X[i] - W / 2 < t_x1]
    low = min(STAGGER[i] for i in over)
    thumb_y = MARGIN + T_D / 2 + TRAVEL + ROT_DROP
    y_mid = thumb_y + T_D / 2 + TRAVEL + ROT_DROP + THUMB_GAP + TRAVEL + LS / 2 - low
    return thumb_y, y_mid


THUMB_Y, Y_MID = layout()


def col_y(i):
    return Y_MID + STAGGER[i]


BAND_Y0, BAND_Y1 = Y_MID - 15.0, Y_MID - 2.0
BAY = (COL_X[4] + W / 2 + 1.0, COL_X[4] + W / 2 + 47.0)
BAY_Y0 = Y_MID - 1.0
BAY_Y1 = BAY_Y0 + 46.0
BAY_C = ((BAY[0] + BAY[1]) / 2, (BAY_Y0 + BAY_Y1) / 2)
Z_BAY = Z0 + 7.0
TOP_Y = BAY_Y1 + 0.5                       # 外形の奥の辺（Pico の USB を合わせる）
PICO_C = (BAY_C[0] + 1.0, TOP_Y - 0.5 - 26.8)
HUB = (PICO_C[0] - 14.0, PICO_C[0] + 14.0, BAND_Y0 - 1.0, TOP_Y - 0.5)
LCD_HOLES = [(BAY_C[0] + sx * 13.5, BAY_C[1] + sy * (43.72 / 2 - 2.5)) for sx in (-1, 1) for sy in (-1, 1)]


def bay_screw_points():
    x0, x1 = BAY
    return [(x0 + 4, BAY_Y0 + 4), (x1 - 4, BAY_Y0 + 4), (x0 + 4, BAY_Y1 - 4), (x1 - 4, BAY_Y1 - 4)]


def column_screw_points(i):
    return [(COL_X[i] + COL_SCREW_X, col_y(i) + e * (KEY / 2 + END / 2)) for e in (-1, 1)]


def thumb_screw_x():
    return [THUMB_X - T_SLOT_X, THUMB_X + T_SLOT_X]


def outline():
    """動く部品の届く範囲を全部含み、角を丸めた外形（2D）。"""
    rects = []
    for i in range(5):
        y0 = col_y(i) - LS / 2 - TRAVEL - MARGIN
        y1 = col_y(i) + LS / 2 + TRAVEL + MARGIN
        x0 = COL_X[i] - P / 2 - (MARGIN if i == 0 else 0)
        rects.append((x0, COL_X[i] + P / 2, y0, y1))
    rects.append((THUMB_X - T_W / 2 - THUMB_TRAVEL_X - MARGIN, THUMB_X + T_W / 2 + THUMB_TRAVEL_X + MARGIN,
                  THUMB_Y - T_D / 2 - TRAVEL - ROT_DROP - MARGIN + 2.0, THUMB_Y + T_D / 2 + TRAVEL + ROT_DROP))
    rects.append((BAY[0] - 1.0, BAY[1] + MARGIN, HUB[2] - MARGIN, TOP_Y))
    face = None
    for (x0, x1, y0, y1) in rects:
        r = Pos((x0 + x1) / 2, (y0 + y1) / 2) * Rectangle(x1 - x0, y1 - y0)
        face = r if face is None else face + r
    face = offset(offset(face, 4.0, kind=Kind.ARC), -4.0, kind=Kind.ARC)    # 入り隅を丸める
    face = offset(offset(face, -3.0, kind=Kind.ARC), 3.0, kind=Kind.ARC)    # 出隅を丸める
    return face


def base_plate() -> Shape:
    s = extrude(outline(), BASE_T)
    for i in range(5):     # 列のネジ: 底の座ぐり付きの長穴（y 向き）
        for (x, y) in column_screw_points(i):
            s -= slot_y(x, y, CB_W, SLOT_LEN + 2.0, -0.01, CB_D)
            s -= slot_y(x, y, SLOT_W, SLOT_LEN, CB_D - 0.01, BASE_T + 0.01)
    for x in thumb_screw_x():   # 親指のネジ: 底の座ぐり付きの長穴（x 向き）
        ln = 2 * (THUMB_TRAVEL_X + 2.5) + SLOT_W
        s -= slot_x(x, THUMB_Y, CB_W, ln + 2.0, -0.01, CB_D)
        s -= slot_x(x, THUMB_Y, SLOT_W, ln, CB_D - 0.01, BASE_T + 0.01)
    for (x, y) in bay_screw_points():   # モジュールの台のインサート
        s -= cyl(x, y, BASE_T - 3.2, BASE_T + 0.01, 3.2) + cyl(x, y, BASE_T - 4.2, BASE_T - 3.19, 2.4)
    # 電線の溝: 列ごとの縦の溝 → x 向きの帯 → Pico の基板の下まで
    for i in range(5):
        x = COL_X[i] + WIRE_PAD_X
        y_lo = col_y(i) + WIRE_PAD_Y - TRAVEL - 1.5
        y_hi = max(col_y(i) + WIRE_PAD_Y + TRAVEL + 1.5, BAND_Y0 + 1)
        s -= box(x - GROOVE_HW, x + GROOVE_HW, min(y_lo, BAND_Y0), y_hi, GROOVE_Z, BASE_T + 0.01)
    s -= box(COL_X[0] + WIRE_PAD_X - GROOVE_HW, HUB[0] + 4.0, BAND_Y0, BAND_Y1, GROOVE_Z, BASE_T + 0.01)
    # 親指: 電線が動く範囲のくぼみ → 縦の溝 → 帯
    px = THUMB_X + T_PAD_X
    pw = THUMB_TRAVEL_X + 2.5 + 1.5
    ph = 2.0 + TRAVEL + 1.7 + 1.5
    s -= box(px - pw, px + pw, THUMB_Y - ph, THUMB_Y + ph, GROOVE_Z, BASE_T + 0.01)
    s -= box(T_GROOVE_X - GROOVE_HW, T_GROOVE_X + GROOVE_HW, THUMB_Y, BAND_Y0 + 1.0, GROOVE_Z, BASE_T + 0.01)
    return s


def bay_plate() -> Shape:
    posts = union(cyl(x, y, BASE_T, Z_BAY, 6.0) for (x, y) in bay_screw_points())
    plate = box(BAY[0], BAY[1], BAY_Y0, BAY_Y1, Z_BAY, Z_BAY + 2.0)
    plate -= box(BAY_C[0] - 11.0, BAY_C[0] + 11.0, BAY_C[1] + 43.72 / 2 - 4.0, BAY_C[1] + 43.72 / 2 - 0.8, Z_BAY - 0.01, Z_BAY + 2.01)
    for (x, y) in bay_screw_points():
        plate -= cyl(x, y, Z_BAY - 0.01, Z_BAY + 2.01, 2.4)
    return posts + plate


def base_parts(module: str):
    out = [
        Part("base", base_plate(), (0.80, 0.83, 0.80), "底板"),
        Part("inserts", union(Pos(x, y, BASE_T - 3.0) * PT.insert_m2() for (x, y) in bay_screw_points()), (0.80, 0.62, 0.25), "ネジ"),
        Part("bay", bay_plate(), (0.85, 0.80, 0.70), "モジュール"),
        Part("hub", box(HUB[0], HUB[1], HUB[2], HUB[3], BASE_T, BASE_T + 1.6), (0.10, 0.42, 0.25), "Pico"),
        Part("pico", Pos(PICO_C[0], PICO_C[1], BASE_T + 1.6) * PT.pico(), (0.15, 0.50, 0.30), "Pico"),
    ]
    if module == "pad":
        out.append(Part("trackpad", Pos(BAY_C[0], BAY_C[1], Z_BAY + 2.0) * PT.trackpad(), (0.20, 0.20, 0.23), "モジュール"))
    else:
        z = Z_BAY + 2.0 + 5.0
        out.append(Part("spacers", union(cyl(x, y, Z_BAY + 2.0, z, 4.0) - cyl(x, y, Z_BAY + 1.99, z + 0.01, 2.0) for (x, y) in LCD_HOLES),
                        (0.92, 0.92, 0.92), "モジュール"))
        out.append(Part("lcd", Pos(BAY_C[0], BAY_C[1], z) * PT.lcd_module(), (0.15, 0.30, 0.60), "モジュール"))
    return out


# ---- 置き方 ---------------------------------------------------------------------------------------
def thumb_pose(dx: float, dy: float, ang: float):
    """ネジは底板の x 向きの長穴（y = THUMB_Y）の中で、台の y 向きの溝の中心線との交点にある。t は溝の中心からの位置。"""
    a = math.radians(ang)
    cx, cy = THUMB_X + dx, THUMB_Y + dy
    screws = []
    for sx in (-1, 1):
        px = cx + sx * T_SLOT_X * math.cos(a)
        py = cy + sx * T_SLOT_X * math.sin(a)
        t = (THUMB_Y - py) / math.cos(a)
        screws.append((px - t * math.sin(a), THUMB_Y, t))
    return (cx, cy, ang), screws


def bottom_screw(x, y, length):
    """裏から締めるネジ。頭は底の座ぐりの中（頭の座面が z = CB_D）。"""
    return Pos(x, y, CB_D) * Rot(180, 0, 0) * PT.screw_m2(length)


def thumb_fix_parts(screws, ang=0.0):
    """ナットは平らな面を台の溝の壁に向ける（台と一緒に回る）。"""
    return [
        Part("thumb_screws", union(bottom_screw(x, y, SCREW_LEN + 2.0) for (x, y, _t) in screws), (0.55, 0.55, 0.58), "ネジ"),
        Part("thumb_nuts", union(Pos(x, y, T_NUT_Z + 0.2) * Rot(0, 0, ang + 30) * PT.hex_nut_m2() for (x, y, _t) in screws), (0.70, 0.70, 0.72), "ネジ"),
    ]


def col_screws(i, dy):
    return union(bottom_screw(COL_X[i] + COL_SCREW_X, col_y(i) + dy + e * (KEY / 2 + END / 2), SCREW_LEN) for e in (-1, 1))


WIRE_D = 0.9


def cable_paths(col_dy, thumb):
    """列: 穴から真下へ → 溝の底 → 帯の自分の筋へ（y）→ Pico の基板へ（x）→ 基板の上へ。"""
    paths = []
    z_under = Z_PCB - 0.5
    lanes_y = [BAND_Y0 + 2.3 + k * 4.3 for k in range(3)]

    def zl(j):
        return GROOVE_Z + 0.05 + WIRE_D / 2 + (j // 3) * (WIRE_D + 0.1)
    for i in range(5):
        x = COL_X[i] + WIRE_PAD_X
        y = col_y(i) + col_dy[i] + WIRE_PAD_Y
        lane, z = lanes_y[i % 3], zl(i)
        paths.append([(x, y, Z_PCB_TOP + 0.5), (x, y, z_under), (x, y, z), (x, lane, z), (HUB[0] - 1.0, lane, z),
                      (HUB[0] + 1.5, lane, BASE_T + 1.6 + WIRE_D / 2)])
    (cx, cy, a), _ = thumb_pose(*thumb)
    ar = math.radians(a)
    px = cx + T_PAD_X * math.cos(ar)
    py = cy + T_PAD_X * math.sin(ar)
    lane, z = lanes_y[5 % 3], zl(5)
    paths.append([(px, py, Z_PCB_TOP + 0.5), (px, py, z_under), (px, py, z), (T_GROOVE_X, py, z), (T_GROOVE_X, lane, z),
                  (HUB[0] - 1.0, lane, z), (HUB[0] + 1.5, lane, BASE_T + 1.6 + WIRE_D / 2)])
    return paths


def cables(col_dy, thumb) -> list:
    return [Part("cables", PT.wires(p, d=WIRE_D), (0.85, 0.22, 0.20), "ケーブル") for p in cable_paths(col_dy, thumb)]


POSES = {
    "初期位置": dict(col=[0] * 5, thumb=(0, 0, 0)),
    "列を全部いちばん上": dict(col=[TRAVEL] * 5, thumb=(0, 0, 0)),
    "列を全部いちばん下・親指をいちばん上": dict(col=[-TRAVEL] * 5, thumb=(0, TRAVEL, 0)),
    "列を互い違い": dict(col=[TRAVEL, -TRAVEL, TRAVEL, -TRAVEL, TRAVEL], thumb=(0, 0, 0)),
    "親指を左いっぱい・上": dict(col=[-TRAVEL] * 5, thumb=(-THUMB_TRAVEL_X, TRAVEL, 0)),
    "親指を右いっぱい・上": dict(col=[-TRAVEL] * 5, thumb=(THUMB_TRAVEL_X, TRAVEL, 0)),
    "親指を右回り 8°": dict(col=[-TRAVEL] * 5, thumb=(0, 0, -8.0)),
    "親指を左回り 8°": dict(col=[-TRAVEL] * 5, thumb=(0, 0, 8.0)),
    "親指を左下いっぱい": dict(col=[0] * 5, thumb=(-THUMB_TRAVEL_X, -TRAVEL, 0)),
}


def col_loc(i, dy):
    return Location((COL_X[i], col_y(i) + dy, 0))


def thumb_loc(thumb):
    (cx, cy, a), _ = thumb_pose(*thumb)
    return Pos(cx, cy, 0) * Rot(0, 0, a)


def world_parts(spec, module, local_cols, local_thumb):
    out = [("base", p) for p in base_parts(module)]
    for i in range(5):
        loc = col_loc(i, spec["col"][i])
        out += [(f"col{i}", Part(p.name, loc * p.shape, p.color, p.category)) for p in local_cols]
        out.append((f"col{i}", Part("col_screws", col_screws(i, spec["col"][i]), (0.55, 0.55, 0.58), "ネジ")))
    tl = thumb_loc(spec["thumb"])
    out += [("thumb", Part(p.name, tl * p.shape, p.color, p.category)) for p in local_thumb]
    _, screws = thumb_pose(*spec["thumb"])
    out += [("thumb_fix", p) for p in thumb_fix_parts(screws, spec["thumb"][2])]
    out += [("cables", c) for c in cables(spec["col"], spec["thumb"])]
    return out, screws


def vol(a: Shape, b: Shape) -> float:
    A, B = a.bounding_box(), b.bounding_box()
    if (A.max.X <= B.min.X or B.max.X <= A.min.X or A.max.Y <= B.min.Y or B.max.Y <= A.min.Y
            or A.max.Z <= B.min.Z or B.max.Z <= A.min.Z):
        return 0.0
    i = a & b
    return float(i.volume) if i else 0.0


def unit_label(u: str) -> str:
    if u.startswith("col"):
        return NAMES[int(u[3:])] + "の列"
    return {"base": "底板の側", "thumb": "親指", "thumb_fix": "親指のネジ", "cables": "ケーブル"}[u]


def pair_hits(items, same_unit: bool, only=None):
    hits = []
    for ai in range(len(items)):
        for bi in range(ai + 1, len(items)):
            (ua, pa), (ub, pb) = items[ai], items[bi]
            if (ua == ub) != same_unit or (ua == ub == "cables"):
                continue
            if only and only not in (pa.name, pb.name):
                continue
            if frozenset([pa.name, pb.name]) in ALLOWED:
                continue
            v = vol(pa.shape, pb.shape)
            if v > 1e-3:
                hits.append((f"{unit_label(ua)}:{pa.category}（{pa.name}）", f"{unit_label(ub)}:{pb.category}（{pb.name}）", round(v, 3)))
    return hits


def check_rigid(local_cols, local_thumb, module):
    items = [("col0", p) for p in local_cols] + [("thumb", p) for p in local_thumb] + [("base", p) for p in base_parts(module)]
    return pair_hits(items, same_unit=True)


def check(spec, module, local_cols, local_thumb):
    items, screws = world_parts(spec, module, local_cols, local_thumb)
    hits = []
    for (_x, _y, t) in screws:
        if abs(t) > TRAVEL + 1e-6:
            hits.append(("親指のネジ", "台の溝の端", round(abs(t) - TRAVEL, 2)))
    for k, (x, _y, _t) in enumerate(screws):
        if abs(x - thumb_screw_x()[k]) > THUMB_TRAVEL_X + 2.5 + 1e-6:
            hits.append(("親指のネジ", "底板の長穴の端", round(abs(x - thumb_screw_x()[k]) - THUMB_TRAVEL_X - 2.5, 2)))
    # 列のネジは、同じ列のまとまりの中でも長穴の中の位置で変わるので、置き方ごとに同じ列の部品とも測る
    cols = [(u, p) for (u, p) in items if u.startswith("col")]
    return items, hits + pair_hits(items, same_unit=False) + pair_hits(cols, same_unit=True, only="col_screws")


def size():
    b = outline().bounding_box()
    return round(b.max.X - b.min.X, 1), round(b.max.Y - b.min.Y, 1)


def main():
    local_cols, local_thumb = column_parts(), thumb_parts()
    print("外形の大きさ", size(), flush=True)
    for module in ("pad", "lcd"):
        t = time.time()
        print("まとまりの中", module, check_rigid(local_cols, local_thumb, module) or "ぶつかりなし", f"{time.time() - t:.0f} 秒", flush=True)
    for name, spec in POSES.items():
        t = time.time()
        _, hits = check(spec, "pad", local_cols, local_thumb)
        print(name, hits or "ぶつかりなし", f"{time.time() - t:.0f} 秒", flush=True)


if __name__ == "__main__":
    main()
