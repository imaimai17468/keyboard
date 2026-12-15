#!/usr/bin/env python3
"""ズレを変えられる分割キーボード（片手 5 列 × 3 段 + 親指 3）を組み、ぶつかりを確かめ、3D 表示用の STL を書き出す。

  .venv/bin/python adjsplit/scripts/assembly.py adjsplit/build

座標は mm。x は右（左手の小指 → 人差し指）、y は奥、z は上。底板の左手前の角が原点。
動く部品（列・親指）は、置き方（pose）ごとに位置を変えて組み、部品どうしの共通部分の体積を測る。
寸法のうち、実物や資料で確かめていないもの（MX・ZH コネクタ・トラックパッドの厚さ）は UNVERIFIED に書く。
"""
from __future__ import annotations

import base64
import json
import math
import sys
from dataclasses import dataclass, field
from pathlib import Path

from build123d import (Box, Cylinder, Location, Pos, Rot, RegularPolygon, Shape, export_stl, extrude, Plane)

# ---- 寸法 ----------------------------------------------------------------------------------------
P = 19.05                  # キーの間隔（MX）
KEY = 3 * P                # 列のキーの範囲（3 段）
TAB = 17.0                 # 列の両端の、ネジで留める部分
L = KEY + 2 * TAB          # 列の台の長さ
GAP = 0.6                  # 隣の列の台とのすき間（P2S の誤差 ±0.2 を両側で見込む）
W = P - GAP                # 列の台の幅
TRAVEL = 6.0               # 列・親指の上下の動き（±）
THUMB_TRAVEL_X = 10.0      # 親指の左右の動き（±）

BASE_T = 5.0               # 底板の厚さ
Z0 = BASE_T                # 台の下面
FLOOR = 1.2
WALL = 1.2
PLATE_T = 1.5
Z_PLATE_TOP = 16.6         # プレート（台の上面）の高さ
Z_PCB = 10.0               # 列の基板の下面
PCB_T = 1.6
FLANGE_T = 3.0             # 端の、底板に押し付ける板の厚さ
SLOT_W, SLOT_LEN = 2.4, 2 * TRAVEL + 2.2   # 長穴（M2 + 0.4）
CBORE_W = 4.4              # ネジの頭が入る溝（M2 なべ頭 φ3.8 + 0.6）
SLOT_X = -W / 2 + 4.0      # 長穴は台の幅の片側に寄せる（反対側をケーブルのトンネルにする）
TUNNEL_X0 = SLOT_X + CBORE_W / 2 + WALL
TUNNEL_X1 = W / 2 - WALL

MX_HOLE = 14.0
STAGGER = [-9.0, -2.0, 0.0, -3.0, -5.0]   # 初期のズレ（中指を 0、下げる向きが負）。仮の値
NAMES = ["小指", "薬指", "中指", "人差し指", "内側"]

# 親指のユニット
T_KEYS = 3
T_TAB = 8.0
T_W = T_KEYS * P + 2 * T_TAB   # 左右の幅
T_D = P + 0.45                  # 奥行き
T_SLOT_X = T_W / 2 - 4.0        # 長穴の中心（ユニットの中心から）

UNVERIFIED = {
    "MX スイッチ": "基板の上面からプレート上面まで 5.0、プレートより上 6.6、ピンは基板の下へ 3.3（一般的な値）",
    "キーキャップ": "18 × 18 × 7.5 の箱で代用。下面はプレート上面 + 6.0",
    "ZH コネクタ（横向き 4P）": "7.5 × 4.4 × 3.0 の箱で代用。挿したプラグは前へ 6.0",
    "トラックパッド": "φ40 × 3.0 で代用（厚さは未確認）",
    "液晶モジュール": "36 × 42 × 4 の箱で代用（外形は未確認）",
}


@dataclass
class Part:
    name: str           # STL の名前
    shape: Shape
    color: tuple
    category: str       # 表示の切り替え


@dataclass
class Unit:
    """一緒に動く部品のまとまり。"""
    name: str
    parts: list = field(default_factory=list)


def box(x0, x1, y0, y1, z0, z1):
    return Pos((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2) * Box(x1 - x0, y1 - y0, z1 - z0)


def cyl(x, y, z0, z1, d):
    return Pos(x, y, (z0 + z1) / 2) * Cylinder(d / 2, z1 - z0)


def slot(x, y, w, length, z0, z1):
    """y 向きの長穴（両端が丸い）。"""
    s = box(x - w / 2, x + w / 2, y - (length - w) / 2, y + (length - w) / 2, z0, z1)
    return s + cyl(x, y - (length - w) / 2, z0, z1, w) + cyl(x, y + (length - w) / 2, z0, z1, w)


# ---- 列 -------------------------------------------------------------------------------------------
def column_sled() -> Shape:
    """列の台（PETG）。中心が原点。キーの範囲は中が空で、上面がプレート。両端は押し付ける板と長穴。"""
    outer = box(-W / 2, W / 2, -L / 2, L / 2, Z0, Z_PLATE_TOP)
    # キーの範囲の中を空ける（床とまわりの壁を残す）
    inner = box(-W / 2 + WALL, W / 2 - WALL, -KEY / 2, KEY / 2, Z0 + FLOOR, Z_PLATE_TOP - PLATE_T)
    s = outer - inner
    # 基板を載せる棚（左右の壁の内側）
    for sx in (-1, 1):
        x_in = sx * (W / 2 - WALL)
        s += box(min(x_in, x_in - sx * 1.0), max(x_in, x_in - sx * 1.0), -KEY / 2, KEY / 2, Z0 + FLOOR, Z_PCB)
    # スイッチの穴
    for r in (-1, 0, 1):
        s -= box(-MX_HOLE / 2, MX_HOLE / 2, r * P - MX_HOLE / 2, r * P + MX_HOLE / 2, Z_PLATE_TOP - PLATE_T - 0.01, Z_PLATE_TOP + 0.01)
    for end in (-1, 1):
        yc = end * (KEY / 2 + TAB / 2)
        # 長穴（押し付ける板を貫く）と、その上のネジの頭の溝
        s -= slot(SLOT_X, yc, SLOT_W, SLOT_LEN, Z0 - 0.01, Z0 + FLANGE_T + 0.01)
        s -= slot(SLOT_X, yc, CBORE_W, SLOT_LEN + 2.0, Z0 + FLANGE_T, Z_PLATE_TOP + 0.01)
    # 奥の端: ケーブルのトンネル（端の面まで抜ける）。基板の舌とコネクタが入る
    s -= box(TUNNEL_X0, TUNNEL_X1, KEY / 2 - 0.01, L / 2 + 0.01, Z0 + FLOOR, Z_PLATE_TOP - PLATE_T)
    return s


def column_pcb() -> Shape:
    """列の基板。キーの範囲 + 奥の端へ伸ばした舌（トンネルの中、コネクタを載せる）。"""
    clear = 0.4
    body = box(-W / 2 + WALL + clear, W / 2 - WALL - clear, -KEY / 2 + clear, KEY / 2 - clear, Z_PCB, Z_PCB + PCB_T)
    tongue = box(TUNNEL_X0 + clear, TUNNEL_X1 - clear, KEY / 2 - clear - 0.01, L / 2 - 1.0, Z_PCB, Z_PCB + PCB_T)
    return body + tongue


ZH_W, ZH_D, ZH_H, PLUG_LEN = 7.5, 4.4, 3.0, 6.0
CONN_X = (TUNNEL_X0 + TUNNEL_X1) / 2


def column_connector() -> Shape:
    y1 = L / 2 - 1.0
    return box(CONN_X - ZH_W / 2, CONN_X + ZH_W / 2, y1 - ZH_D, y1, Z_PCB + PCB_T, Z_PCB + PCB_T + ZH_H)


def column_plug() -> Shape:
    y1 = L / 2 - 1.0
    return box(CONN_X - ZH_W / 2 + 0.3, CONN_X + ZH_W / 2 - 0.3, y1, y1 + PLUG_LEN, Z_PCB + PCB_T + 0.2, Z_PCB + PCB_T + ZH_H - 0.2)


def mx_switch() -> Shape:
    """MX の外形（一般的な値の箱）。中心が原点。"""
    z_pcb_top = Z_PCB + PCB_T
    below = box(-13.9 / 2, 13.9 / 2, -13.9 / 2, 13.9 / 2, z_pcb_top, Z_PLATE_TOP)       # プレートの穴を通る部分
    above = box(-15.6 / 2, 15.6 / 2, -15.6 / 2, 15.6 / 2, Z_PLATE_TOP, Z_PLATE_TOP + 6.6)
    post = cyl(0, 0, z_pcb_top - 3.3, z_pcb_top, 4.0)
    pins = cyl(-3.81, 2.54, z_pcb_top - 3.3, z_pcb_top, 1.5) + cyl(2.54, 5.08, z_pcb_top - 3.3, z_pcb_top, 1.5)
    return below + above + post + pins


def keycap() -> Shape:
    z0 = Z_PLATE_TOP + 6.0
    return box(-9, 9, -9, 9, z0, z0 + 7.5)


def screw_m2(length: float) -> Shape:
    """M2 なべ頭。頭の下面が原点。"""
    return cyl(0, 0, 0, 1.3, 3.8) + cyl(0, 0, -length, 0, 2.0)


# ---- 親指 -----------------------------------------------------------------------------------------
def thumb_sled() -> Shape:
    outer = box(-T_W / 2, T_W / 2, -T_D / 2, T_D / 2, Z0, Z_PLATE_TOP)
    inner = box(-T_KEYS * P / 2, T_KEYS * P / 2, -T_D / 2 + WALL, T_D / 2 - WALL, Z0 + FLOOR, Z_PLATE_TOP - PLATE_T)
    s = outer - inner
    for k in range(T_KEYS):
        x = (k - 1) * P
        s -= box(x - MX_HOLE / 2, x + MX_HOLE / 2, -MX_HOLE / 2, MX_HOLE / 2, Z_PLATE_TOP - PLATE_T - 0.01, Z_PLATE_TOP + 0.01)
    for sx in (-1, 1):
        x = sx * T_SLOT_X
        s -= slot(x, 0, SLOT_W, SLOT_LEN, Z0 - 0.01, Z0 + FLANGE_T + 0.01)
        s -= slot(x, 0, CBORE_W, SLOT_LEN + 2.0, Z0 + FLANGE_T, Z_PLATE_TOP + 0.01)
    # 右の端（内側）: ケーブルのトンネル。長穴の溝より奥側を、端の面まで抜く
    s -= box(T_W / 2 - T_TAB - 0.01, T_W / 2 + 0.01, CBORE_W / 2 + 1.0, T_D / 2 - WALL, Z0 + FLOOR, Z_PLATE_TOP - PLATE_T)
    return s


def thumb_pcb() -> Shape:
    clear = 0.4
    y0, y1 = -T_D / 2 + WALL + clear, T_D / 2 - WALL - clear
    body = box(-T_KEYS * P / 2 + clear, T_KEYS * P / 2 - clear, y0, y1, Z_PCB, Z_PCB + PCB_T)
    tongue = box(T_KEYS * P / 2 - clear - 0.01, T_W / 2 - 1.0, CBORE_W / 2 + 1.0 + clear, y1, Z_PCB, Z_PCB + PCB_T)
    return body + tongue


THUMB_CONN_Y = (CBORE_W / 2 + 1.0 + T_D / 2 - WALL) / 2


def thumb_connector() -> Shape:
    x1 = T_W / 2 - 1.0
    return box(x1 - ZH_D, x1, THUMB_CONN_Y - 3.0, THUMB_CONN_Y + 3.0, Z_PCB + PCB_T, Z_PCB + PCB_T + ZH_H)


def thumb_plug() -> Shape:
    x1 = T_W / 2 - 1.0
    return box(x1, x1 + PLUG_LEN, THUMB_CONN_Y - 2.7, THUMB_CONN_Y + 2.7, Z_PCB + PCB_T + 0.2, Z_PCB + PCB_T + ZH_H - 0.2)


# ---- 配置 -----------------------------------------------------------------------------------------
MARGIN = 4.0
COL_X = [MARGIN + 0.3 + W / 2 + i * P for i in range(5)]
# 親指のユニットの初期位置（中心）。列の下で、内側に寄せる
THUMB_X = 80.0
CABLE_LANE = 12.0          # 奥の端の、ケーブルを寝かせる帯
# 列の中心 y は Y_MID + STAGGER。親指は、いちばん上に動かしても下げた列に当たらない所
THUMB_GAP = 1.5


def layout():
    # 親指と重なる列（x の範囲で判断）のうち、いちばん下がる列の下端
    t_x0 = THUMB_X - T_W / 2 - THUMB_TRAVEL_X - 8
    t_x1 = THUMB_X + T_W / 2 + THUMB_TRAVEL_X + PLUG_LEN
    over = [i for i in range(5) if COL_X[i] + W / 2 > t_x0 and COL_X[i] - W / 2 < t_x1]
    low = min(STAGGER[i] for i in over)
    # 親指の初期の中心 y を 0 とおいたときの列の基準
    thumb_y0 = MARGIN + TRAVEL + T_D / 2 + 8.0           # 回したときに角が下がる分 8.0
    y_mid = thumb_y0 + T_D / 2 + TRAVEL + 8.0 + THUMB_GAP + TRAVEL + L / 2 - low
    top = max(y_mid + s + L / 2 + TRAVEL for s in STAGGER) + PLUG_LEN + CABLE_LANE
    return thumb_y0, y_mid, top


THUMB_Y, Y_MID, BASE_H = layout()
BASE_W = 156.0
BAY = (104.0, 150.0)              # モジュールの台の x の範囲
BAY_Y1 = BASE_H - CABLE_LANE - 1.0
BAY_Y0 = BAY_Y1 - 46.0
PICO = (116.0, 137.0)             # Pico の x の範囲（縦置き、USB は奥の辺）


def col_y(i):
    return Y_MID + STAGGER[i]


def column_screw_points(i):
    return [(COL_X[i] + SLOT_X, col_y(i) + e * (KEY / 2 + TAB / 2)) for e in (-1, 1)]


THUMB_SCREW_Y = THUMB_Y        # 親指の溝（x 向き）の y
CH_X0 = THUMB_X - T_SLOT_X - THUMB_TRAVEL_X - 4.0
CH_X1 = THUMB_X + T_SLOT_X + THUMB_TRAVEL_X + 4.0


def base_plate() -> Shape:
    s = box(0, BASE_W, 0, BASE_H, 0, BASE_T)
    # 列のインサートの穴（φ3.2、深さ 4）
    for i in range(5):
        for (x, y) in column_screw_points(i):
            s -= cyl(x, y, BASE_T - 4.0, BASE_T + 0.01, 3.2)
    for (x, y) in bay_screw_points():
        s -= cyl(x, y, BASE_T - 4.0, BASE_T + 0.01, 3.2)
    # 親指の溝: 六角ナットが滑る下の段（幅 4.4、高さ 2.0）と、ネジが通る上の段（幅 2.4）
    s -= box(CH_X0, CH_X1, THUMB_SCREW_Y - 2.2, THUMB_SCREW_Y + 2.2, 1.0, 3.0)
    s -= box(CH_X0, CH_X1, THUMB_SCREW_Y - 1.2, THUMB_SCREW_Y + 1.2, 3.0 - 0.01, BASE_T + 0.01)
    # ナットを入れる口（溝の右端）
    s -= cyl(CH_X1, THUMB_SCREW_Y, 1.0, BASE_T + 0.01, 5.2)
    return s


def bay_screw_points():
    x0, x1 = BAY
    return [(x0 + 4, BAY_Y0 + 4), (x1 - 4, BAY_Y0 + 4), (x0 + 4, BAY_Y1 - 4), (x1 - 4, BAY_Y1 - 4)]


def base_unit(module: str) -> Unit:
    u = Unit("base")
    u.parts.append(Part("base", base_plate(), (0.80, 0.83, 0.80), "底板"))
    inserts = None
    screws = None
    for i in range(5):
        for (x, y) in column_screw_points(i):
            ins_s = cyl(x, y, BASE_T - 3.0, BASE_T, 3.0) - cyl(x, y, BASE_T - 3.01, BASE_T + 0.01, 2.0)
            inserts = ins_s if inserts is None else inserts + ins_s
            sc = Pos(x, y, Z0 + FLANGE_T) * screw_m2(8.0)
            screws = sc if screws is None else screws + sc
    # 親指のネジとナットは pose ごとに位置が変わるので、親指の側で作る
    u.parts.append(Part("inserts", inserts, (0.80, 0.62, 0.25), "ネジ"))
    u.parts.append(Part("col_screws", screws, (0.85, 0.40, 0.20), "ネジ"))
    # Pico（縦置き、USB は奥の辺から 0.5 内側）
    pico = box(PICO[0], PICO[1], BASE_H - 0.5 - 51.0, BASE_H - 0.5, BASE_T, BASE_T + 1.0)
    pico += box((PICO[0] + PICO[1]) / 2 - 4.5, (PICO[0] + PICO[1]) / 2 + 4.5, BASE_H - 0.5 - 7.5, BASE_H - 0.5, BASE_T + 1.0, BASE_T + 4.2)
    u.parts.append(Part("pico", pico, (0.24, 0.55, 0.35), "Pico"))
    # モジュールの台: 4 本の柱と板
    posts = None
    for (x, y) in bay_screw_points():
        p = cyl(x, y, BASE_T, 12.0, 6.0)
        posts = p if posts is None else posts + p
    plate = box(BAY[0], BAY[1], BAY_Y0, BAY_Y1, 12.0, 14.0)
    u.parts.append(Part("bay", posts + plate, (0.85, 0.80, 0.70), "モジュール"))
    cx, cy = (BAY[0] + BAY[1]) / 2, (BAY_Y0 + BAY_Y1) / 2
    if module == "pad":
        u.parts.append(Part("trackpad", cyl(cx, cy, 14.0, 17.0, 40.0), (0.25, 0.25, 0.28), "モジュール"))
    else:
        u.parts.append(Part("lcd", box(cx - 18, cx + 18, cy - 21, cy + 21, 14.0, 18.0), (0.20, 0.32, 0.55), "モジュール"))
    return u


def column_unit(i: int, dy: float) -> Unit:
    u = Unit(f"col{i}")
    loc = Pos(COL_X[i], col_y(i) + dy, 0)
    u.parts.append(Part("sled", loc * column_sled(), (0.62, 0.70, 0.80), "列・親指の台"))
    u.parts.append(Part("pcb", loc * column_pcb(), (0.15, 0.45, 0.30), "基板"))
    sw = None
    caps = None
    for r in (-1, 0, 1):
        s = Pos(0, r * P, 0) * mx_switch()
        c = Pos(0, r * P, 0) * keycap()
        sw = s if sw is None else sw + s
        caps = c if caps is None else caps + c
    u.parts.append(Part("switches", loc * sw, (0.30, 0.30, 0.32), "スイッチ"))
    u.parts.append(Part("caps", loc * caps, (0.95, 0.95, 0.93), "キーキャップ"))
    u.parts.append(Part("conn", loc * (column_connector() + column_plug()), (0.95, 0.95, 0.90), "ケーブル"))
    return u


def thumb_pose(dx: float, dy: float, ang: float):
    """親指の置き方。ネジは溝（y = THUMB_SCREW_Y）の上で、長穴の中心線との交点にある。"""
    a = math.radians(ang)
    cx, cy = THUMB_X + dx, THUMB_Y + dy
    screws = []
    for sx in (-1, 1):
        # 長穴の中心線: 中心 + R(a)·(sx·T_SLOT_X, t)。y = THUMB_SCREW_Y となる t
        px = cx + sx * T_SLOT_X * math.cos(a)
        py = cy + sx * T_SLOT_X * math.sin(a)
        t = (THUMB_SCREW_Y - py) / math.cos(a)
        screws.append((px - t * math.sin(a), THUMB_SCREW_Y, t))
    return (cx, cy, ang), screws


def thumb_unit(dx: float, dy: float, ang: float) -> tuple[Unit, list]:
    (cx, cy, a), screws = thumb_pose(dx, dy, ang)
    loc = Pos(cx, cy, 0) * Rot(0, 0, a)
    u = Unit("thumb")
    u.parts.append(Part("thumb", loc * thumb_sled(), (0.62, 0.70, 0.80), "列・親指の台"))
    u.parts.append(Part("thumb_pcb", loc * thumb_pcb(), (0.15, 0.45, 0.30), "基板"))
    sw = caps = None
    for k in range(T_KEYS):
        s = Pos((k - 1) * P, 0, 0) * mx_switch()
        c = Pos((k - 1) * P, 0, 0) * keycap()
        sw = s if sw is None else sw + s
        caps = c if caps is None else caps + c
    u.parts.append(Part("thumb_switches", loc * sw, (0.30, 0.30, 0.32), "スイッチ"))
    u.parts.append(Part("thumb_caps", loc * caps, (0.95, 0.95, 0.93), "キーキャップ"))
    u.parts.append(Part("thumb_conn", loc * (thumb_connector() + thumb_plug()), (0.95, 0.95, 0.90), "ケーブル"))
    # ネジとナット（底板に属するが、置き方で位置が変わる）
    fix = Unit("thumb_fix")
    sc = nut = None
    for (x, y, _t) in screws:
        s = Pos(x, y, Z0 + FLANGE_T) * screw_m2(8.0)
        n = Pos(x, y, 1.2) * extrude(RegularPolygon(4.0 / math.sqrt(3), 6), 1.6) - cyl(x, y, 1.0, 3.0, 2.0)
        sc = s if sc is None else sc + s
        nut = n if nut is None else nut + n
    fix.parts.append(Part("thumb_screws", sc, (0.85, 0.40, 0.20), "ネジ"))
    fix.parts.append(Part("thumb_nuts", nut, (0.70, 0.70, 0.72), "ネジ"))
    return u, fix, screws


def cables(col_dy: list, thumb) -> Unit:
    """ケーブルの通り道（4 本の線を束ねた 3 × 2 mm の帯）。プラグの先から奥の帯へ出て、Pico まで寝かせる。"""
    u = Unit("cables")
    lane_y = BASE_H - CABLE_LANE / 2 - 2.0
    z0, z1 = BASE_T, BASE_T + 2.0
    shape = None
    for i in range(5):
        x = COL_X[i] + CONN_X
        y_plug = col_y(i) + col_dy[i] + L / 2 - 1.0 + PLUG_LEN
        z_plug = Z_PCB + PCB_T + ZH_H / 2
        # プラグの先から奥へ（高さを下げながら）。束の幅 3 mm
        seg = box(x - 1.5, x + 1.5, y_plug, lane_y + 1.0, z0, z_plug + 1.0)
        # 奥の帯を右（Pico）へ。列ごとに 0.6 mm ずつ高さをずらして重ねる
        run = box(x - 1.5, PICO[0] - 1.0, lane_y - 1.0 + 0.0, lane_y + 2.0, z0 + i * 0.0, z1)
        shape = seg + run if shape is None else shape + seg + run
    # 親指: プラグの先から右へ、内側の通り道を奥へ上がって Pico の下の端へ
    (cx, cy, a), _ = thumb_pose(*thumb)
    ar = math.radians(a)
    px = cx + (T_W / 2 - 1.0 + PLUG_LEN) * math.cos(ar) - THUMB_CONN_Y * math.sin(ar)
    py = cy + (T_W / 2 - 1.0 + PLUG_LEN) * math.sin(ar) + THUMB_CONN_Y * math.cos(ar)
    lane_x = BASE_W - 2.5
    route_y = BAY_Y0 + 10.0      # モジュールの柱の間を通って Pico の右の辺へ
    shape += box(px, lane_x + 1.5, py - 1.5, py + 1.5, z0, z1)
    shape += box(lane_x - 1.5, lane_x + 1.5, py - 1.5, route_y + 1.5, z0, z1)
    shape += box(PICO[1] + 1.0, lane_x + 1.5, route_y - 1.5, route_y + 1.5, z0, z1)
    u.parts.append(Part("cables", shape, (0.85, 0.20, 0.20), "ケーブル"))
    return u


# ---- 置き方（pose） ------------------------------------------------------------------------------
POSES = {
    "初期位置": dict(col=[0] * 5, thumb=(0, 0, 0)),
    "列を全部いちばん上": dict(col=[TRAVEL] * 5, thumb=(0, 0, 0)),
    "列を全部いちばん下・親指をいちばん上": dict(col=[-TRAVEL] * 5, thumb=(0, TRAVEL, 0)),
    "列を互い違い": dict(col=[TRAVEL, -TRAVEL, TRAVEL, -TRAVEL, TRAVEL], thumb=(0, 0, 0)),
    "親指を左いっぱい・上": dict(col=[-TRAVEL] * 5, thumb=(-THUMB_TRAVEL_X, TRAVEL, 0)),
    "親指を右いっぱい・上": dict(col=[-TRAVEL] * 5, thumb=(THUMB_TRAVEL_X, TRAVEL, 0)),
    "親指を右回り 10°": dict(col=[-TRAVEL] * 5, thumb=(0, 0, -10.0)),
    "親指を左回り 10°": dict(col=[-TRAVEL] * 5, thumb=(0, 0, 10.0)),
}


def vol(a: Shape, b: Shape) -> float:
    bb_a, bb_b = a.bounding_box(), b.bounding_box()
    if (bb_a.max.X <= bb_b.min.X or bb_b.max.X <= bb_a.min.X or bb_a.max.Y <= bb_b.min.Y or bb_b.max.Y <= bb_a.min.Y
            or bb_a.max.Z <= bb_b.min.Z or bb_b.max.Z <= bb_a.min.Z):
        return 0.0
    i = a & b
    return float(i.volume) if i else 0.0


def check_pose(name, spec, module):
    base = base_unit(module)
    cols = [column_unit(i, spec["col"][i]) for i in range(5)]
    thumb, fix, screws = thumb_unit(*spec["thumb"])
    cab = cables(spec["col"], spec["thumb"])
    units = [base, fix, *cols, thumb, cab]
    hits = []
    # 親指のネジが長穴の中にあるか
    for (_x, _y, t) in screws:
        if abs(t) > TRAVEL + 1e-6:
            hits.append(("親指のネジ", "長穴の端", round(abs(t) - TRAVEL, 2)))
    skip = {frozenset(["base", "thumb_fix"])}   # ナットとネジは溝の中で底板に触れる（作りどおり）
    for ai in range(len(units)):
        for bi in range(ai + 1, len(units)):
            ua, ub = units[ai], units[bi]
            if frozenset([ua.name, ub.name]) in skip:
                continue
            for pa in ua.parts:
                for pb in ub.parts:
                    if {pa.name, pb.name} & {"cables"} and {pa.name, pb.name} & {"conn", "thumb_conn"}:
                        continue   # ケーブルはプラグにつながる
                    if {pa.name, pb.name} == {"cables", "base"}:
                        continue   # ケーブルは底板の上に寝かせる
                    v = vol(pa.shape, pb.shape)
                    if v > 1e-3:
                        hits.append((f"{label(ua)}:{pa.category}", f"{label(ub)}:{pb.category}", round(v, 2)))
    return units, hits


def label(u: Unit) -> str:
    if u.name.startswith("col"):
        return NAMES[int(u.name[3:])] + "の列"
    return {"base": "底板", "thumb": "親指", "thumb_fix": "親指のネジ", "cables": "ケーブル"}[u.name]


def main(out: Path):
    out.mkdir(parents=True, exist_ok=True)
    stl_dir = out / "stl"
    stl_dir.mkdir(exist_ok=True)
    report = {"dims": {"base": [BASE_W, round(BASE_H, 1)], "thumb_center": [THUMB_X, round(THUMB_Y, 1)],
                       "y_mid": round(Y_MID, 1)},
              "unverified": UNVERIFIED, "poses": {}}
    scene = {"poses": {}, "colors": {}, "categories": {}}
    for pname, spec in POSES.items():
        units, hits = check_pose(pname, spec, "pad")
        report["poses"][pname] = hits
        entries = []
        for u in units:
            for p in u.parts:
                key = f"{u.name}-{p.name}"
                # 動かない部品（底板の側）は 1 回だけ書き出す
                fixed = u.name == "base"
                fname = key if fixed else f"{key}-{list(POSES).index(pname)}"
                path = stl_dir / f"{fname}.stl"
                if not path.exists():
                    export_stl(p.shape, str(path), tolerance=0.05, angular_tolerance=0.3)
                entries.append(fname)
                scene["colors"][fname] = p.color
                scene["categories"][fname] = p.category
        scene["poses"][pname] = entries
        print(pname, "ぶつかり:", hits if hits else "なし", flush=True)
    # 右手側に付ける液晶のモジュール
    lcd = [p for p in base_unit("lcd").parts if p.name == "lcd"][0]
    export_stl(lcd.shape, str(stl_dir / "base-lcd.stl"), tolerance=0.05, angular_tolerance=0.3)
    scene["colors"]["base-lcd"] = lcd.color
    scene["categories"]["base-lcd"] = lcd.category
    scene["size"] = [BASE_W, BASE_H]
    (out / "scene.json").write_text(json.dumps(scene, ensure_ascii=False))
    (out / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main(Path(sys.argv[1]))
