#!/usr/bin/env python3
"""ズレを変えられる分割キーボード（片手 5 列 × 3 段 + 親指 3）を組み、ぶつかりを確かめる。

  .venv/bin/python adjsplit/scripts/assembly.py

形は Corne を見本にする。列と親指の台の上の面がそのまま表になる（列の上にカバーは掛けない）。
カバーは、マイコンとモジュールの区画と、親指の左右の切り欠きを埋める板だけで、上の面を台の上の面にそろえる。
列はいちばん下から上へだけ動かし（親指がすぐ下にあるため）、親指は左右に動かす。動かすと外形からはみ出してよい。
列の台と扇形の親指の台は、底板の裏の長穴から、キーとキーのあいだの真下のインサートへネジで締める（調整は裏返して緩める）。
電線は基板に直接はんだ付けし、台の開いた底から下ろして、底板の中の溝をマイコン（XIAO nRF52840 Plus、無線）まで通す。

座標は mm。x は右（左手の小指 → 人差し指）、y は奥、z は上。底板の下面が z = 0。
全部の部品の組み合わせ（一緒に動く部品の中も含む）で共通部分の体積を測り、作りとして触れる組み合わせ
（ALLOWED）以外で 0 を超えたものを「ぶつかり」とする。部品の形は parts.py。
"""
from __future__ import annotations

import functools
import math
import sys
import time
from dataclasses import dataclass
from pathlib import Path

from build123d import Circle, Kind, Location, Polygon, Pos, Rectangle, Rot, Shape, extrude, offset

sys.path.insert(0, str(Path(__file__).resolve().parent))
import parts as PT  # noqa: E402
from parts import box, cyl  # noqa: E402

# ---- 寸法 ----------------------------------------------------------------------------------------
P = 19.05
KEY = 3 * P
END = 1.2                  # 列の両端は壁だけ
COL_SCREW_Y = P / 2        # 列のネジは 1 本: 真ん中の段と下の段の境目の真下（y = -COL_SCREW_Y）
# 回り止め: 上の段と真ん中の段の境目の梁を上へ伸ばし、その下の突起が底板の溝を滑る（ネジの軸と突起の 2 か所で横のずれを止める）
KEY_Y0, KEY_Y1 = P / 2 - 2.4 + 0.5, P - 0.9 - 0.3 - 0.8      # 突起の y（上の段のスイッチの脚 φ1.8 の手前まで）
KEY_W, KEY_H = 2.4, 1.4    # 突起の幅と、台の底から下へ出る高さ
KEY_CLR = 0.2              # 突起と溝のすき間（片側）
LS = KEY + 2 * END
GAP = 0.6
W = P - GAP
COL_UP = 12.0              # 列は、いちばん下（ふだんの位置）から上へだけ 12 動かす

BASE_T = 5.0
Z0 = BASE_T
WALL = 1.2
PLATE_T = 1.5
Z_PLATE_TOP = Z0 + 11.6
Z_PCB = Z_PLATE_TOP - 5.0 - 1.6
PCB_T = 1.6
Z_PCB_TOP = Z_PCB + PCB_T

# カバー（区画と埋める板）: 上の面を台の上の面にそろえ、厚さ 2.0
Z_COV1 = Z_PLATE_TOP
Z_COV0 = Z_COV1 - 2.0
HOUSING_HALF = 7.8 + 0.4
# 親指の左右の張り出し（カバーの下を動く低い板。親指を動かしても、すき間から底板が見えないように）
Z_WING1 = Z_COV0 - 0.3
Z_WING0 = Z_WING1 - 1.6

# 底板の裏から締めるネジ
CB_D = 1.6
SLOT_W, SLOT_LEN = 2.4, COL_UP + 2.2
CB_W = 4.4
SCREW_LEN = 6.0
COL_SCREW_X = -5.5
WIRE_PAD_X = 1.5
WIRE_PAD_Y = -10.0

GROOVE_Z = BASE_T - 2.2
GROOVE_HW = 2.6

STAGGER = [-9.0, -2.0, 0.0, -3.0, -5.0]   # 初期のズレ（仮の値）
NAMES = ["小指", "薬指", "中指", "人差し指", "内側"]

# 親指: 3 キーを 12° ずつ回して、内側へ下がる扇形に並べる。真ん中のキーが原点
FAN = 12.0
T_KEYS = 3
T_END = 0.0                # 両端の塊は無し（ネジはキーとキーのあいだの真下）
T_SIDE = 6.0               # 親指は左右に ±6 動かす
T_LIP = 0.0                # 手前の張り出しは無し
T_D = P + 0.45
T_END_D = T_D              # 両端の塊の奥行き（キーと同じ。扇形に沿う）
T_CH = 6.0                 # 台の溝の中でネジが動ける量（±）。溝は台全体の向き（真ん中のキー）にそろえる
T_SLOT_LEN = 2 * T_CH + 2.2
T_ANG = [0.0, -FAN, -2 * FAN]


def _fan_centers():
    c = [(0.0, 0.0)]
    for i in range(1, T_KEYS):
        a = math.radians((T_ANG[i - 1] + T_ANG[i]) / 2)
        c.append((c[-1][0] + P * math.cos(a), c[-1][1] + P * math.sin(a)))
    return [(x - c[1][0], y - c[1][1]) for (x, y) in c]


T_CENTERS = _fan_centers()


def rot2(x, y, deg):
    a = math.radians(deg)
    return x * math.cos(a) - y * math.sin(a), x * math.sin(a) + y * math.cos(a)


def key_frame(i, x, y):
    """親指の i 番目のキーの座標 (x, y) を、親指の台の座標へ。"""
    dx, dy = rot2(x, y, T_ANG[i])
    return T_CENTERS[i][0] + dx, T_CENTERS[i][1] + dy


# 両端の塊（ナットの溝）の中心と、溝の向き（台の座標）
_TJ0 = [((T_CENTERS[i][0] + T_CENTERS[i + 1][0]) / 2, (T_CENTERS[i][1] + T_CENTERS[i + 1][1]) / 2) for i in range(T_KEYS - 1)]
T_SCREW_Y = sum(y for (_x, y) in _TJ0) / len(_TJ0)   # 2 本のネジを前後で同じ位置にそろえ、底板の 1 本の溝に通す


def _along_beam(i, x, y):
    """境目の梁 i の中心 (x, y) から、梁の長い向きに沿って y = T_SCREW_Y まで動かした点。"""
    a = math.radians((T_ANG[i] + T_ANG[i + 1]) / 2)
    t = (T_SCREW_Y - y) / math.cos(a)
    return (x - t * math.sin(a), T_SCREW_Y)


T_JOINTS = [_along_beam(i, x, y) for i, (x, y) in enumerate(_TJ0)]
# 電線の穴: 1 個目と 2 個目のキーのあいだ
# 電線の穴: 真ん中のキーの奥側（スイッチの足より奥、壁より手前）
T_PAD_C = (WIRE_PAD_X, 6.6)        # スイッチの足（奥 5.83）と、基板の棚（奥 7.55 から）のあいだ

UNVERIFIED = {
    "MX スイッチ": "全高 18.5・幅 15.63 は Cherry のデータシート。プレート上面から基板上面 5.0、上のハウジング 6.6、軸の先端 11.6、ピン 3.3 は一般的な値",
    "キーキャップ": "DSA の一般的な形（下 18.2 角、上 12.7 角、高さ 7.6）",
    "トラックパッド": "Azoteq TPS43（縦向き）の 40.3 × 43.3 と厚さ 2.03 は資料どおり。裏の部品は仮の値",
        "M2 のなべネジ（× 5・× 6・× 8）": "秋月での扱いは未確認",
    "1.9 インチ液晶": "Waveshare 1.9inch Touch LCD。外形 28.8 × 52.36 は資料どおり。厚さ 4.0 と裏の様子は仮の値",
    "マイコン": "XIAO nRF52840 Plus。21 × 17.8 は資料どおり。部品の高さと USB-C の寸法は一般的な値",
    "電池": "3.7 V のリチウムポリマー電池。30 × 20 × 4.5 は仮の大きさで、買う物は未定",
}


@dataclass
class Part:
    name: str
    shape: Shape
    color: tuple
    category: str


ALLOWED = {frozenset(p) for p in [
    ("col_screws", "col_inserts"), ("bay_inserts", "posts"), ("thumb_screws", "thumb_inserts"),
    ("cover_screws", "posts"), ("cover_screws", "post_inserts"), ("cover_screws", "cover"), ("post_inserts", "posts"),
    ("switches", "pcb"), ("diodes", "pcb"), ("thumb_switches", "thumb_pcb"), ("thumb_diodes", "thumb_pcb"),
    ("cables", "pcb"), ("cables", "thumb_pcb"), ("cables", "hub"),
    ("xiao", "hub"), ("hub", "base"), ("riser", "bay"), ("riser", "trackpad"), ("spacers", "bay"), ("spacers", "lcd"), ("col_inserts", "sled"),
    ("posts", "bay"), ("posts", "cover"), ("posts", "base"), ("bay_inserts", "base"),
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
    return union(Pos(x, y, Z_PCB) * Rot(0, 0, a) * d for (x, y, a) in positions)


WIRE_PADS = [(WIRE_PAD_X + (k - 1.5) * 1.0, WIRE_PAD_Y) for k in range(4)]


# ---- 列（中心が原点） -----------------------------------------------------------------------------
def column_sled() -> Shape:
    s = box(-W / 2, W / 2, -LS / 2, LS / 2, Z0, Z_PLATE_TOP)
    s -= box(-W / 2 + WALL, W / 2 - WALL, -KEY / 2, KEY / 2, Z0 - 0.01, Z_PLATE_TOP - PLATE_T)
    for sx in (-1, 1):
        x_in = sx * (W / 2 - WALL)
        s += box(min(x_in, x_in - sx * 1.0), max(x_in, x_in - sx * 1.0), -KEY / 2, KEY / 2, Z_PCB - 1.0, Z_PCB)
    for r in (-1, 0, 1):
        s -= box(-7.0, 7.0, r * P - 7.0, r * P + 7.0, Z_PLATE_TOP - PLATE_T - 0.01, Z_PLATE_TOP + 0.01)
    # キーとキーのあいだの真下に、左の壁から渡した梁（基板も載る）。電線の穴（x 0〜3）とダイオード（x 0 付近）は避ける
    y = -COL_SCREW_Y      # 下の梁: インサート
    s += box(-W / 2 + WALL - 0.01, -2.5, y - 2.4, y + 2.4, Z0, Z_PCB)
    s -= cyl(COL_SCREW_X, y, Z0 - 0.01, Z0 + 3.2, 3.2) + cyl(COL_SCREW_X, y, Z0 + 3.19, Z0 + 4.5, 2.4)
    # 上の梁: 上の段のスイッチの脚の手前まで伸ばし、下に回り止めの突起
    s += box(-W / 2 + WALL - 0.01, -2.5, COL_SCREW_Y - 2.4, KEY_Y1 + 0.5, Z0, Z_PCB)
    s += box(COL_SCREW_X - KEY_W / 2, COL_SCREW_X + KEY_W / 2, KEY_Y0, KEY_Y1, Z0 - KEY_H, Z0 + 0.01)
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
    ins = Pos(COL_SCREW_X, -COL_SCREW_Y, Z0) * PT.insert_m2()
    return [
        Part("sled", column_sled(), (0.30, 0.32, 0.36), "列・親指の台"),
        Part("col_inserts", ins, (0.80, 0.62, 0.25), "ネジ"),
        Part("pcb", column_pcb(), (0.10, 0.42, 0.25), "基板"),
        Part("diodes", diodes([(0, r * P - 6.0, 0) for r in (-1, 0, 1)]), (0.15, 0.15, 0.15), "基板"),
        Part("switches", sw, (0.35, 0.35, 0.38), "スイッチ"),
        Part("caps", caps, (0.93, 0.93, 0.90), "キーキャップ"),
    ]


# ---- 親指（扇形。真ん中のキーが原点） -------------------------------------------------------------
T_NUT_Z = Z0 + 1.2


def placed(i, shape):
    """i 番目のキーの座標で作った形を、台の座標へ置く。"""
    return Pos(T_CENTERS[i][0], T_CENTERS[i][1], 0) * Rot(0, 0, T_ANG[i]) * shape


def joint(i, shape):
    """i 番目と i+1 番目のキーの境目（2 つの中心の中点、角度は 2 つの平均）に置く。"""
    x = (T_CENTERS[i][0] + T_CENTERS[i + 1][0]) / 2
    y = (T_CENTERS[i][1] + T_CENTERS[i + 1][1]) / 2
    return Pos(x, y, 0) * Rot(0, 0, (T_ANG[i] + T_ANG[i + 1]) / 2) * shape


def convex_hull(points):
    pts = sorted(set((round(x, 4), round(y, 4)) for x, y in points))

    def cross(o, a, b):
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])
    lo, hi = [], []
    for p in pts:
        while len(lo) >= 2 and cross(lo[-2], lo[-1], p) <= 0:
            lo.pop()
        lo.append(p)
    for p in reversed(pts):
        while len(hi) >= 2 and cross(hi[-2], hi[-1], p) <= 0:
            hi.pop()
        hi.append(p)
    return lo[:-1] + hi[:-1]


def thumb_outline_pts():
    pts = []
    for i in range(T_KEYS):
        for (x, y) in [(-P / 2, -T_D / 2 - T_LIP), (P / 2, -T_D / 2 - T_LIP), (P / 2, T_D / 2), (-P / 2, T_D / 2)]:
            pts.append(key_frame(i, x, y))
    for (x, y) in [(-P / 2 - T_END, -T_END_D / 2), (-P / 2 - T_END, T_END_D / 2), (-P / 2, -T_END_D / 2), (-P / 2, T_END_D / 2)]:
        pts.append(key_frame(0, x, y))
    for (x, y) in [(P / 2 + T_END, -T_END_D / 2), (P / 2 + T_END, T_END_D / 2), (P / 2, -T_END_D / 2), (P / 2, T_END_D / 2)]:
        pts.append(key_frame(2, x, y))
    # 凸包
    pts = sorted(set((round(x, 4), round(y, 4)) for x, y in pts))
    def cross(o, a, b):
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])
    lo, hi = [], []
    for p in pts:
        while len(lo) >= 2 and cross(lo[-2], lo[-1], p) <= 0:
            lo.pop()
        lo.append(p)
    for p in reversed(pts):
        while len(hi) >= 2 and cross(hi[-2], hi[-1], p) <= 0:
            hi.pop()
        hi.append(p)
    return lo[:-1] + hi[:-1]


def thumb_sled() -> Shape:
    s = extrude(Polygon(*thumb_outline_pts(), align=None), Z_PLATE_TOP - Z0).moved(Location((0, 0, Z0)))
    for i in range(T_KEYS):
        x0 = -P / 2 - (0.01 if i > 0 else 0.0)     # キーとキーのあいだは仕切らない（電線が通る）
        x1 = P / 2 + (0.01 if i < T_KEYS - 1 else 0.0)
        s -= placed(i, box(x0, x1, -T_D / 2 + WALL, T_D / 2 - WALL, Z0 - 0.01, Z_PLATE_TOP - PLATE_T))
        s -= placed(i, box(-7.0, 7.0, -7.0, 7.0, Z_PLATE_TOP - PLATE_T - 0.01, Z_PLATE_TOP + 0.01))
    for i in range(T_KEYS - 1):   # キーとキーの境目のくさび形の肉も除く
        s -= joint(i, box(-3.0, 3.0, -T_D / 2 + WALL, T_D / 2 - WALL, Z0 - 0.01, Z_PLATE_TOP - PLATE_T))
    for i in range(T_KEYS):   # 基板を載せる棚（手前と奥）
        for sy in (-1, 1):
            y_in = sy * (T_D / 2 - WALL)
            s += placed(i, box(-P / 2 + WALL / 2, P / 2 - WALL / 2, min(y_in, y_in - sy * 1.0), max(y_in, y_in - sy * 1.0), Z_PCB - 1.0, Z_PCB))
    # 手前の張り出し（親指を下げたとき、カバーの穴の奥の底板が見えないように）: 中は空けて、手前の壁だけ残す
    for i in range(T_KEYS if T_LIP > 0 else 0):
        s -= placed(i, box(-P / 2 - 0.01, P / 2 + 0.01, -T_D / 2 - T_LIP + WALL, -T_D / 2 + WALL + 0.01, Z0 - 0.01, Z_PLATE_TOP - PLATE_T))
    # キーとキーのあいだの真下: 手前の壁から奥の壁まで渡した梁に、下からインサートを入れる（基板も載る）
    for i in range(T_KEYS - 1):
        s += joint(i, box(-3.0, 3.0, -T_D / 2 + WALL - 0.01, T_D / 2 - WALL + 0.01, Z0, Z_PCB))
    for (x, y) in T_JOINTS:
        s -= cyl(x, y, Z0 - 0.01, Z0 + 3.2, 3.2) + cyl(x, y, Z0 + 3.19, Z0 + 4.5, 2.4)
    for wing in thumb_wings():
        s += extrude(Polygon(*wing, align=None), Z_WING1 - Z_WING0).moved(Location((0, 0, Z_WING0)))
    return s


def thumb_wings():
    """左右の低い張り出し（台の座標）。左は 1 個目のキーの左の辺を、右は 3 個目のキーの右の辺を、x の向きに T_SIDE 伸ばした平行四辺形。"""
    l0, l1 = key_frame(0, -P / 2, -T_D / 2), key_frame(0, -P / 2, T_D / 2)
    r0, r1 = key_frame(T_KEYS - 1, P / 2, -T_D / 2), key_frame(T_KEYS - 1, P / 2, T_D / 2)
    left = [(l0[0] - T_SIDE, l0[1]), l0, l1, (l1[0] - T_SIDE, l1[1])]
    right = [r0, (r0[0] + T_SIDE, r0[1]), (r1[0] + T_SIDE, r1[1]), r1]
    return [convex_hull(left), convex_hull(right)]


T_WIRE_PADS = [(T_PAD_C[0] + (k - 1.5) * 1.0, T_PAD_C[1]) for k in range(4)]


def thumb_pcb() -> Shape:
    c = 0.4
    body = union(placed(i, box(-P / 2 + (c if i == 0 else -0.01), P / 2 - (c if i == T_KEYS - 1 else -0.01),
                               -T_D / 2 + WALL + c, T_D / 2 - WALL - c, Z_PCB, Z_PCB_TOP)) for i in range(T_KEYS))
    body += union(joint(i, box(-3.0, 3.0, -T_D / 2 + WALL + c, T_D / 2 - WALL - c, Z_PCB, Z_PCB_TOP)) for i in range(T_KEYS - 1))
    for i in range(T_KEYS):
        for (x, y, d) in PT.MX_HOLES:
            hx, hy = key_frame(i, x, y)
            body -= cyl(hx, hy, Z_PCB - 0.01, Z_PCB_TOP + 0.01, d)
    for (x, y) in T_WIRE_PADS:
        body -= cyl(x, y, Z_PCB - 0.01, Z_PCB_TOP + 0.01, 1.0)
    return body


def thumb_parts():
    sw = union(placed(i, PT.mx_switch(Z_PCB_TOP, Z_PLATE_TOP)) for i in range(T_KEYS))
    caps = union(placed(i, PT.keycap(Z_PLATE_TOP)) for i in range(T_KEYS))
    dio = [(*key_frame(i, 0, -6.0), T_ANG[i]) for i in range(T_KEYS)]
    return [
        Part("thumb", thumb_sled(), (0.30, 0.32, 0.36), "列・親指の台"),
        Part("thumb_pcb", thumb_pcb(), (0.10, 0.42, 0.25), "基板"),
        Part("thumb_inserts", union(Pos(x, y, Z0) * PT.insert_m2() for (x, y) in T_JOINTS), (0.80, 0.62, 0.25), "ネジ"),
        Part("thumb_diodes", diodes(dio), (0.15, 0.15, 0.15), "基板"),
        Part("thumb_switches", sw, (0.35, 0.35, 0.38), "スイッチ"),
        Part("thumb_caps", caps, (0.93, 0.93, 0.90), "キーキャップ"),
    ]


# ---- 配置 -----------------------------------------------------------------------------------------
X0 = 8.0
COL_X = [X0 + 0.3 + W / 2 + i * P for i in range(5)]
Y_MID = 95.0
# 親指: 1 個目のキーを人差し指の列の下に
THUMB_X = COL_X[3] - T_CENTERS[0][0] + 1.0


def col_y(i):
    return Y_MID + STAGGER[i]


def thumb_pose(dx: float, dy: float, ang: float, ty=None):
    """台の置き方と、ネジ（台のインサートに締める。台と一緒に動く）の位置。動かすのは左右（dx）だけ。"""
    ty = THUMB_Y if ty is None else ty
    cx, cy = THUMB_X + dx, ty + dy
    screws = [(cx + rot2(x, y, ang)[0], cy + rot2(x, y, ang)[1], dx, ang) for (x, y) in T_JOINTS]
    return (cx, cy, ang), screws


def thumb_corners(dx, dy, ang, ty):
    (cx, cy, a), _ = thumb_pose(dx, dy, ang, ty)
    return [(cx + rot2(x, y, a)[0], cy + rot2(x, y, a)[1]) for (x, y) in thumb_outline_pts()]


def thumb_reachable(dx, dy, a, ty=None):
    return dy == 0 and a == 0 and -T_SIDE - 1e-6 <= dx <= T_SIDE + 1e-6


THUMB_EXTREMES = [(dx, 0, 0) for dx in (-T_SIDE, 0.0, T_SIDE)]


def top_at(pts, a, b):
    """多角形の、x が a..b の範囲での上の端。範囲に掛からなければ None。"""
    ys = []
    for k in range(len(pts)):
        (ax_, ay), (bx, by) = pts[k], pts[(k + 1) % len(pts)]
        for t in [j / 80 for j in range(81)]:
            x, y = ax_ + (bx - ax_) * t, ay + (by - ay) * t
            if a <= x <= b:
                ys.append(y)
    return max(ys) if ys else None


def _thumb_y():
    """親指を左右どこへ動かしても、真上の列（いちばん下の位置）の台から 1.0 離れる y。"""
    ty = 1e9
    for i in range(5):
        for (dx, dy, a) in THUMB_EXTREMES:
            t = top_at(thumb_corners(dx, dy, a, 0.0), COL_X[i] - W / 2, COL_X[i] + W / 2)
            if t is not None:
                ty = min(ty, col_y(i) - LS / 2 - 1.0 - t)
    return ty


THUMB_Y = _thumb_y()


def thumb_sweep(ty=None):
    """親指の台が左右に動く範囲（張り出しは含まない）。"""
    ty = THUMB_Y if ty is None else ty
    return convex_hull([c for (dx, dy, a) in THUMB_EXTREMES for c in thumb_corners(dx, dy, a, ty)])


# 列からマイコンへの電線の帯: どの列の台の下にも隠れる高さ（いちばん高い列の下の端より上）で、
# 列のネジ（キーのあいだ、上へ COL_UP 動く）の座ぐりより下を通す
BAND_Y1 = min(col_y(i) - COL_SCREW_Y - CB_W / 2 - 0.4 for i in range(5))
BAND_Y0 = max(col_y(i) - LS / 2 for i in range(5)) + 0.8
# マイコンとモジュールの区画: 内側の列の右。モジュールの台は 44 × 54（TPS43 と 1.9 インチ液晶の両方が入る）
BX0 = COL_X[4] + W / 2 + 1.0
BW = 47.0
BAY = (BX0 + 1.5, BX0 + 1.5 + 44.0)
BAY_Y0 = top_at(thumb_sweep(), BAY[0] - 2.0, BX0 + BW) + 2.0
BAY_Y1 = BAY_Y0 + 54.0
BAY_C = ((BAY[0] + BAY[1]) / 2, (BAY_Y0 + BAY_Y1) / 2)
TOP_Y = max(col_y(4) + LS / 2, BAY_Y1 + 2.5)
BLOCK = (BX0, BX0 + BW, BAY_Y0 - 3.0, TOP_Y)
Z_BAY = 10.0               # モジュールの台の板（厚さ 1.6）の下面。マイコン（上面 9.0）と電池（上面 9.5）の上
Z_BAY_TOP = Z_BAY + 1.6
HUB_POCKET = 2.0           # マイコンの基板を落とし込む底板の凹み
Z_HUB = BASE_T - HUB_POCKET
# マイコン: USB-C を区画の右の辺に向ける（外形の辺から USB の口まで 0.3）
XIAO_C = (BLOCK[1] - 0.3 - 1.0 - PT.XIAO_L / 2, BAND_Y1 + 0.5)
HUB = (XIAO_C[0] - PT.XIAO_L / 2 - 4.0, BLOCK[1] - 0.5, XIAO_C[1] - 11.0, XIAO_C[1] + 11.0)
BAT_C = ((BAY[0] + BAY[1]) / 2, HUB[3] + 3.0 + PT.BAT_W / 2)   # 台の柱（左右 3.5 内側）のあいだ
LCD_Z = Z_COV1 - PT.LCD_TOP            # 液晶の基板の下面（表示面がカバーの上面にそろう）
PAD_Z = Z_COV1 - PT.TPS43_T            # トラックパッドの下面（表面がカバーの上面にそろう）
POST_D = 5.4


def bay_post_points():
    """モジュールの台の板を支える柱。電線の帯とマイコンの基板と電池を避ける。"""
    x0, x1 = BAY[0] + 3.5, BAY[1] - 3.5
    return [(x0, BAND_Y1 + 4.5), (x1, HUB[3] + 4.0), (x0, BAY_Y1 - 3.5), (x1, BAY_Y1 - 3.5)]


def column_screw_points(i):
    return [(COL_X[i] + COL_SCREW_X, col_y(i) - COL_SCREW_Y)]


def thumb_screw_default():
    _, sc = thumb_pose(0, 0, 0)
    return sc


def _poly(pts):
    return Polygon(*convex_hull(pts), align=None)


@functools.lru_cache(maxsize=None)
def outline():
    """外形: 列（いちばん下の位置）+ 親指が動く範囲 + 区画 + 親指の左右を埋める所。角どうしをまっすぐつなぎ、なめらかに丸める。"""
    sw = thumb_sweep()
    lowL = min(sw, key=lambda q: (q[0], q[1]))
    lowR = min(sw, key=lambda q: q[1])
    rgt = max(sw, key=lambda q: (q[0], q[1]))
    topL = max([q for q in sw if q[0] < lowL[0] + 0.5], key=lambda q: q[1])
    cols = None
    for i in range(5):
        r = Pos(COL_X[i], col_y(i)) * Rectangle(P, LS)
        cols = r if cols is None else cols + r
    blk = Pos((BLOCK[0] + BLOCK[1]) / 2, (BLOCK[2] + BLOCK[3]) / 2) * Rectangle(BLOCK[1] - BLOCK[0], BLOCK[3] - BLOCK[2])
    # 左: 小指の列の右下の角から、親指が動く範囲の左下の角まで
    left = _poly([(COL_X[0] + P / 2, col_y(0) - LS / 2), (COL_X[1] + P / 2, col_y(1) - LS / 2 + 0.01),
                  (COL_X[2] + P / 2, col_y(2) - LS / 2 + 0.01), topL, lowL])
    # 右: 親指が動く範囲の右下の角から、区画の右下の角まで
    right = _poly([lowR, rgt, (BLOCK[1], BLOCK[2]), (BLOCK[0], BLOCK[2])])
    face = cols + Polygon(*sw, align=None) + blk + left + right
    face = offset(offset(face, 25, kind=Kind.ARC), -25, kind=Kind.ARC)     # 入り隅を大きく丸める
    face = offset(offset(face, -10, kind=Kind.ARC), 10, kind=Kind.ARC)     # 出隅を丸める
    face += cols + Polygon(*sw, align=None)                                 # 丸めで列と親指の範囲を削らない
    face = offset(offset(face, -3, kind=Kind.ARC), 3, kind=Kind.ARC)
    for i in range(5):     # 列の上の段差は丸めない（列が上へ動く所）
        face -= Pos(COL_X[i], col_y(i) + LS / 2 + 50) * Rectangle(P, 100)
    return face


def moving_keepout(extra=0.0):
    """カバーを置けない所: 列が動く範囲と、親指（左右の張り出しを含む）が動く範囲。"""
    k = None
    for i in range(5):
        r = Pos(COL_X[i], col_y(i) + COL_UP / 2) * Rectangle(W + 2 * (0.3 + extra), LS + COL_UP + 2 * (0.3 + extra))
        k = r if k is None else k + r
    k += offset(Polygon(*thumb_sweep(), align=None), 1.5 + extra, kind=Kind.ARC)   # 列とのあいだ（1.0）の細い切れ端も残さない
    return k


def wing_sweep():
    """左右の張り出しが動く範囲（世界座標、カバーの下）。"""
    out = []
    for wing in thumb_wings():
        pts = []
        for (dx, dy, a) in THUMB_EXTREMES:
            (cx, cy, _), _ = thumb_pose(dx, dy, a)
            pts += [(cx + x, cy + y) for (x, y) in wing]
        out.append(convex_hull(pts))
    return out


@functools.lru_cache(maxsize=None)
def cover_pieces():
    """カバーの板（平面）。外形 − 列と親指が動く範囲。細い切れ端は除く。"""
    raw = outline() - moving_keepout()
    keep = []
    for f in raw.faces():
        if f.area < 30.0:          # 細い切れ端（列と親指のあいだなど）は置かない
            continue
        try:
            g = offset(offset(f, -1.0, kind=Kind.ARC), 1.0, kind=Kind.ARC)
            keep += [h for h in g.faces() if h.area >= 30.0]
        except RuntimeError:
            keep.append(f)
    return union(keep)


def _inside(face, x, y):
    from build123d import Vector
    return any(f.is_inside(Vector(x, y, 0)) for f in face.faces())


@functools.lru_cache(maxsize=None)
def cover_posts():
    """カバーを留める柱。カバーの板の中で、ふちから 3.7 以上内側、張り出しが動く範囲・電線の帯・溝・長穴・区画の中の物を避ける。
    板ごとに、なるべく離れた 3 点（小さい板は 2 点）を選ぶ。"""
    pieces = cover_pieces()
    r_need = POST_D / 2 + 1.0
    bad = [Polygon(*w, align=None) for w in wing_sweep()]
    bad = offset(bad[0] + bad[1], POST_D / 2 + 0.8, kind=Kind.ARC)
    rects = [(COL_X[0], HUB[0] + 4.0, BAND_Y0 - 3.5, BAND_Y1 + 3.5),          # 電線の帯
             (BAY[0] - 3.0, BAY[1] + 3.0, BAY_Y0 - 3.0, BAY_Y1 + 3.0)]        # 区画の中（台の柱が受け持つ）
    pad = thumb_pad_world(0)
    rects.append((pad[0] - T_SIDE - 6.0, pad[0] + T_SIDE + 6.0, pad[1] - 6.0, BAND_Y0))   # 親指の電線の溝
    rects.append((HUB[0] - 3.0, HUB[1] + 3.0, HUB[2] - 3.0, HUB[3] + 3.0))                   # マイコンの基板
    tsc = thumb_screw_default()
    rects.append((min(q[0] for q in tsc) - T_SIDE - 4.5, max(q[0] for q in tsc) + T_SIDE + 4.5, tsc[0][1] - 4.5, tsc[0][1] + 4.5))
    out = []
    for f in pieces.faces():
        cand = []
        bb = f.bounding_box()
        x = bb.min.X
        while x <= bb.max.X:
            y = bb.min.Y
            while y <= bb.max.Y:
                if all(_inside(f, x + r_need * math.cos(k * math.pi / 6), y + r_need * math.sin(k * math.pi / 6)) for k in range(12)) \
                        and _inside(f, x, y) and not _inside(bad, x, y) and not any(a <= x <= b and c <= y <= d for (a, b, c, d) in rects):
                    cand.append((x, y))
                y += 1.0
            x += 1.0
        if not cand:
            continue
        n = 4 if f.area > 2000 else 2
        pick = [max(cand, key=lambda q: (q[0] - bb.center().X) ** 2 + (q[1] - bb.center().Y) ** 2)]
        while len(pick) < n:
            pick.append(max(cand, key=lambda q: min(math.dist(q, p) for p in pick)))
        out += [(round(x, 2), round(y, 2)) for (x, y) in pick]
    return out


def thumb_pad_world(dx):
    (cx, cy, a), _ = thumb_pose(dx, 0, 0)
    return (cx + T_PAD_C[0], cy + T_PAD_C[1])


def base_plate() -> Shape:
    s = extrude(outline(), BASE_T)
    for i in range(5):     # 列のネジ: 座ぐり付きの長穴（上へ COL_UP）
        for (x, y) in column_screw_points(i):
            s -= slot_y(x, y + COL_UP / 2, CB_W, SLOT_LEN + 2.0, -0.01, CB_D)
            s -= slot_y(x, y + COL_UP / 2, SLOT_W, SLOT_LEN, CB_D - 0.01, BASE_T + 0.01)
        # 回り止めの溝（上の面から、突起の高さ + 0.2）
        kx = COL_X[i] + COL_SCREW_X
        s -= box(kx - KEY_W / 2 - KEY_CLR, kx + KEY_W / 2 + KEY_CLR, col_y(i) + KEY_Y0 - KEY_CLR, col_y(i) + KEY_Y1 + COL_UP + KEY_CLR,
                 BASE_T - KEY_H - 0.2, BASE_T + 0.01)
    # 親指のネジ: 2 本とも 1 本の溝に通す（左右に ±T_SIDE。2 本が同じ溝にあるので台は回らない）
    tsc = thumb_screw_default()
    tx0, tx1, ty = min(q[0] for q in tsc), max(q[0] for q in tsc), tsc[0][1]
    s -= slot_x((tx0 + tx1) / 2, ty, CB_W, tx1 - tx0 + 2 * T_SIDE + 2.2 + 2.0, -0.01, CB_D)
    s -= slot_x((tx0 + tx1) / 2, ty, SLOT_W, tx1 - tx0 + 2 * T_SIDE + 2.2, CB_D - 0.01, BASE_T + 0.01)
    for (x, y) in bay_post_points() + cover_posts():   # 柱のネジ（底の座ぐりから柱へ）
        s -= cyl(x, y, -0.01, CB_D, 4.4) + cyl(x, y, CB_D - 0.01, BASE_T + 0.01, 2.4)
    # 電線の溝: 列ごとに、電線の穴から帯まで
    for i in range(5):
        x = COL_X[i] + WIRE_PAD_X
        y_hi = col_y(i) + WIRE_PAD_Y + COL_UP + 1.5
        s -= box(x - GROOVE_HW, x + GROOVE_HW, BAND_Y0, y_hi, GROOVE_Z, BASE_T + 0.01)
    s -= box(COL_X[0] + WIRE_PAD_X - GROOVE_HW, HUB[0] + 4.0, BAND_Y0, BAND_Y1, GROOVE_Z, BASE_T + 0.01)
    # 親指: 電線の穴の下を左右に動く分の溝 + 帯までの溝
    px, py = thumb_pad_world(0)
    s -= box(px - T_SIDE - GROOVE_HW, px + T_SIDE + GROOVE_HW, py - GROOVE_HW, py + GROOVE_HW, GROOVE_Z, BASE_T + 0.01)
    s -= box(px - GROOVE_HW, px + GROOVE_HW, py, BAND_Y0 + 1.0, GROOVE_Z, BASE_T + 0.01)
    # マイコンの基板の凹み
    s -= box(HUB[0] - 0.3, HUB[1] + 0.3, HUB[2] - 0.3, HUB[3] + 0.3, Z_HUB, BASE_T + 0.01)
    return s


def posts() -> Shape:
    """カバーの柱は底板の上からカバーの下まで。モジュールの台の柱は台の板の下まで。"""
    out = []
    for (x, y) in cover_posts():
        out.append(cyl(x, y, BASE_T, Z_COV0, POST_D) - cyl(x, y, BASE_T - 0.01, BASE_T + 3.2, 3.2) - cyl(x, y, Z_COV0 - 3.2, Z_COV0 + 0.01, 3.2))
    for (x, y) in bay_post_points():
        out.append(cyl(x, y, BASE_T, Z_BAY, POST_D) - cyl(x, y, BASE_T - 0.01, BASE_T + 3.2, 3.2) - cyl(x, y, Z_BAY - 3.2, Z_BAY + 0.01, 3.2))
    return union(out)


def post_inserts() -> Shape:
    out = []
    for (x, y) in cover_posts():
        out += [Pos(x, y, BASE_T) * PT.insert_m2(), Pos(x, y, Z_COV0 - 3.0) * PT.insert_m2()]
    for (x, y) in bay_post_points():
        out += [Pos(x, y, BASE_T) * PT.insert_m2(), Pos(x, y, Z_BAY - 3.0) * PT.insert_m2()]
    return union(out)


def bay_plate() -> Shape:
    plate = box(BAY[0], BAY[1], BAY_Y0, BAY_Y1, Z_BAY, Z_BAY_TOP)
    for (x, y) in bay_post_points():
        plate -= cyl(x, y, Z_BAY - 0.01, Z_BAY_TOP + 0.01, 2.4)
    return plate


def cover_with_module(module: str) -> Shape:
    from build123d import RectangleRounded
    s = extrude(cover_pieces(), Z_COV1 - Z_COV0).moved(Location((0, 0, Z_COV0)))
    if module == "pad":     # トラックパッドの外形 + 0.2 ずつ
        hole = Pos(*BAY_C) * RectangleRounded(PT.TPS43_W + 0.4, PT.TPS43_H + 0.4, 1.2)
    else:                   # 液晶の外形 + 0.2 ずつ
        hole = Pos(*BAY_C) * Rectangle(PT.LCD19_W + 0.4, PT.LCD19_H + 0.4)
    s -= extrude(hole, 2.2).moved(Location((0, 0, Z_COV0 - 0.1)))
    for (x, y) in cover_posts():   # 皿穴とネジの穴
        s -= cyl(x, y, Z_COV0 - 0.01, Z_COV1 + 0.01, 2.4) + cyl(x, y, Z_COV1 - 1.2, Z_COV1 + 0.01, 4.2)
    return s


def frame(w_out, h_out, w_in, h_in, z0, z1):
    cx, cy = BAY_C
    return box(cx - w_out / 2, cx + w_out / 2, cy - h_out / 2, cy + h_out / 2, z0, z1) - \
        box(cx - w_in / 2, cx + w_in / 2, cy - h_in / 2, cy + h_in / 2, z0 - 0.01, z1 + 0.01)


def base_parts(module: str):
    out = [
        Part("base", base_plate(), (0.20, 0.21, 0.24), "底板"),
        Part("posts", posts(), (0.35, 0.36, 0.40), "底板"),
        Part("post_inserts", post_inserts(), (0.80, 0.62, 0.25), "ネジ"),
        Part("cover_screws", union(Pos(x, y, Z_COV1 - 1.2) * PT.screw_m2(5.0) for (x, y) in cover_posts()),
             (0.55, 0.55, 0.58), "ネジ"),
        Part("bay", bay_plate(), (0.35, 0.36, 0.40), "モジュール"),
        Part("hub", box(HUB[0], HUB[1], HUB[2], HUB[3], Z_HUB, Z_HUB + 1.6), (0.10, 0.42, 0.25), "マイコン"),
        Part("xiao", Pos(XIAO_C[0], XIAO_C[1], Z_HUB + 1.6) * PT.xiao(), (0.15, 0.50, 0.30), "マイコン"),
        Part("battery", Pos(BAT_C[0], BAT_C[1], BASE_T) * PT.battery(), (0.75, 0.70, 0.55), "マイコン"),
        Part("cover", cover_with_module(module), (0.20, 0.21, 0.24), "カバー"),
    ]
    if module == "pad":     # トラックパッドの縁の下を支える枠（接着）
        out.append(Part("riser", frame(PT.TPS43_W - 1.0, PT.TPS43_H - 1.0, PT.TPS43_W - 8.0, PT.TPS43_H - 8.0, Z_BAY_TOP, PAD_Z),
                        (0.35, 0.36, 0.40), "モジュール"))
        out.append(Part("trackpad", Pos(BAY_C[0], BAY_C[1], PAD_Z) * PT.trackpad_tps43(), (0.12, 0.12, 0.14), "モジュール"))
    else:                   # 液晶の基板の縁の下を支える枠（接着）
        out.append(Part("spacers", frame(PT.LCD19_W - 1.0, PT.LCD19_H - 1.0, PT.LCD19_W - 7.0, PT.LCD19_H - 7.0, Z_BAY_TOP, LCD_Z),
                        (0.92, 0.92, 0.92), "モジュール"))
        out.append(Part("lcd", Pos(BAY_C[0], BAY_C[1], LCD_Z) * PT.lcd_module(), (0.15, 0.30, 0.60), "モジュール"))
    return out


# ---- 置き方 ---------------------------------------------------------------------------------------
def bottom_screw(x, y, length):
    return Pos(x, y, CB_D) * Rot(180, 0, 0) * PT.screw_m2(length)


def thumb_fix_parts(screws):
    return [
        Part("thumb_screws", union(bottom_screw(x, y, SCREW_LEN) for (x, y, _t, _a) in screws), (0.55, 0.55, 0.58), "ネジ"),
    ]


def col_screws(i, dy):
    return bottom_screw(COL_X[i] + COL_SCREW_X, col_y(i) + dy - COL_SCREW_Y, SCREW_LEN)


WIRE_D = 0.55              # 被覆の外径（30 AWG のラッピング線の太さ）
WIRE_PITCH = 0.6


def cable_paths(col_dy, thumb):
    paths = []
    z_under = Z_PCB - 0.5
    lanes_y = [BAND_Y0 + 1.6 + k * 3.0 for k in range(2)]      # 帯の 2 本の筋（4 本の束の幅 2.35）
    z_hub = Z_HUB + 1.6 + WIRE_D / 2

    def zl(j):                                                # 3 段に重ねる
        return GROOVE_Z + 0.05 + WIRE_D / 2 + (j // 2) * (WIRE_D + 0.1)
    for i in range(5):
        x = COL_X[i] + WIRE_PAD_X
        y = col_y(i) + col_dy[i] + WIRE_PAD_Y
        lane, z = lanes_y[i % 2], zl(i)
        paths.append(([(x, y, Z_PCB_TOP + 0.5), (x, y, z_under), (x, y, z), (x, lane, z), (HUB[0] - 1.0, lane, z),
                       (HUB[0] + 1.5, lane, z_hub)], 4))
    # 親指: 電線の穴から真下へ → 左右に動く分の溝 → 帯までの溝 → 帯の 3 本目の筋の上の段 → マイコンの基板
    px, py = thumb_pad_world(thumb[0])
    x0, _ = thumb_pad_world(0)
    z_lo, z_hi = zl(0), zl(5)
    lane = lanes_y[1]
    # 下りきってから向きを変える（4 本の並びが、下りる途中で斜めにならないように）
    paths.append(([(px, py, Z_PCB - 0.01), (px, py, z_under), (px, py, z_lo), (px, py - 0.6, z_lo), (x0, py - 0.6, z_lo), (x0, lane - 1.2, z_lo), (x0, lane, z_hi),
                   (HUB[0] - 1.0, lane, z_hi), (HUB[0] + 1.5, lane, z_hub)], 4))
    return paths


def cables(col_dy, thumb) -> list:
    return [Part("cables", PT.wires(p, n=n, pitch=WIRE_PITCH, d=WIRE_D), (0.85, 0.22, 0.20), "ケーブル") for (p, n) in cable_paths(col_dy, thumb)]


POSES = {
    "初期位置": dict(col=[0] * 5, thumb=(0, 0, 0)),
    "列を全部いちばん上": dict(col=[COL_UP] * 5, thumb=(0, 0, 0)),
    "親指をいちばん左": dict(col=[0] * 5, thumb=(-T_SIDE, 0, 0)),
    "親指をいちばん右": dict(col=[0] * 5, thumb=(T_SIDE, 0, 0)),
    "列を互い違い・親指を左": dict(col=[COL_UP, 0, COL_UP, 0, COL_UP], thumb=(-T_SIDE, 0, 0)),
    "列を互い違い（逆）・親指を右": dict(col=[0, COL_UP, 0, COL_UP, 0], thumb=(T_SIDE, 0, 0)),
    "中指〜内側だけ上・親指を右": dict(col=[0, 0, COL_UP, COL_UP, COL_UP], thumb=(T_SIDE, 0, 0)),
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
    out += [("thumb_fix", p) for p in thumb_fix_parts(screws)]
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
    cols = [(u, p) for (u, p) in items if u.startswith("col")]
    return items, hits + pair_hits(items, same_unit=False) + pair_hits(cols, same_unit=True, only="col_screws")


def size():
    b = outline().bounding_box()
    return round(b.max.X - b.min.X, 1), round(b.max.Y - b.min.Y, 1)


def main():
    local_cols, local_thumb = column_parts(), thumb_parts()
    print("外形の大きさ", size(), "親指の y", THUMB_Y, flush=True)
    for module in ("pad", "lcd"):
        t = time.time()
        print("まとまりの中", module, check_rigid(local_cols, local_thumb, module) or "ぶつかりなし", f"{time.time() - t:.0f} 秒", flush=True)
    for name, spec in POSES.items():
        t = time.time()
        _, hits = check(spec, "pad", local_cols, local_thumb)
        print(name, hits or "ぶつかりなし", f"{time.time() - t:.0f} 秒", flush=True)


if __name__ == "__main__":
    main()
