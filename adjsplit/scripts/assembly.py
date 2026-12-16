#!/usr/bin/env python3
"""ズレを変えられる分割キーボード（片手 5 列 × 3 段 + 親指 3）を組み、ぶつかりを確かめる。

  .venv/bin/python adjsplit/scripts/assembly.py

形は Corne を見本にする。上に 1 枚のカバー（列ごとに縦長の窓、親指は動く範囲の窓、トラックパッドの穴、液晶の窓）。
カバーの下で、列の台と扇形の親指の台が、底板の裏の長穴からネジで締められている（調整は裏返して緩める）。
電線は基板に直接はんだ付けし、台の開いた底から下ろして、底板の中の溝を Pico まで通す。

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

from build123d import Circle, Kind, Location, Polygon, Pos, Rectangle, Rot, Shape, extrude, offset

sys.path.insert(0, str(Path(__file__).resolve().parent))
import parts as PT  # noqa: E402
from parts import box, cyl  # noqa: E402

# ---- 寸法 ----------------------------------------------------------------------------------------
P = 19.05
KEY = 3 * P
END = 5.0                  # 列の両端の塊（インサートが入る）。カバーの穴（スイッチの上の部分 ± TRAVEL）を、ふだんの位置でふさぐ長さ（4.7 以上）
COL_SCREW_Y = KEY / 2 + END / 2   # 列のネジ: 両端の塊の真ん中
LS = KEY + 2 * END
GAP = 0.6
W = P - GAP
TRAVEL = 6.0
THUMB_TRAVEL_X = 0.0        # 親指は上下（±TRAVEL）だけ動かす
THUMB_ROT = 0.0

BASE_T = 5.0
Z0 = BASE_T
WALL = 1.2
PLATE_T = 1.5
Z_PLATE_TOP = Z0 + 11.6
Z_PCB = Z_PLATE_TOP - 5.0 - 1.6
PCB_T = 1.6
Z_PCB_TOP = Z_PCB + PCB_T

# カバー: プレートの 0.2 上に厚さ 2.0。キーを押し込んでも、キーキャップの下面（プレート + 3.0）はカバーの上に残る
Z_COV0 = Z_PLATE_TOP + 0.2
Z_COV1 = Z_COV0 + 2.0
COV_WIN_HW = 8.2           # 列の窓の半幅（スイッチの上のハウジング 15.6 + 0.4 ずつ）
HOUSING_HALF = 7.8 + 0.4   # 窓の端とハウジングのすき間を含めた半分の大きさ

# 底板の裏から締めるネジ
CB_D = 1.6
SLOT_W, SLOT_LEN = 2.4, 2 * TRAVEL + 2.2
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
T_DOWN = 6.0               # 親指は、ふだんの位置から下（手前）へだけ動かす
T_LIP = T_DOWN             # 台の手前の張り出し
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
T_JOINTS = [((T_CENTERS[i][0] + T_CENTERS[i + 1][0]) / 2, (T_CENTERS[i][1] + T_CENTERS[i + 1][1]) / 2) for i in range(T_KEYS - 1)]
# 電線の穴: 1 個目と 2 個目のキーのあいだ
# 電線の穴: 真ん中のキーの奥側（スイッチの足より奥、壁より手前）
T_PAD_C = (WIRE_PAD_X, 6.6)        # スイッチの足（奥 5.83）と、基板の棚（奥 7.55 から）のあいだ

UNVERIFIED = {
    "MX スイッチ": "全高 18.5・幅 15.63 は Cherry のデータシート。プレート上面から基板上面 5.0、上のハウジング 6.6、軸の先端 11.6、ピン 3.3 は一般的な値",
    "キーキャップ": "DSA の一般的な形（下 18.2 角、上 12.7 角、高さ 7.6）",
    "トラックパッド": "Azoteq TPS43 の 43 × 40 は資料どおり。厚さ 2.5 と裏の部品は仮の値",
    "液晶モジュール": "ピンヘッダーは付けず、電線を直接はんだ付けする前提",
    "M2 のなべネジ（× 5・× 6・× 8）": "秋月での扱いは未確認",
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
    ("pico", "hub"), ("riser", "bay"), ("riser", "trackpad"), ("spacers", "bay"), ("spacers", "lcd"), ("col_inserts", "sled"),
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
    for e in (-1, 1):
        y = e * COL_SCREW_Y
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
    ins = union(Pos(COL_SCREW_X, e * (COL_SCREW_Y), Z0) * PT.insert_m2() for e in (-1, 1))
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
    for i in range(T_KEYS):
        s -= placed(i, box(-P / 2 - 0.01, P / 2 + 0.01, -T_D / 2 - T_LIP + WALL, -T_D / 2 + WALL + 0.01, Z0 - 0.01, Z_PLATE_TOP - PLATE_T))
    # キーとキーのあいだの真下: 手前の壁から奥の壁まで渡した梁に、下からインサートを入れる（基板も載る）
    for i in range(T_KEYS - 1):
        s += joint(i, box(-3.0, 3.0, -T_D / 2 + WALL - 0.01, T_D / 2 - WALL + 0.01, Z0, Z_PCB))
    for (x, y) in T_JOINTS:
        s -= cyl(x, y, Z0 - 0.01, Z0 + 3.2, 3.2) + cyl(x, y, Z0 + 3.19, Z0 + 4.5, 2.4)
    return s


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
X0 = 8.0                   # 外周の柱の分、左に余白
COL_X = [X0 + 0.3 + W / 2 + i * P for i in range(5)]
Y_MID = 95.0
# 親指: 1 個目のキーを人差し指の列の下に（Corne と同じく、2 個目は内側の列の下、3 個目はその外）
THUMB_X = COL_X[3] - T_CENTERS[0][0] + 1.0    # 中指の列の台に重ならないよう 1.0 右へ
THUMB_GAP = 2.0


def col_y(i):
    return Y_MID + STAGGER[i]


def thumb_pose(dx: float, dy: float, ang: float, ty=None):
    """台の置き方と、ネジ（台のインサートに締める。台と一緒に動く）の位置。動かすのは上下（dy）だけ。"""
    ty = THUMB_Y if ty is None else ty
    cx, cy = THUMB_X + dx, ty + dy
    screws = [(cx + rot2(x, y, ang)[0], cy + rot2(x, y, ang)[1], dy, ang) for (x, y) in T_JOINTS]
    return (cx, cy, ang), screws


def thumb_corners(dx, dy, ang, ty):
    (cx, cy, a), _ = thumb_pose(dx, dy, ang, ty)
    return [(cx + rot2(x, y, a)[0], cy + rot2(x, y, a)[1]) for (x, y) in thumb_outline_pts()]


def thumb_reachable(dx, dy, a, ty=None):
    return dx == 0 and a == 0 and -T_DOWN - 1e-6 <= dy <= 1e-6


THUMB_EXTREMES = [(0, dy, 0) for dy in (0.0, -T_DOWN / 2, -T_DOWN)]
# 親指の真上にある列（下げると親指の台に当たる。親指を下げた分だけ下げられる）
OVER_THUMB = [3, 4]


def _thumb_y():
    """ふだんの位置で、親指の台の奥の辺が、真上の列の台の手前の端から 1.0 離れる y（Toucan のように近づける）。"""
    top = max(y for (x, y) in thumb_corners(0, 0, 0, 0.0))
    return min(col_y(i) - LS / 2 for i in OVER_THUMB) - 1.0 - top


THUMB_Y = _thumb_y()

BAND_Y0, BAND_Y1 = Y_MID - 15.0, Y_MID - 2.0
# モジュールは横長に置き、親指の 3 個目のキーのすぐ上（内側の列の右）に下ろす。親指は下へしか動かないので、
# ふだんの位置の親指の台の上の辺から 1.5 空ければ、どの置き方でも当たらない
BAY = (COL_X[4] + W / 2 + 1.5, COL_X[4] + W / 2 + 49.5)
BAY_Y0 = max(y for (x, y) in thumb_corners(0, 0, 0, THUMB_Y) if x > COL_X[4] + W / 2) + 1.5
BAY_Y1 = BAY_Y0 + 42.0
BAY_C = ((BAY[0] + BAY[1]) / 2, (BAY_Y0 + BAY_Y1) / 2)
Z_BAY = 10.6               # モジュールの台の板（厚さ 2.0）の下面。Pico（上面 10.3）の上
Z_BAY_TOP = Z_BAY + 2.0
TOP_Y = col_y(4) + LS / 2 + TRAVEL + 1.5      # 右の帯の上の端 = 内側の列の届く範囲の上の端（Pico はこれより上に出さない）
PICO_C = (BAY_C[0], TOP_Y - 0.5 - 26.8)
HUB = (PICO_C[0] - 14.0, PICO_C[0] + 14.0, BAND_Y0 - 1.0, TOP_Y - 0.5)
LCD_HOLES = [(BAY_C[0] + sx * (43.72 / 2 - 2.5), BAY_C[1] + sy * 13.5) for sx in (-1, 1) for sy in (-1, 1)]   # 液晶は 90° 回して横長
LCD_Z = Z_COV1 - PT.LCD_TOP            # 液晶の基板の下面（表示面がカバーの上面にそろう）
PAD_Z = Z_COV1 - PT.TPS43_T            # トラックパッドの下面（表面がカバーの上面にそろう）
LCD_PANEL_DY = -43.72 / 2 + 2.5 + 2.0 + 33.72 / 2   # 基板の中心から、液晶のパネルの中心まで


def bay_post_points():
    x0, x1 = BAY
    # 内側の 2 本は、列から Pico へ向かう電線の帯（BAND_Y0..BAND_Y1）の下に置く（ネジが電線に当たらない）
    return [(x0 + 4, BAY_Y0 + 4), (x1 - 4, BAY_Y0 + 4), (x0 + 4, BAND_Y0 - 4.5), (x1 - 4, BAY_Y1 - 4)]


def column_screw_points(i):
    return [(COL_X[i] + COL_SCREW_X, col_y(i) + e * (COL_SCREW_Y)) for e in (-1, 1)]


def thumb_screw_default():
    _, sc = thumb_pose(0, 0, 0)
    return sc


def _left_bottom_y():
    """親指をいちばん下にしたときの、台の左下の角の y。左側の外形の下の辺はこの高さ。"""
    pts = thumb_corners(0, -T_DOWN, 0, THUMB_Y)
    left = min(x for (x, y) in pts)
    return min(y for (x, y) in pts if x < left + 0.5)


def edge_posts():
    """カバーを留める外周の柱（モジュールの台の 4 本に加える）。どれも動く部品の届く範囲の外。"""
    pinky_bottom = col_y(0) - LS / 2 - TRAVEL
    xs = [c[0] for (dx, dy, a) in THUMB_EXTREMES for c in thumb_corners(dx, dy, a, THUMB_Y)]
    ys = [c[1] for (dx, dy, a) in THUMB_EXTREMES for c in thumb_corners(dx, dy, a, THUMB_Y)]
    return [
        (X0 - 3.5, col_y(0) + 10.0),
        (BAY[1] - 4.0, BAY_Y1 + 6.0),      # モジュールの上、Pico の右
        (BAY[1] - 4.0, TOP_Y - 5.0),
        (COL_X[1] - W / 2 - 3.2, col_y(0) + LS / 2 + TRAVEL + 3.2),   # 小指の列の届く範囲の上、薬指の台の左
        (X0 + 5.5, _left_bottom_y() + 4.0),   # 左下の角（親指の左を埋めた所）
        (max(xs) + 3.8, (min(ys) + max(ys)) / 2),
    ]


POST_D = 5.4


def outline():
    rects = []
    for i in range(5):
        rects.append((COL_X[i] - P / 2, COL_X[i] + P / 2, col_y(i) - LS / 2 - TRAVEL - 1.5, col_y(i) + LS / 2 + TRAVEL + 1.5))
    face = None
    for (x0, x1, y0, y1) in rects:
        r = Pos((x0 + x1) / 2, (y0 + y1) / 2) * Rectangle(x1 - x0, y1 - y0)
        face = r if face is None else face + r
    # 親指: 届く範囲全体を 1 つのなめらかな形でくるむ（四角く囲まない）
    hull = convex_hull([c for (dx, dy, a) in THUMB_EXTREMES for c in thumb_corners(dx, dy, a, THUMB_Y)])
    face += offset(Polygon(*hull, align=None), 2.5, kind=Kind.ARC)
    # 親指の左: 小指〜中指の列の下から、親指のいちばん下まで埋める（外形を左でまっすぐ下ろす）
    lfill = convex_hull(hull + [(X0 + 2.5, _left_bottom_y()), (X0 + 2.5, rects[0][2] + 2.0)])
    face += offset(Polygon(*lfill, align=None), 2.5, kind=Kind.ARC)
    # 右: Pico からモジュールの下までの帯と、モジュールの下と親指の右のあいだ（斜めにつなぐ）
    face += Pos((BAY[0] + BAY[1]) / 2 + 0.5, (BAY_Y0 + TOP_Y) / 2) * Rectangle(BAY[1] - BAY[0] + 3.0, TOP_Y - BAY_Y0 + 3.0)
    right = convex_hull(hull + [(BAY[0], BAY_Y0 - 1.5), (BAY[1] - 0.5, BAY_Y0 - 1.5), (BAY[1] - 0.5, BAY_Y0 + 5.0)])
    face += offset(Polygon(*right, align=None), 2.5, kind=Kind.ARC)
    for (x, y) in edge_posts():
        face += Pos(x, y) * Circle(POST_D / 2 + 2.0)
    face = offset(offset(face, 8.0, kind=Kind.ARC), -8.0, kind=Kind.ARC)     # 入り隅をなめらかに
    face = offset(offset(face, -3.0, kind=Kind.ARC), 3.0, kind=Kind.ARC)     # 出隅を丸める
    return face


def base_plate() -> Shape:
    s = extrude(outline(), BASE_T)
    for i in range(5):
        for (x, y) in column_screw_points(i):
            s -= slot_y(x, y, CB_W, SLOT_LEN + 2.0, -0.01, CB_D)
            s -= slot_y(x, y, SLOT_W, SLOT_LEN, CB_D - 0.01, BASE_T + 0.01)
    for (x, y, _t, _a) in thumb_screw_default():   # 親指のネジ: 底の座ぐり付きの長穴（y 向き、下へ T_DOWN）
        yc = y - T_DOWN / 2
        s -= slot_y(x, yc, CB_W, T_DOWN + 2.2 + 2.0, -0.01, CB_D)
        s -= slot_y(x, yc, SLOT_W, T_DOWN + 2.2, CB_D - 0.01, BASE_T + 0.01)
    for (x, y) in bay_post_points() + edge_posts():   # 柱のネジ（底の座ぐりから柱へ）
        s -= cyl(x, y, -0.01, CB_D, 4.4) + cyl(x, y, CB_D - 0.01, BASE_T + 0.01, 2.4)
    # 電線の溝
    for i in range(5):
        x = COL_X[i] + WIRE_PAD_X
        y_lo = col_y(i) + WIRE_PAD_Y - TRAVEL - 1.5
        if i == 4:   # 内側の列の溝は、親指の電線の穴の下まで伸ばす（親指の電線は下の段を通る）
            y_lo = min(y_lo, THUMB_Y + T_PAD_C[1] - T_DOWN - 1.5)
        y_hi = max(col_y(i) + WIRE_PAD_Y + TRAVEL + 1.5, BAND_Y0 + 1)
        x_hi = x + GROOVE_HW + (1.5 if i == 4 else 0.0)   # 内側の列の溝は、親指の電線の分だけ右へ広げる
        s -= box(x - GROOVE_HW, x_hi, min(y_lo, BAND_Y0), y_hi, GROOVE_Z, BASE_T + 0.01)
    s -= box(COL_X[0] + WIRE_PAD_X - GROOVE_HW, HUB[0] + 4.0, BAND_Y0, BAND_Y1, GROOVE_Z, BASE_T + 0.01)
    return s


def posts() -> Shape:
    """外周の柱は底板の上からカバーの下まで（下から底板を、上からカバーを留める）。モジュールの台の柱は台の板の下まで。"""
    out = []
    for (x, y) in edge_posts():
        out.append(cyl(x, y, BASE_T, Z_COV0, POST_D) - cyl(x, y, BASE_T - 0.01, BASE_T + 3.2, 3.2) - cyl(x, y, Z_COV0 - 3.2, Z_COV0 + 0.01, 3.2))
    for (x, y) in bay_post_points():
        out.append(cyl(x, y, BASE_T, Z_BAY, POST_D) - cyl(x, y, BASE_T - 0.01, BASE_T + 3.2, 3.2) - cyl(x, y, Z_BAY - 3.2, Z_BAY + 0.01, 3.2))
    return union(out)


def post_inserts() -> Shape:
    out = []
    for (x, y) in edge_posts():
        out += [Pos(x, y, BASE_T) * PT.insert_m2(), Pos(x, y, Z_COV0 - 3.0) * PT.insert_m2()]
    for (x, y) in bay_post_points():
        out += [Pos(x, y, BASE_T) * PT.insert_m2(), Pos(x, y, Z_BAY - 3.0) * PT.insert_m2()]
    return union(out)


def bay_plate() -> Shape:
    plate = box(BAY[0], BAY[1], BAY_Y0, BAY_Y1, Z_BAY, Z_BAY_TOP)
    for (x, y) in bay_post_points():
        plate -= cyl(x, y, Z_BAY - 0.01, Z_BAY_TOP + 0.01, 2.4)
    return plate


def cover() -> Shape:
    """上のカバー。キーの上のハウジングが、動く範囲のどこにあっても通る穴だけを開ける。
    台の上面はカバーの 0.2 下にあり、ふだんの位置では、穴のまわりの台の端はカバーの下に隠れる。"""
    s = extrude(outline(), Z_COV1 - Z_COV0).moved(Location((0, 0, Z_COV0)))
    hole = None
    for i in range(5):
        for r in (-1, 0, 1):
            y = col_y(i) + r * P
            sq = Pos(COL_X[i], y) * Rectangle(2 * HOUSING_HALF, 2 * HOUSING_HALF + 2 * TRAVEL)
            hole = sq if hole is None else hole + sq
    for i in range(T_KEYS):
        kx, ky = key_frame(i, 0, 0)
        # 親指は下へ T_DOWN 動く。ハウジングの通り道は、キーの向きのまま縦に伸ばした形
        for dy in [-T_DOWN * k / 6 for k in range(7)]:
            sq = Pos(THUMB_X + kx, THUMB_Y + ky + dy) * Rot(0, 0, T_ANG[i]) * Rectangle(2 * HOUSING_HALF, 2 * HOUSING_HALF)
            hole += sq
    s -= extrude(hole, 2.2).moved(Location((0, 0, Z_COV0 - 0.1)))
    return s


def cover_with_module(module: str) -> Shape:
    s = cover()
    from build123d import RectangleRounded
    if module == "pad":     # トラックパッドの外形 + 0.2 ずつ
        s -= extrude(Pos(*BAY_C) * RectangleRounded(PT.TPS43_W + 0.4, PT.TPS43_H + 0.4, 1.2), 2.2).moved(Location((0, 0, Z_COV0 - 0.1)))
    else:                   # 液晶のパネルの外形 + 0.2 ずつ（窓の枠を重ねない）
        gx = BAY_C[0] - LCD_PANEL_DY        # 90° 回したので、パネルの中心は x 側にずれる
        s -= box(gx - 33.72 / 2 - 0.2, gx + 33.72 / 2 + 0.2, BAY_C[1] - 31.52 / 2 - 0.2, BAY_C[1] + 31.52 / 2 + 0.2, Z_COV0 - 0.01, Z_COV1 + 0.01)
    for (x, y) in edge_posts():   # 皿穴とネジの穴
        s -= cyl(x, y, Z_COV0 - 0.01, Z_COV1 + 0.01, 2.4) + cyl(x, y, Z_COV1 - 1.2, Z_COV1 + 0.01, 4.2)
    return s


def base_parts(module: str):
    out = [
        Part("base", base_plate(), (0.20, 0.21, 0.24), "底板"),
        Part("posts", posts(), (0.35, 0.36, 0.40), "底板"),
        Part("post_inserts", post_inserts(), (0.80, 0.62, 0.25), "ネジ"),
        Part("cover_screws", union(Pos(x, y, Z_COV1 - 1.2) * PT.screw_m2(5.0) for (x, y) in edge_posts()),
             (0.55, 0.55, 0.58), "ネジ"),
        Part("bay", bay_plate(), (0.35, 0.36, 0.40), "モジュール"),
        Part("hub", box(HUB[0], HUB[1], HUB[2], HUB[3], BASE_T, BASE_T + 1.6), (0.10, 0.42, 0.25), "Pico"),
        Part("pico", Pos(PICO_C[0], PICO_C[1], BASE_T + 1.6) * PT.pico(), (0.15, 0.50, 0.30), "Pico"),
        Part("cover", cover_with_module(module), (0.20, 0.21, 0.24), "カバー"),
    ]
    if module == "pad":
        cx, cy = BAY_C
        frame = box(cx - 20.0, cx + 20.0, cy - 18.5, cy + 18.5, Z_BAY_TOP, PAD_Z) - box(cx - 17.0, cx + 17.0, cy - 15.5, cy + 15.5, Z_BAY_TOP - 0.01, PAD_Z + 0.01)
        out.append(Part("riser", frame, (0.35, 0.36, 0.40), "モジュール"))
        out.append(Part("trackpad", Pos(cx, cy, PAD_Z) * PT.trackpad_tps43(), (0.12, 0.12, 0.14), "モジュール"))
    else:
        out.append(Part("spacers", union(cyl(x, y, Z_BAY_TOP, LCD_Z, 4.0) - cyl(x, y, Z_BAY_TOP - 0.01, LCD_Z + 0.01, 2.0) for (x, y) in LCD_HOLES),
                        (0.92, 0.92, 0.92), "モジュール"))
        out.append(Part("lcd", Pos(BAY_C[0], BAY_C[1], LCD_Z) * Rot(0, 0, 90) * PT.lcd_module(), (0.15, 0.30, 0.60), "モジュール"))
    return out


# ---- 置き方 ---------------------------------------------------------------------------------------
def bottom_screw(x, y, length):
    return Pos(x, y, CB_D) * Rot(180, 0, 0) * PT.screw_m2(length)


def thumb_fix_parts(screws):
    return [
        Part("thumb_screws", union(bottom_screw(x, y, SCREW_LEN) for (x, y, _t, _a) in screws), (0.55, 0.55, 0.58), "ネジ"),
    ]


def col_screws(i, dy):
    return union(bottom_screw(COL_X[i] + COL_SCREW_X, col_y(i) + dy + e * (COL_SCREW_Y), SCREW_LEN) for e in (-1, 1))


WIRE_D = 0.9


def cable_paths(col_dy, thumb):
    paths = []
    z_under = Z_PCB - 0.5
    lanes_y = [BAND_Y0 + 2.3 + k * 4.3 for k in range(3)]

    def zl(j):
        return GROOVE_Z + 0.05 + WIRE_D / 2 + (j // 3) * (WIRE_D + 0.1)
    for i in range(5):
        x = COL_X[i] + WIRE_PAD_X
        y = col_y(i) + col_dy[i] + WIRE_PAD_Y
        lane, z = lanes_y[i % 3], zl(i)
        paths.append(([(x, y, Z_PCB_TOP + 0.5), (x, y, z_under), (x, y, z), (x, lane, z), (HUB[0] - 1.0, lane, z),
                       (HUB[0] + 1.5, lane, BASE_T + 1.6 + WIRE_D / 2)], 4))
    # 親指: 真ん中のキーの奥の穴から真下へ → 内側の列の溝の下の段を奥へ → 帯の 3 本目の筋で上の段へ → Pico の基板
    (cx, cy, a), _ = thumb_pose(*thumb)
    x = cx + T_PAD_C[0]
    y = cy + T_PAD_C[1]
    z_lo, z_hi = zl(0), zl(5)
    lane = lanes_y[2]
    paths.append(([(x, y, Z_PCB - 0.01), (x, y, z_under), (x, y, z_lo), (x, lane - 1.2, z_lo), (x, lane, z_hi),
                   (HUB[0] - 1.0, lane, z_hi), (HUB[0] + 1.5, lane, BASE_T + 1.6 + WIRE_D / 2)], 4))
    return paths


def cables(col_dy, thumb) -> list:
    return [Part("cables", PT.wires(p, n=n, d=WIRE_D), (0.85, 0.22, 0.20), "ケーブル") for (p, n) in cable_paths(col_dy, thumb)]


POSES = {
    "初期位置": dict(col=[0] * 5, thumb=(0, 0, 0)),
    "列を全部いちばん上": dict(col=[TRAVEL] * 5, thumb=(0, 0, 0)),
    "親指をいちばん下・列を全部いちばん下": dict(col=[-TRAVEL] * 5, thumb=(0, -T_DOWN, 0)),
    "親指をいちばん下": dict(col=[0] * 5, thumb=(0, -T_DOWN, 0)),
    "小指〜中指だけいちばん下": dict(col=[-TRAVEL] * 3 + [0, 0], thumb=(0, 0, 0)),
    "列を互い違い・親指をいちばん下": dict(col=[TRAVEL, -TRAVEL, TRAVEL, -TRAVEL, TRAVEL], thumb=(0, -T_DOWN, 0)),
    "列を互い違い（逆）・親指をいちばん下": dict(col=[-TRAVEL, TRAVEL, -TRAVEL, TRAVEL, -TRAVEL], thumb=(0, -T_DOWN, 0)),
    "親指を半分下": dict(col=[0] * 5, thumb=(0, -T_DOWN / 2, 0)),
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
