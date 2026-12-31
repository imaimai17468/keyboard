#!/usr/bin/env python3
"""ズレを変えられる分割キーボード（片手 5 列 × 3 段 + 親指 3）を組み、ぶつかりを確かめる。

  .venv/bin/python adjsplit/scripts/assembly.py

サンドイッチ型: ボトムプレート 3.0 ／ 空き 3.0 ／ 基板 1.6 ／ スイッチプレートの上面まで 5.0 ＝ 12.6（2027-01-01、使う人が決めた）。
ボトムプレートは片手で 1 枚。基板とスイッチプレートは列ごと（と親指）に分け、ずらせるようにする。スイッチはホットスワップ。
スイッチプレートは PETG で、キーとキーのあいだの柱（スペーサーを兼ねる）と、端の脚を一体で刷り、ボトムプレートの上に立てる。
列はいちばん下から上へだけ動かし（親指がすぐ下にあるため）、親指は左右に動かす。動かすと外形からはみ出してよい。
列は柱 1 本をボトムプレートの裏からネジで締め、もう 1 本の柱の先の突起を同じ長穴に入れて回り止めにする。親指は 2 本とも締める。
カバーは、マイコンとモジュールの区画と、親指の左右の切り欠きを埋める板だけで、上の面をスイッチプレートにそろえる。
電線は基板に直接はんだ付けし、ボトムプレートの溝をマイコン（XIAO nRF52840 Plus、無線）まで通す。

座標は mm。x は右（左手の小指 → 人差し指）、y は奥、z は上。ボトムプレートの下面が z = 0。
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

from build123d import Circle, Kind, Location, Polygon, Pos, Rectangle, Rot, Shape, RectangleRounded, extrude, offset

sys.path.insert(0, str(Path(__file__).resolve().parent))
import parts as PT  # noqa: E402
from parts import box, cyl  # noqa: E402

# ---- 寸法 ----------------------------------------------------------------------------------------
P = 19.05
KEY = 3 * P
END = 1.2                  # 列の両端は壁だけ
COL_SCREW_Y = P / 2        # 列のネジは 1 本: 真ん中の段と下の段の境目の真下（y = -COL_SCREW_Y）
NUB_D, NUB_H = 2.2, 2.0    # 回り止めの突起（上の柱の先。列のネジと同じ長穴に入る）
LS = KEY + 2 * END
GAP = 0.6
W = P - GAP
COL_UP = 12.0              # 列は、いちばん下（ふだんの位置）から上へだけ 12 動かす

BASE_T = 3.0
Z0 = BASE_T
GAP_T = 3.0                # ボトムプレートと基板の空き（ソケット 1.8 ＋ 1.2）
WALL = 1.2
PLATE_T = 3.0              # スイッチプレート（PETG）。スイッチの下を掘って、爪が掛かる縁は 1.5 にする
CLIP_T = 1.5
PCB_T = 1.6
Z_PCB = Z0 + GAP_T
Z_PCB_TOP = Z_PCB + PCB_T
Z_PLATE_TOP = Z_PCB_TOP + 5.0
Z_PLATE_BOT = Z_PLATE_TOP - PLATE_T
COL_POST = (6.0, 4.7)      # 列の柱（横 × 縦）。縦はスイッチの本体（13.9）のあいだ 5.15 に入る
T_POST_D = 4.6             # 親指の柱
RAIL_Y1 = -19.2            # 列の下の端の脚の上の端。電線の帯（幅 7.6）より長くし、帯の上でも片方がボトムプレートに載る

# カバー（区画と埋める板）: 上の面を台の上の面にそろえ、厚さ 2.0
Z_COV1 = Z_PLATE_TOP
Z_COV0 = Z_COV1 - 2.0
HOUSING_HALF = 7.8 + 0.4
# 親指の左右の張り出し（カバーの下を動く低い板。親指を動かしても、すき間からボトムプレートが見えないように）
Z_WING1 = Z_COV0 - 0.3
Z_WING0 = Z_WING1 - 1.6

# ボトムプレートの裏から締めるネジ（M2 スリムヘッド）
CB_D = 0.8
SLOT_W, SLOT_LEN = 2.4, COL_UP + 2.2
CB_W = 4.9
SCREW_LEN = 5.0            # 3.0 − 0.8 ＋ インサートに 2.8
COL_SCREW_X = -4.5
WIRE_PAD_X = 1.5
WIRE_PADS_Y = (-9.2, -10.4)   # 2 列 × 2 本。先の列が下の段、あとの列が上の段を通る

GROOVE_Z = 1.4             # 溝の底。電線 2 段
GROOVE_HW = 1.4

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
T_FLIP = [0, 0, 180]       # スイッチの向き。3 個目は 180° 回し、ソケットの端子が柱に当たらないようにする
T_SCREW_Y = -0.3   # 2 本のネジを前後で同じ位置にそろえ、ボトムプレートの 1 本の溝に通す


def _along_beam(i, x, y):
    """境目の梁 i の中心 (x, y) から、梁の長い向きに沿って y = T_SCREW_Y まで動かした点。"""
    a = math.radians((T_ANG[i] + T_ANG[i + 1]) / 2)
    t = (T_SCREW_Y - y) / math.cos(a)
    return (x - t * math.sin(a), T_SCREW_Y)


T_JOINTS = [_along_beam(i, x, y) for i, (x, y) in enumerate(_TJ0)]
# 電線の穴（真ん中のキーの座標）: ソケットの奥の左
T_PADS = [(-2.0, 5.8), (-2.0, 7.0)]

UNVERIFIED = {
    "MX スイッチ": "全高 18.5・幅 15.63 は Cherry のデータシート。プレート上面から基板上面 5.0、上のハウジング 6.6、軸の先端 11.6、ピン 3.3 は一般的な値",
    "キーキャップ": "DSA の一般的な形（下 18.2 角、上 12.7 角、高さ 7.6）",
    "トラックパッド": "Azoteq TPS43（縦向き）の 40.3 × 43.3 と厚さ 2.03 は資料どおり。裏の部品は仮の値",
    "M2 スリムヘッド（× 4・× 5）": "遊舎工房。頭の φ4.5 × 0.6 は仮の値",
    "ホットスワップソケット": "厚さ 1.8 と外形は一般的な値",
    "1.9 インチ液晶": "Waveshare 1.9inch Touch LCD。外形 28.8 × 52.36 は資料どおり。厚さ 4.6 はタッチ無し版の値（5.0 まで入る）。裏の様子は仮の値",
    "マイコン": "XIAO nRF52840 Plus。21 × 17.8 は資料どおり。部品の高さと USB-C の寸法は一般的な値",
    "アンテナ": "上と下の金属は外した。真鍮の窓の大きさ（12 × 18.7）で電波が足りるかは、実物で未確認",
    "電池": "3.7 V のリチウムポリマー電池。30 × 20 × 4.5 は仮の大きさで、買う物は未定",
}


@dataclass
class Part:
    name: str
    shape: Shape
    color: tuple
    category: str


ALLOWED = {frozenset(p) for p in [
    ("col_screws", "col_inserts"), ("sockets", "switches"), ("thumb_sockets", "thumb_switches"),
    ("power_switch", "power_pcb"), ("battery_socket", "power_pcb"), ("cables", "power_pcb"), ("bay", "post_inserts"), ("base_screws", "post_inserts"), ("bay", "base"), ("thumb_screws", "thumb_inserts"),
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


WIRE_PADS = [(WIRE_PAD_X + sx * 0.5, y) for y in WIRE_PADS_Y for sx in (-1, 1)]


# ---- 列（中心が原点） -----------------------------------------------------------------------------
def switch_cutout(r: float = 0.0) -> Shape:
    """スイッチの穴 14 角と、爪の下を 15 角に掘る分。"""
    return box(-7.0, 7.0, r - 7.0, r + 7.0, Z_PLATE_BOT - 0.01, Z_PLATE_TOP + 0.01) + \
        box(-7.5, 7.5, r - 7.5, r + 7.5, Z_PLATE_BOT - 0.01, Z_PLATE_TOP - CLIP_T)


def column_plate() -> Shape:
    s = box(-W / 2, W / 2, -LS / 2, LS / 2, Z_PLATE_BOT, Z_PLATE_TOP)
    for r in (-1, 0, 1):
        s -= switch_cutout(r * P)
    pw, pd = COL_POST
    for y in (-COL_SCREW_Y, COL_SCREW_Y):
        s += box(COL_SCREW_X - pw / 2, COL_SCREW_X + pw / 2, y - pd / 2, y + pd / 2, Z0, Z_PLATE_BOT + 0.01)
    s -= cyl(COL_SCREW_X, -COL_SCREW_Y, Z0 - 0.01, Z0 + 3.2, 3.2)
    s += cyl(COL_SCREW_X, COL_SCREW_Y, Z0 - NUB_H, Z0 + 0.01, NUB_D)
    for sx in (-1, 1):      # 端の脚: 下は縦に長い壁、上は角
        xo, xi = sx * W / 2, sx * (W / 2 - WALL)
        s += box(min(xo, xi), max(xo, xi), -LS / 2, RAIL_Y1, Z0, Z_PLATE_BOT + 0.01)
        xi = sx * (W / 2 - 4.0)
        s += box(min(xo, xi), max(xo, xi), LS / 2 - WALL, LS / 2, Z0, Z_PLATE_BOT + 0.01)
    return s


def column_pcb() -> Shape:
    c = 0.4
    body = box(-8.7, 8.7, -KEY / 2 + c, KEY / 2 - c, Z_PCB, Z_PCB_TOP)
    for sx in (-1, 1):      # 下の脚を避ける
        x0, x1 = sorted((sx * (W / 2 - WALL - c), sx * 10.0))
        body -= box(x0, x1, -KEY, RAIL_Y1 + c, Z_PCB - 0.01, Z_PCB_TOP + 0.01)
    pw, pd = COL_POST
    for y in (-COL_SCREW_Y, COL_SCREW_Y):      # 柱が通る穴（片側 0.25）
        body -= box(COL_SCREW_X - pw / 2 - 0.25, COL_SCREW_X + pw / 2 + 0.25, y - pd / 2 - 0.25, y + pd / 2 + 0.25, Z_PCB - 0.01, Z_PCB_TOP + 0.01)
    holes = [(x, r * P + y, d) for r in (-1, 0, 1) for (x, y, d) in SOCKET_HOLES]
    holes += [(x, y, 0.9) for (x, y) in WIRE_PADS]
    return pcb_holes(body, holes, Z_PCB, Z_PCB_TOP)


SOCKET_HOLES = [(0, 0, 4.2), (-3.81, 2.54, 3.0), (2.54, 5.08, 3.0), (-5.08, 0, 1.8), (5.08, 0, 1.8)]   # ソケットの筒が入る穴は φ3.0


def column_parts():
    sw = union(Pos(0, r * P, 0) * PT.mx_switch(Z_PCB_TOP, Z_PLATE_TOP) for r in (-1, 0, 1))
    caps = union(Pos(0, r * P, 0) * PT.keycap(Z_PLATE_TOP) for r in (-1, 0, 1))
    ins = Pos(COL_SCREW_X, -COL_SCREW_Y, Z0) * PT.insert_m2()
    return [
        Part("sled", column_plate(), (0.30, 0.32, 0.36), "スイッチプレート"),
        Part("col_inserts", ins, (0.80, 0.62, 0.25), "ネジ"),
        Part("pcb", column_pcb(), (0.10, 0.12, 0.11), "基板"),
        Part("sockets", union(Pos(0, r * P, Z_PCB) * PT.hotswap_socket() for r in (-1, 0, 1)), (0.10, 0.10, 0.11), "ソケット"),
        Part("diodes", diodes([(0, r * P - 6.0, 0) for r in (-1, 0, 1)]), (0.15, 0.15, 0.15), "基板"),
        Part("switches", sw, (0.35, 0.35, 0.38), "スイッチ"),
        Part("caps", caps, (0.17, 0.17, 0.19), "キーキャップ"),
    ]


# ---- 親指（扇形。真ん中のキーが原点） -------------------------------------------------------------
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


def thumb_plate() -> Shape:
    s = extrude(Polygon(*thumb_outline_pts(), align=None), PLATE_T).moved(Location((0, 0, Z_PLATE_BOT)))
    for i in range(T_KEYS):
        s -= placed(i, switch_cutout())
        for sy in (-1, 1):      # 手前と奥の壁（ボトムプレートに載る）
            y0, y1 = sorted((sy * T_D / 2, sy * (T_D / 2 - WALL)))
            s += placed(i, box(-P / 2, P / 2, y0, y1, Z0, Z_PLATE_BOT + 0.01))
    for (x, y) in T_JOINTS:
        s += cyl(x, y, Z0, Z_PLATE_BOT + 0.01, T_POST_D)
        s -= cyl(x, y, Z0 - 0.01, Z0 + 3.2, 3.2)
    for wing in thumb_wings():
        s += extrude(Polygon(*wing, align=None), Z_WING1 - Z_WING0).moved(Location((0, 0, Z_WING0)))
    for i in range(T_KEYS):      # 張り出しがスイッチの穴に入らないように
        s -= placed(i, switch_cutout())
    return s


def thumb_wings():
    """左右の低い張り出し（台の座標）。左は 1 個目のキーの左の辺を、右は 3 個目のキーの右の辺を、x の向きに T_SIDE 伸ばした平行四辺形。"""
    l0, l1 = key_frame(0, -P / 2, -T_D / 2), key_frame(0, -P / 2, T_D / 2)
    r0, r1 = key_frame(T_KEYS - 1, P / 2, -T_D / 2), key_frame(T_KEYS - 1, P / 2, T_D / 2)
    left = [(l0[0] - T_SIDE, l0[1]), l0, l1, (l1[0] - T_SIDE, l1[1])]
    right = [r0, (r0[0] + T_SIDE, r0[1]), (r1[0] + T_SIDE, r1[1]), r1]
    return [convex_hull(left), convex_hull(right)]


T_WIRE_PADS = [key_frame(1, x + sx * 0.5, y) for (x, y) in T_PADS for sx in (-1, 1)]


def thumb_pcb() -> Shape:
    c = 0.4
    y1 = T_D / 2 - WALL - c
    body = union(placed(i, box(-8.7 if i == 0 else -P / 2 - 0.01, 8.7 if i == T_KEYS - 1 else P / 2 + 0.01, -y1, y1, Z_PCB, Z_PCB_TOP)) for i in range(T_KEYS))
    body += union(joint(i, box(-3.0, 3.0, -y1 + 0.3, y1 - 0.3, Z_PCB, Z_PCB_TOP)) for i in range(T_KEYS - 1))
    for i in range(T_KEYS):
        for sy in (-1, 1):
            ya, yb = sorted((sy * y1, sy * (T_D / 2 + 3)))
            body -= placed(i, box(-P / 2 - 0.4, P / 2 + 0.4, ya, yb, Z_PCB - 0.01, Z_PCB_TOP + 0.01))
    for i in range(T_KEYS):
        for (x, y, d) in SOCKET_HOLES:
            hx, hy = key_frame(i, *rot2(x, y, T_FLIP[i]))
            body -= cyl(hx, hy, Z_PCB - 0.01, Z_PCB_TOP + 0.01, d)
    for (x, y) in T_JOINTS:
        body -= cyl(x, y, Z_PCB - 0.01, Z_PCB_TOP + 0.01, T_POST_D + 0.5)
    for (x, y) in T_WIRE_PADS:
        body -= cyl(x, y, Z_PCB - 0.01, Z_PCB_TOP + 0.01, 0.9)
    return body


def thumb_parts():
    sw = union(placed(i, Rot(0, 0, T_FLIP[i]) * PT.mx_switch(Z_PCB_TOP, Z_PLATE_TOP)) for i in range(T_KEYS))
    soc = union(placed(i, Pos(0, 0, Z_PCB) * Rot(0, 0, T_FLIP[i]) * PT.hotswap_socket()) for i in range(T_KEYS))
    caps = union(placed(i, PT.keycap(Z_PLATE_TOP)) for i in range(T_KEYS))
    dio = [(*key_frame(i, *rot2(0, -6.0, T_FLIP[i])), T_ANG[i]) for i in range(T_KEYS)]
    return [
        Part("thumb", thumb_plate(), (0.30, 0.32, 0.36), "スイッチプレート"),
        Part("thumb_sockets", soc, (0.10, 0.10, 0.11), "ソケット"),
        Part("thumb_pcb", thumb_pcb(), (0.10, 0.12, 0.11), "基板"),
        Part("thumb_inserts", union(Pos(x, y, Z0) * PT.insert_m2() for (x, y) in T_JOINTS), (0.80, 0.62, 0.25), "ネジ"),
        Part("thumb_diodes", diodes(dio), (0.15, 0.15, 0.15), "基板"),
        Part("thumb_switches", sw, (0.35, 0.35, 0.38), "スイッチ"),
        Part("thumb_caps", caps, (0.17, 0.17, 0.19), "キーキャップ"),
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
BAY_Y1 = 107.0              # モジュールの台の奥の端（マイコンとコネクタの手前）
# モジュールの中心。奥を空けるため、カバーの手前の縁を 2.1 残して手前へ寄せる
MOD_C = {"pad": ((BAY[0] + BAY[1]) / 2, BAY_Y0 - 3.0 + 2.1 + PT.TPS43_H / 2),
         "lcd": ((BAY[0] + BAY[1]) / 2, BAY_Y0 - 3.0 + 2.1 + PT.LCD19_H / 2)}
TOP_Y = 126.4              # 奥の縁。マイコン（17.8）をモジュールより奥に置き、その手前にカバーの柱を 1 本入れる
BLOCK = (BX0, BX0 + BW, BAY_Y0 - 3.0, TOP_Y)
Z_BAY = 6.4                # モジュールの台の板（厚さ 1.2、柱と一体）の下面。液晶は厚さ 5.0 まで入る
Z_BAY_TOP = Z_BAY + 1.2
TAPE = 0.2                 # 真鍮との絶縁シート
Z_HUB = 1.2                # マイコンの基板（1.6）の下面。凹みの底は 1.0 で、絶縁シートを敷く
Z_HUB_TOP = Z_HUB + PT.HUB_T
Z_BAT = 1.2                # 電池の下面。凹みの底は 1.0
Z_PINS = 0.4               # 切りそろえた足（下の端 0.8）を逃がす凹みの底
# マイコン: 奥の縁に沿って横向きに置き、USB-C を右の辺に向ける（外形の辺から USB の口まで 0.3）。アンテナは反対の端
XIAO_C = (BLOCK[1] - 0.3 - 1.0 - PT.XIAO_L / 2, TOP_Y - 0.7 - PT.XIAO_W / 2)
# アンテナ（チップ、約 3 × 1.6）の中心。USB を上にして見て中心より 2.2 左なので、左手では奥、右手（鏡に写した形）では手前へ 2.2 ずれる
ANT = [(XIAO_C[0] - PT.XIAO_L / 2 + 1.1, XIAO_C[1] + s * 2.2) for s in (1, -1)]
WINDOW = (ANT[0][0] - 6.0, ANT[0][0] + 6.0, XIAO_C[1] - 9.2)   # ボトムプレートの真鍮を切り抜く所（x の範囲と手前の端。奥は縁まで）
HUB = (142.4, BLOCK[1] - 0.5, BAND_Y1 - 8.8, XIAO_C[1] - 9.2)  # 右の辺に沿う細い所。電線はここへ着き、基板の中の線で奥のマイコンへ行く
SW_C = (110.5, TOP_Y - 2.45 - 2.15)      # 電源スイッチ。つまみは奥の縁から 0.5 出る
CON_C = (118.6, 118.0)                   # 電池のコネクタ。口は手前
PWR = (105.2, 122.0, 111.6)              # スイッチとコネクタの小さい基板（x の範囲と手前の端）
BAT_C = (126.2, BAND_Y1 + 2.3 + PT.BAT_W / 2)
LCD_Z = Z_COV1 - PT.LCD_TOP            # 液晶の基板の下面（表示面がカバーの上面にそろう）
PAD_Z = Z_COV1 - PT.TPS43_T            # トラックパッドの下面（表面がカバーの上面にそろう）
POST_D = 5.4


def bay_post_points():
    """モジュールの台の板を支える柱。電線の帯とマイコンの基板と電池を避ける。"""
    x0, x1 = BAY[0] + 2.75, BAY[1] - 3.0
    return [(x0, BAY_Y0 + 2.75), (x1, BAY_Y0 + 2.75), (x0, BAND_Y1 + 4.5), (x0, 100.5), (126.0, 101.0)]


BAY_LEG = (145.4, 92.0)    # 台の右の奥を、マイコンの基板の上で支える脚（ネジなし）
BACK_POSTS = [(108.3, 113.4), (146.3, XIAO_C[1] - PT.XIAO_W / 2 - 0.3 - 2.3)]   # カバーの奥を留める柱（φ4.6）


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
    face += Pos((BLOCK[0] + BLOCK[1]) / 2, TOP_Y - 15) * Rectangle(BLOCK[1] - BLOCK[0], 30)     # 右の奥の角にマイコンが入るよう、丸みを小さくする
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
             (BAY[0] - 3.0, BAY[1] + 3.0, BAY_Y0 - 3.0, TOP_Y)]               # 区画の中と奥（BACK_POSTS が受け持つ）
    pad = thumb_pad_world(0)
    rects.append((pad[0] - T_SIDE - 6.0, pad[0] + T_SIDE + 6.0, pad[1] - 6.0, BAND_Y0))   # 親指の電線の溝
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
        n = 1 if _inside(f, BLOCK[1] - 1.5, 90.0) else 2
        pick = [max(cand, key=lambda q: (q[0] - bb.center().X) ** 2 + (q[1] - bb.center().Y) ** 2)]
        while len(pick) < n:
            pick.append(max(cand, key=lambda q: min(math.dist(q, p) for p in pick)))
        out += [(round(x, 2), round(y, 2)) for (x, y) in pick]
    return out + BACK_POSTS


def post_d(p):
    return 4.6 if p in BACK_POSTS else POST_D


def thumb_pad_world(dx, k=None):
    """親指の電線の穴（2 本ずつの列 k の真ん中。None なら 2 列の真ん中）。"""
    (cx, cy, a), _ = thumb_pose(dx, 0, 0)
    ps = T_PADS if k is None else [T_PADS[k]]
    x, y = key_frame(1, sum(p[0] for p in ps) / len(ps), sum(p[1] for p in ps) / len(ps))
    return (cx + x, cy + y)


MASS_G = 370.0             # 片手の重さの見積もり: 真鍮のボトムプレート 約 220、PETG 約 40、スイッチとキーキャップ 約 80、基板と電子部品 約 30
PRESS_G = 500.0            # いちばん外のキーの中心を強く押す力（gf）
PAD_G = 200.0              # トラックパッドの縁を押す力（gf）


def tip_ratio(feet) -> float:
    """列と親指をどこへ動かしても、外のキーとトラックパッドの角を押したときの、（倒す力 ÷ 支える力）の最大。1 未満なら浮かない。"""
    hull = convex_hull(feet)
    keys = [(COL_X[i], col_y(i) + r * P + dy) for i in range(5) for r in (-1, 0, 1) for dy in (0, COL_UP)]
    for (dx, dy, a) in THUMB_EXTREMES:
        (cx, cy, _), _ = thumb_pose(dx, dy, a)
        keys += [(cx + x, cy + y) for (x, y) in T_CENTERS]
    loads = [(p, PRESS_G) for p in keys]
    loads += [((MOD_C["pad"][0] + sx * PT.TPS43_W / 2, MOD_C["pad"][1] + sy * PT.TPS43_H / 2), PAD_G) for sx in (-1, 1) for sy in (-1, 1)]
    bb = outline().bounding_box()
    cog = (bb.center().X, bb.center().Y + 5.0)
    worst = 0.0
    for a, b in zip(hull, hull[1:] + hull[:1]):
        ln = math.dist(a, b)
        def inside(p):
            return ((b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0])) / ln
        if inside(cog) <= 0:
            return 1e9
        worst = max(worst, max(-inside(p) * g for (p, g) in loads) / (MASS_G * inside(cog)))
    return worst


@functools.lru_cache(maxsize=None)
def foot_points():
    """ゴム足 5 個。長穴とネジを避け、外形のふちから 0.8 以上内側で、四隅と手前。"""
    tsc = thumb_screw_default()
    rects = [(x - CB_W / 2, x + CB_W / 2, y - CB_W / 2, y + 2 * COL_SCREW_Y + COL_UP + 1.2) for i in range(5) for (x, y) in column_screw_points(i)]
    rects.append((min(q[0] for q in tsc) - T_SIDE - 2.5, max(q[0] for q in tsc) + T_SIDE + 2.5, tsc[0][1] - 2.5, tsc[0][1] + 2.5))
    rects.append((WINDOW[0], WINDOW[1], WINDOW[2], TOP_Y))
    pts = bay_post_points() + cover_posts()
    face, r = outline(), 3.95 + 0.8
    bb, cand = face.bounding_box(), []
    for ix in range(int(bb.min.X), int(bb.max.X) + 1, 2):
        for iy in range(int(bb.min.Y), int(bb.max.Y) + 1, 2):
            if any(a - r < ix < b + r and c - r < iy < d + r for (a, b, c, d) in rects) or any(math.dist(p, (ix, iy)) < r + 2.45 for p in pts):
                continue
            if all(_inside(face, ix + r * math.cos(k * math.pi / 4), iy + r * math.sin(k * math.pi / 4)) for k in range(8)):
                cand.append((ix, iy))
    # 候補の凸包の角から、押しても倒れにくい 5 個を選ぶ
    import itertools
    best = min(itertools.combinations(convex_hull(cand), 5), key=lambda c: tip_ratio(list(c)))
    pick = list(best)
    return pick


XIAO_X0 = XIAO_C[0] - PT.XIAO_L / 2 - 0.3    # マイコンの基板の左の端
PWR_GROOVE = [(111.8, 114.6, 97.4, PWR[2]), (111.8, HUB[0] + 0.5, 97.0, 98.3)]   # 電源の線 2 本（x0, x1, y0, y1）


def base_plate() -> Shape:
    """ボトムプレート（真鍮）と窓を合わせた形から、窓の所を除く。"""
    return bottom_all() - window_cut()


def window_plate() -> Shape:
    """アンテナの下の窓（黒の PETG）。真鍮の切り抜きにはめて接着する。"""
    return bottom_all() & window_cut(0.1)


def window_cut(gap: float = 0.0) -> Shape:
    return box(WINDOW[0] + gap, WINDOW[1] - gap, WINDOW[2] + gap, TOP_Y + 5, -1.0, BASE_T + 1.0)


@functools.lru_cache(maxsize=None)
def bottom_all() -> Shape:
    s = extrude(outline(), BASE_T)
    for i in range(5):     # 列のネジ: 座ぐり付きの長穴（上へ COL_UP）
        for (x, y) in column_screw_points(i):      # ネジの長穴を上へ延ばし、回り止めの突起も同じ穴を滑らせる
            s -= slot_y(x, y + COL_UP / 2, CB_W, COL_UP + CB_W, -0.01, CB_D)
            s -= slot_y(x, y + COL_SCREW_Y + COL_UP / 2, SLOT_W, SLOT_LEN + 2 * COL_SCREW_Y, CB_D - 0.01, BASE_T + 0.01)
    # 親指のネジ: 2 本とも 1 本の溝に通す（左右に ±T_SIDE。2 本が同じ溝にあるので台は回らない）
    tsc = thumb_screw_default()
    tx0, tx1, ty = min(q[0] for q in tsc), max(q[0] for q in tsc), tsc[0][1]
    s -= slot_x((tx0 + tx1) / 2, ty, CB_W, tx1 - tx0 + 2 * T_SIDE + CB_W, -0.01, CB_D)
    s -= slot_x((tx0 + tx1) / 2, ty, SLOT_W, tx1 - tx0 + 2 * T_SIDE + 2.2, CB_D - 0.01, BASE_T + 0.01)
    for (x, y) in bay_post_points() + cover_posts():   # 柱のネジ（底の座ぐりから柱へ）
        s -= cyl(x, y, -0.01, CB_D, CB_W) + cyl(x, y, CB_D - 0.01, BASE_T + 0.01, 2.4)
    # 電線の溝: 列ごとに、電線の穴から帯まで
    for i in range(5):
        x = COL_X[i] + WIRE_PAD_X
        y_hi = col_y(i) + WIRE_PADS_Y[0] + COL_UP + 0.8
        s -= box(x - GROOVE_HW, x + GROOVE_HW, BAND_Y0, y_hi, GROOVE_Z, BASE_T + 0.01)
    s -= box(COL_X[0] + WIRE_PAD_X - GROOVE_HW, HUB[0] + 0.5, BAND_Y0, BAND_Y1, GROOVE_Z, BASE_T + 0.01)
    # 親指: 電線の穴の下を左右に動く分の溝 + 帯までの溝
    px, _ = thumb_pad_world(0)
    ya, yb = sorted(thumb_pad_world(0, k)[1] for k in (0, 1))
    s -= box(px - T_SIDE - GROOVE_HW, px + T_SIDE + GROOVE_HW, ya - 0.8, yb + 0.8, GROOVE_Z, BASE_T + 0.01)
    s -= box(px - GROOVE_HW, px + GROOVE_HW, ya, BAND_Y0 + 1.0, GROOVE_Z, BASE_T + 0.01)
    # 電源の線の溝（スイッチの基板 → マイコンの基板）
    for (x0, x1, y0, y1) in PWR_GROOVE:
        s -= box(x0, x1, y0, y1, GROOVE_Z, BASE_T + 0.01)
    # 基板の凹み（絶縁シートの分深い）、足を逃がす凹み、電池の凹み
    edge = BLOCK[1] + 5
    s -= box(HUB[0] - 0.3, edge, HUB[2] - 0.3, HUB[3] + 0.3, Z_HUB - TAPE, BASE_T + 0.01)
    s -= box(XIAO_X0 - 0.3, edge, HUB[3] - 0.3, TOP_Y + 5, Z_HUB - TAPE, BASE_T + 0.01)
    s -= box(PWR[0] - 0.3, PWR[1] + 0.3, PWR[2] - 0.3, TOP_Y + 5, Z_HUB - TAPE, BASE_T + 0.01)
    s -= box(SW_C[0] - 4.7, SW_C[0] + 4.7, SW_C[1] - 2.5, SW_C[1] + 2.5, Z_PINS, BASE_T + 0.01)
    s -= box(CON_C[0] - 1.8, CON_C[0] + 1.8, CON_C[1] - 0.8, CON_C[1] + 0.8, Z_PINS, BASE_T + 0.01)
    s -= extrude(RectangleRounded(PT.BAT_L + 0.6, PT.BAT_W + 0.6, 1.5), BASE_T).moved(Location((BAT_C[0], BAT_C[1], Z_BAT - TAPE)))
    for (x, y) in BACK_POSTS:      # 柱の下は凹ませない
        s += (cyl(x, y, 1.0, BASE_T, post_d((x, y)) + 0.4) - cyl(x, y, 0.9, BASE_T + 0.01, 2.4))
    return s


def _board(face) -> Shape:
    """外形より 0.4 内側に収めた基板（1.6）。"""
    inner = offset(outline(), -0.4, kind=Kind.ARC)
    return extrude(inner & face, PT.HUB_T).moved(Location((0, 0, Z_HUB)))


def hub_pcb() -> Shape:
    """マイコンの基板。右の辺に沿う細い所と、奥のマイコンの所。アンテナの下は銅箔を置かない。"""
    def rect(x0, x1, y0, y1):
        return Pos((x0 + x1) / 2, (y0 + y1) / 2) * Rectangle(x1 - x0, y1 - y0)
    s = _board(rect(HUB[0], HUB[1], HUB[2], HUB[3] + 0.01) + rect(XIAO_X0, HUB[1], HUB[3], TOP_Y))
    (x, y) = BACK_POSTS[1]
    return s - cyl(x, y, Z_HUB - 0.01, Z_HUB_TOP + 0.01, post_d((x, y)) + 0.6)


def power_pcb() -> Shape:
    """電源スイッチと電池のコネクタの基板。スイッチの本体が基板の下へ 1.8 出るので、その分を切り欠く。"""
    s = _board(Pos((PWR[0] + PWR[1]) / 2, (PWR[2] + TOP_Y) / 2) * Rectangle(PWR[1] - PWR[0], TOP_Y - PWR[2]))
    s -= box(SW_C[0] - 4.55, SW_C[0] + 4.55, SW_C[1] - 2.35, TOP_Y + 1, Z_HUB - 0.01, Z_HUB_TOP + 0.01)
    (x, y) = BACK_POSTS[0]
    return s - cyl(x, y, Z_HUB - 0.01, Z_HUB_TOP + 0.01, post_d((x, y)) + 0.6)


def posts() -> Shape:
    """カバーの柱（ボトムプレートの上からカバーの下まで）。"""
    return union(cyl(x, y, BASE_T, Z_COV0, post_d((x, y))) - cyl(x, y, BASE_T - 0.01, BASE_T + 3.2, 3.2) - cyl(x, y, Z_COV0 - 3.2, Z_COV0 + 0.01, 3.2)
                 for (x, y) in cover_posts())


def post_inserts() -> Shape:
    out = []
    for (x, y) in cover_posts():
        out += [Pos(x, y, BASE_T) * PT.insert_m2(), Pos(x, y, Z_COV0 - 3.0) * PT.insert_m2()]
    out += [Pos(x, y, BASE_T) * PT.insert_m2() for (x, y) in bay_post_points()]
    return union(out)


BAY_OPEN = (10.5, 61.5, 98.0)   # 台の板の真ん中の穴（半分の幅、手前と奥の端）。モジュールの裏の部品と電線、電池のふくらみを逃がす


def bay_plate() -> Shape:
    """モジュールの台。柱と一体（板を下にして刷る）。"""
    cx = MOD_C["pad"][0]
    s = box(BAY[0], BAY[1], BAY_Y0, BAY_Y1, Z_BAY, Z_BAY_TOP)
    s -= box(cx - BAY_OPEN[0], cx + BAY_OPEN[0], BAY_OPEN[1], BAY_OPEN[2], Z_BAY - 0.01, Z_BAY_TOP + 0.01)
    (x, y) = BACK_POSTS[1]      # カバーの柱を避ける
    s -= box(x - 3.1, BAY[1] + 1, y - 2.8, BAY_Y1 + 1, Z_BAY - 0.01, Z_BAY_TOP + 0.01)
    s += cyl(*BAY_LEG, Z_HUB_TOP, Z_BAY + 0.01, 4.0)
    for (x, y) in bay_post_points():
        s += cyl(x, y, BASE_T, Z_BAY + 0.01, POST_D)
        s -= cyl(x, y, BASE_T - 0.01, BASE_T + 3.2, 3.2)
    return s


def cover_with_module(module: str) -> Shape:
    from build123d import RectangleRounded
    s = extrude(cover_pieces(), Z_COV1 - Z_COV0).moved(Location((0, 0, Z_COV0)))
    if module == "pad":     # トラックパッドの外形 + 0.2 ずつ
        hole = Pos(*MOD_C["pad"]) * RectangleRounded(PT.TPS43_W + 0.4, PT.TPS43_H + 0.4, 1.2)
    else:                   # 液晶の外形 + 0.2 ずつ
        hole = Pos(*MOD_C["lcd"]) * Rectangle(PT.LCD19_W + 0.4, PT.LCD19_H + 0.4)
    s -= extrude(hole, 2.2).moved(Location((0, 0, Z_COV0 - 0.1)))
    for (x, y) in cover_posts():   # 皿穴とネジの穴
        s -= cyl(x, y, Z_COV0 - 0.01, Z_COV1 + 0.01, 2.4) + cyl(x, y, Z_COV1 - 0.8, Z_COV1 + 0.01, CB_W)
    return s


def frame(c, w_out, h_out, w_in, h_in, z0, z1):
    cx, cy = c
    return box(cx - w_out / 2, cx + w_out / 2, cy - h_out / 2, cy + h_out / 2, z0, z1) - \
        box(cx - w_in / 2, cx + w_in / 2, cy - h_in / 2, cy + h_in / 2, z0 - 0.01, z1 + 0.01)


def base_parts(module: str):
    out = [
        Part("base", base_plate(), (0.79, 0.59, 0.25), "ボトムプレート"),
        Part("window", window_plate(), (0.10, 0.10, 0.11), "ボトムプレート"),
        Part("posts", posts(), (0.79, 0.59, 0.25), "ボトムプレート"),
        Part("feet", union(Pos(x, y, 0) * PT.rubber_foot() for (x, y) in foot_points()), (0.08, 0.08, 0.08), "ボトムプレート"),
        Part("post_inserts", post_inserts(), (0.80, 0.62, 0.25), "ネジ"),
        Part("cover_screws", union(Pos(x, y, Z_COV1 - 0.8) * PT.screw_m2_slim(4.0) for (x, y) in cover_posts()),
             (0.55, 0.55, 0.58), "ネジ"),
        Part("base_screws", union(bottom_screw(x, y, SCREW_LEN) for (x, y) in cover_posts() + bay_post_points()), (0.55, 0.55, 0.58), "ネジ"),
        Part("bay", bay_plate(), (0.35, 0.36, 0.40), "モジュール"),
        Part("hub", hub_pcb(), (0.10, 0.12, 0.11), "マイコン"),
        Part("power_pcb", power_pcb(), (0.10, 0.12, 0.11), "マイコン"),
        Part("xiao", Pos(XIAO_C[0], XIAO_C[1], Z_HUB_TOP) * PT.xiao(), (0.15, 0.50, 0.30), "マイコン"),
        Part("power_switch", Pos(SW_C[0], SW_C[1], Z_HUB_TOP) * Rot(0, 0, 180) * PT.power_switch(), (0.70, 0.70, 0.72), "マイコン"),
        Part("battery_socket", Pos(CON_C[0], CON_C[1], Z_HUB_TOP) * PT.battery_socket(), (0.95, 0.93, 0.85), "マイコン"),
        Part("battery", Pos(BAT_C[0], BAT_C[1], Z_BAT) * PT.battery(), (0.75, 0.70, 0.55), "マイコン"),
        Part("cover", cover_with_module(module), (0.20, 0.21, 0.24), "カバー"),
    ]
    if module == "pad":     # トラックパッドの縁の下を支える枠（接着）
        out.append(Part("riser", frame(MOD_C["pad"], PT.TPS43_W - 1.0, PT.TPS43_H - 1.0, PT.TPS43_W - 8.0, PT.TPS43_H - 8.0, Z_BAY_TOP, PAD_Z),
                        (0.35, 0.36, 0.40), "モジュール"))
        out.append(Part("trackpad", Pos(*MOD_C["pad"], PAD_Z) * PT.trackpad_tps43(), (0.12, 0.12, 0.14), "モジュール"))
    else:                   # 液晶の基板の縁の下を支える枠（接着）
        out.append(Part("spacers", frame(MOD_C["lcd"], PT.LCD19_W - 1.0, PT.LCD19_H - 1.0, PT.LCD19_W - 7.0, PT.LCD19_H - 7.0, Z_BAY_TOP, LCD_Z),
                        (0.92, 0.92, 0.92), "モジュール"))
        out.append(Part("lcd", Pos(*MOD_C["lcd"], LCD_Z) * PT.lcd_module(), (0.15, 0.30, 0.60), "モジュール"))
    return out


# ---- 置き方 ---------------------------------------------------------------------------------------
def bottom_screw(x, y, length):
    return Pos(x, y, CB_D) * Rot(180, 0, 0) * PT.screw_m2_slim(length)


def thumb_fix_parts(screws):
    return [
        Part("thumb_screws", union(bottom_screw(x, y, SCREW_LEN) for (x, y, _t, _a) in screws), (0.55, 0.55, 0.58), "ネジ"),
    ]


def col_screws(i, dy):
    return bottom_screw(COL_X[i] + COL_SCREW_X, col_y(i) + dy - COL_SCREW_Y, SCREW_LEN)


WIRE_D = 0.55              # 被覆の外径（30 AWG のラッピング線の太さ）
WIRE_PITCH = 0.6


LANE = 1.25                # 束（2 × 2 本）の間隔


def cable_paths(col_dy, thumb):
    """束は 2 本ずつ 2 段（下の段・上の段）。帯の筋は手前から親指・小指…内側の順で、曲がる所でほかの束と交わらない。"""
    paths = []
    z = [GROOVE_Z + 0.05 + WIRE_D / 2, GROOVE_Z + 0.15 + WIRE_D * 1.5]
    zh = [Z_HUB_TOP + 0.05 + WIRE_D / 2, Z_HUB_TOP + 0.15 + WIRE_D * 1.5]

    def lane_y(k):
        return BAND_Y0 + 0.7 + k * LANE

    def tail(y, k):
        return [(HUB[0] - 2.5, y, z[k]), (HUB[0] - 0.5, y, zh[k]), (HUB[0] + 1.5, y, zh[k])]
    for i in range(5):
        x, lane = COL_X[i] + WIRE_PAD_X, lane_y(i + 1)
        for k in (0, 1):
            y = col_y(i) + col_dy[i] + WIRE_PADS_Y[k]
            paths.append(([(x, y, Z_PCB_TOP + 0.4), (x, y, Z_PCB - 0.5), (x, y, z[k]), (x, lane, z[k])] + tail(lane, k), 2))
    x0, _ = thumb_pad_world(0)
    for k in (0, 1):
        px, py = thumb_pad_world(thumb[0], k)
        # 下りきってから左右に動き、帯へ上がる
        paths.append(([(px, py, Z_PCB - 0.01), (px, py, Z_PCB - 0.5), (px, py, z[k]), (x0, py, z[k]), (x0, lane_y(0), z[k])] + tail(lane_y(0), k), 2))
    # 電源（BAT+ と GND）: スイッチの基板から、電池の奥を通ってマイコンの基板へ
    (gx0, gx1, gy0, _), (_, _, gy2, gy3) = PWR_GROOVE
    gx, gy = (gx0 + gx1) / 2, (gy2 + gy3) / 2
    paths.append(([(gx, PWR[2] + 1.5, zh[0]), (gx, PWR[2] - 0.5, zh[0]), (gx, PWR[2] - 2.5, z[0]), (gx, gy, z[0]), (HUB[0] - 2.5, gy, z[0]), (HUB[0] - 0.5, gy, zh[0]), (HUB[0] + 1.5, gy, zh[0])], 2))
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
    return {"base": "ボトムプレートの側", "thumb": "親指", "thumb_fix": "親指のネジ", "cables": "ケーブル"}[u]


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


def thickness():
    return round(Z_PLATE_TOP, 2)


def _run(job):
    kind, name = job
    t, cols, thumb = time.time(), column_parts(), thumb_parts()
    hits = check_rigid(cols, thumb, name) if kind == "rigid" else check(POSES[name], "pad", cols, thumb)[1]
    return kind, name, hits, time.time() - t


def run_checks(workers=4):
    """まとまりの中 2 通りと、置き方ぜんぶを並べて調べる。"""
    from concurrent.futures import ProcessPoolExecutor
    jobs = [("rigid", m) for m in ("pad", "lcd")] + [("pose", n) for n in POSES]
    with ProcessPoolExecutor(workers) as ex:
        return list(ex.map(_run, jobs))


def main():
    print("外形の大きさ", size(), "厚さ（スイッチプレートの上面まで）", thickness(), flush=True)
    for kind, name, hits, sec in run_checks():
        print("まとまりの中" if kind == "rigid" else "置き方", name, hits or "ぶつかりなし", f"{sec:.0f} 秒", flush=True)


if __name__ == "__main__":
    main()
