#!/usr/bin/env python3
"""ズレを変えられる分割キーボード（片手 5 列 × 3 段 + 親指 3）を組み、ぶつかりを確かめる。

  .venv/bin/python adjsplit/scripts/assembly.py

座標は mm。x は右（左手の小指 → 人差し指）、y は奥、z は上。底板の左手前の角が原点。
列と親指は、置き方（pose）ごとに位置を変えて組む。全部の部品の組み合わせ（同じまとまりの中も含む）で
共通部分の体積を測り、作りとして触れる組み合わせ（ALLOWED）以外で 0 を超えたものを「ぶつかり」とする。
部品の形は parts.py。資料で確かめていない寸法は UNVERIFIED に書く。
"""
from __future__ import annotations

import math
import sys
import time
from dataclasses import dataclass
from pathlib import Path

from build123d import Location, Pos, Rot, Shape

sys.path.insert(0, str(Path(__file__).resolve().parent))
import parts as PT  # noqa: E402
from parts import box, cyl  # noqa: E402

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
Z_PCB = Z_PLATE_TOP - 5.0 - 1.6   # 列の基板の下面（MX: プレート上面から基板上面まで 5.0）
PCB_T = 1.6
Z_PCB_TOP = Z_PCB + PCB_T
Z_ROOF = Z_PCB_TOP + PT.ZH_H + 0.3   # ケーブルのトンネルの天井（ZH の高さ 3.7 + 0.3）
FLANGE_T = 2.0             # 端の、底板に押し付ける板の厚さ
SLOT_W, SLOT_LEN = 2.4, 2 * TRAVEL + 2.2   # 長穴（M2 + 0.4）
CBORE_W = 4.4              # ネジの頭が入る溝（M2 なべ頭 φ3.8 + 0.6）
SLOT_X = -W / 2 + 4.0      # 長穴は台の幅の片側に寄せる（反対側をケーブルのトンネルにする）
TUNNEL_X0 = SLOT_X + CBORE_W / 2 + WALL
TUNNEL_X1 = W / 2 - WALL
CONN_X = (TUNNEL_X0 + TUNNEL_X1) / 2
HDR_BACK = L / 2 + 0.5 - PT.ZH_MATED   # ZH のヘッダーの後ろの面（挿したプラグが端の面から 0.5 出る）
SCREW_LEN = 6.0            # M2 × 6（インサートの 3 mm 全部にかかる）

MX_HOLE = 14.0
STAGGER = [-9.0, -2.0, 0.0, -3.0, -5.0]   # 初期のズレ（中指を 0、下げる向きが負）。仮の値
NAMES = ["小指", "薬指", "中指", "人差し指", "内側"]

# 親指のユニット
T_KEYS = 3
T_TAB = 18.0               # 端に、ケーブルのトンネルと長穴を並べる
T_W = T_KEYS * P + 2 * T_TAB
T_D = P + 0.45
T_SLOT_X = T_W / 2 - 4.0
T_TUNNEL_X0 = T_KEYS * P / 2 - 0.01         # トンネルは右の端の内側寄り。奥の面（+y）へ抜ける
T_TUNNEL_X1 = T_SLOT_X - CBORE_W / 2 - WALL
T_CONN_X = (T_TUNNEL_X0 + T_TUNNEL_X1) / 2
T_HDR_BACK = T_D / 2 + 0.5 - PT.ZH_MATED

UNVERIFIED = {
    "MX スイッチ": "全高 18.5・幅 15.63 は Cherry のデータシート。プレート上面から基板上面 5.0、上のハウジング 6.6、軸の先端 11.6、ピン 3.3 は一般的な値",
    "キーキャップ": "DSA の一般的な形（下 18.2 角、上 12.7 角、高さ 7.6）。下面はプレート上面 + 7.0",
    "トラックパッド": "φ40 は資料どおり。厚さ 2.8 と裏の部品は仮の値",
    "液晶モジュールのピン": "基板の下に 8.5 出るとした（外形図の読み取り）",
}


@dataclass
class Part:
    name: str
    shape: Shape
    color: tuple
    category: str


# 作りとして触れる・入り込む組み合わせ（部品の名前の組）
ALLOWED = {frozenset(p) for p in [
    ("col_screws", "inserts"), ("thumb_screws", "thumb_nuts"),
    ("switches", "pcb"), ("diodes", "pcb"), ("header", "pcb"), ("header", "plug"),
    ("thumb_switches", "thumb_pcb"), ("thumb_diodes", "thumb_pcb"), ("thumb_header", "thumb_pcb"), ("thumb_header", "thumb_plug"),
    ("cables", "plug"), ("cables", "thumb_plug"), ("cables", "base"), ("cables", "hub"),
    ("pico", "hub"), ("spacers", "bay"), ("spacers", "lcd"), ("trackpad", "bay"),
]}


def slot(x, y, w, length, z0, z1):
    s = box(x - w / 2, x + w / 2, y - (length - w) / 2, y + (length - w) / 2, z0, z1)
    return s + cyl(x, y - (length - w) / 2, z0, z1, w) + cyl(x, y + (length - w) / 2, z0, z1, w)


def union(shapes):
    out = None
    for s in shapes:
        out = s if out is None else out + s
    return out


# ---- 列（中心が原点） -----------------------------------------------------------------------------
def column_sled() -> Shape:
    outer = box(-W / 2, W / 2, -L / 2, L / 2, Z0, Z_PLATE_TOP)
    s = outer - box(-W / 2 + WALL, W / 2 - WALL, -KEY / 2, KEY / 2, Z0 + FLOOR, Z_PLATE_TOP - PLATE_T)
    for sx in (-1, 1):   # 基板を載せる棚
        x_in = sx * (W / 2 - WALL)
        s += box(min(x_in, x_in - sx * 1.0), max(x_in, x_in - sx * 1.0), -KEY / 2, KEY / 2, Z0 + FLOOR, Z_PCB)
    for r in (-1, 0, 1):
        s -= box(-MX_HOLE / 2, MX_HOLE / 2, r * P - MX_HOLE / 2, r * P + MX_HOLE / 2, Z_PLATE_TOP - PLATE_T - 0.01, Z_PLATE_TOP + 0.01)
    for end in (-1, 1):
        yc = end * (KEY / 2 + TAB / 2)
        s -= slot(SLOT_X, yc, SLOT_W, SLOT_LEN, Z0 - 0.01, Z0 + FLANGE_T + 0.01)
        s -= slot(SLOT_X, yc, CBORE_W, SLOT_LEN + 2.0, Z0 + FLANGE_T, Z_PLATE_TOP + 0.01)
    # 奥の端: ケーブルのトンネル（端の面まで抜ける。天井は ZH の高さに合わせる）
    s -= box(TUNNEL_X0, TUNNEL_X1, KEY / 2 - 0.01, L / 2 + 0.01, Z0 + FLOOR, Z_ROOF)
    return s


def pcb_holes(shape, holes, z0, z1):
    for (x, y, d) in holes:
        shape -= cyl(x, y, z0 - 0.01, z1 + 0.01, d)
    return shape


def column_pcb() -> Shape:
    c = 0.4
    body = box(-W / 2 + WALL + c, W / 2 - WALL - c, -KEY / 2 + c, KEY / 2 - c, Z_PCB, Z_PCB_TOP)
    body += box(TUNNEL_X0 + c, TUNNEL_X1 - c, KEY / 2 - c - 0.01, L / 2 - 1.0, Z_PCB, Z_PCB_TOP)
    holes = [(x, r * P + y, d) for r in (-1, 0, 1) for (x, y, d) in PT.MX_HOLES]
    holes += [(CONN_X + x, HDR_BACK + y, d) for (x, y, d) in PT.ZH_HOLES]
    return pcb_holes(body, holes, Z_PCB, Z_PCB_TOP)


def diodes(positions) -> Shape:
    """基板の裏に付けるダイオード（SOD-123）。"""
    d = Rot(180, 0, 0) * PT.diode_sod123()     # 裏返して下向きに
    return union(Pos(x, y, Z_PCB) * d for (x, y) in positions)


def column_parts():
    sw = union(Pos(0, r * P, 0) * PT.mx_switch(Z_PCB_TOP, Z_PLATE_TOP) for r in (-1, 0, 1))
    caps = union(Pos(0, r * P, 0) * PT.keycap(Z_PLATE_TOP) for r in (-1, 0, 1))
    hdr = Pos(CONN_X, HDR_BACK, Z_PCB_TOP)
    return [
        Part("sled", column_sled(), (0.62, 0.70, 0.80), "列・親指の台"),
        Part("pcb", column_pcb(), (0.10, 0.42, 0.25), "基板"),
        Part("diodes", diodes([(0, r * P - 6.0) for r in (-1, 0, 1)]), (0.15, 0.15, 0.15), "基板"),
        Part("switches", sw, (0.35, 0.35, 0.38), "スイッチ"),
        Part("caps", caps, (0.93, 0.93, 0.90), "キーキャップ"),
        Part("header", hdr * PT.zh_header(), (0.92, 0.90, 0.80), "ケーブル"),
        Part("plug", hdr * PT.zh_plug(), (0.98, 0.98, 0.96), "ケーブル"),
    ]


# ---- 親指（中心が原点） ---------------------------------------------------------------------------
def thumb_sled() -> Shape:
    s = box(-T_W / 2, T_W / 2, -T_D / 2, T_D / 2, Z0, Z_PLATE_TOP)
    s -= box(-T_KEYS * P / 2, T_KEYS * P / 2, -T_D / 2 + WALL, T_D / 2 - WALL, Z0 + FLOOR, Z_PLATE_TOP - PLATE_T)
    for sy in (-1, 1):   # 基板を載せる棚（手前と奥の壁の内側）
        y_in = sy * (T_D / 2 - WALL)
        s += box(-T_KEYS * P / 2, T_KEYS * P / 2, min(y_in, y_in - sy * 1.0), max(y_in, y_in - sy * 1.0), Z0 + FLOOR, Z_PCB)
    for k in range(T_KEYS):
        x = (k - 1) * P
        s -= box(x - MX_HOLE / 2, x + MX_HOLE / 2, -MX_HOLE / 2, MX_HOLE / 2, Z_PLATE_TOP - PLATE_T - 0.01, Z_PLATE_TOP + 0.01)
    for sx in (-1, 1):
        x = sx * T_SLOT_X
        s -= slot(x, 0, SLOT_W, SLOT_LEN, Z0 - 0.01, Z0 + FLANGE_T + 0.01)
        s -= slot(x, 0, CBORE_W, SLOT_LEN + 2.0, Z0 + FLANGE_T, Z_PLATE_TOP + 0.01)
    s -= box(T_TUNNEL_X0, T_TUNNEL_X1, -T_D / 2 + WALL, T_D / 2 + 0.01, Z0 + FLOOR, Z_ROOF)
    return s


def thumb_pcb() -> Shape:
    c = 0.4
    y0, y1 = -T_D / 2 + WALL + c, T_D / 2 - WALL - c
    body = box(-T_KEYS * P / 2 + c, T_KEYS * P / 2 - c, y0, y1, Z_PCB, Z_PCB_TOP)
    body += box(T_KEYS * P / 2 - c - 0.01, T_TUNNEL_X1 - c, y0, y1, Z_PCB, Z_PCB_TOP)
    body += box(T_TUNNEL_X0 + 0.02, T_TUNNEL_X1 - c, y1 - 0.01, T_D / 2 - 1.0, Z_PCB, Z_PCB_TOP)   # トンネルの中だけ奥へ伸ばす
    holes = [((k - 1) * P + x, y, d) for k in range(T_KEYS) for (x, y, d) in PT.MX_HOLES]
    holes += [(T_CONN_X + x, T_HDR_BACK + y, d) for (x, y, d) in PT.ZH_HOLES]
    return pcb_holes(body, holes, Z_PCB, Z_PCB_TOP)


def thumb_parts():
    sw = union(Pos((k - 1) * P, 0, 0) * PT.mx_switch(Z_PCB_TOP, Z_PLATE_TOP) for k in range(T_KEYS))
    caps = union(Pos((k - 1) * P, 0, 0) * PT.keycap(Z_PLATE_TOP) for k in range(T_KEYS))
    hdr = Pos(T_CONN_X, T_HDR_BACK, Z_PCB_TOP)
    return [
        Part("thumb", thumb_sled(), (0.62, 0.70, 0.80), "列・親指の台"),
        Part("thumb_pcb", thumb_pcb(), (0.10, 0.42, 0.25), "基板"),
        Part("thumb_diodes", diodes([((k - 1) * P, -6.0) for k in range(T_KEYS)]), (0.15, 0.15, 0.15), "基板"),
        Part("thumb_switches", sw, (0.35, 0.35, 0.38), "スイッチ"),
        Part("thumb_caps", caps, (0.93, 0.93, 0.90), "キーキャップ"),
        Part("thumb_header", hdr * PT.zh_header(), (0.92, 0.90, 0.80), "ケーブル"),
        Part("thumb_plug", hdr * PT.zh_plug(), (0.98, 0.98, 0.96), "ケーブル"),
    ]


# ---- 配置 -----------------------------------------------------------------------------------------
MARGIN = 4.0
COL_X = [MARGIN + 0.3 + W / 2 + i * P for i in range(5)]
THUMB_X = 80.0
CABLE_LANE = 12.0
THUMB_GAP = 1.5


def layout():
    t_x0 = THUMB_X - T_W / 2 - THUMB_TRAVEL_X - 8
    t_x1 = THUMB_X + T_W / 2 + THUMB_TRAVEL_X + 6
    over = [i for i in range(5) if COL_X[i] + W / 2 > t_x0 and COL_X[i] - W / 2 < t_x1]
    low = min(STAGGER[i] for i in over)
    thumb_y0 = MARGIN + TRAVEL + T_D / 2 + 8.0           # 回したときに角が下がる分 8.0
    y_mid = thumb_y0 + T_D / 2 + TRAVEL + 8.0 + THUMB_GAP + TRAVEL + L / 2 - low
    top = max(y_mid + s + L / 2 + TRAVEL for s in STAGGER) + 0.5 + CABLE_LANE
    return thumb_y0, y_mid, top


THUMB_Y, Y_MID, BASE_H = layout()
BASE_W = 156.0
BAY = (104.0, 150.0)
BAY_Y1 = BASE_H - CABLE_LANE - 1.0
BAY_Y0 = BAY_Y1 - 46.0
BAY_C = ((BAY[0] + BAY[1]) / 2, (BAY_Y0 + BAY_Y1) / 2)
Z_BAY = 12.0               # モジュールの台の板の下面（厚さ 2.0）
HUB = (112.5, 142.5, BASE_H - 56.0, BASE_H - 0.5)   # 真ん中の基板（Pico を載せ、ケーブルをはんだ付けする）
PICO_C = ((HUB[0] + HUB[1]) / 2, BASE_H - 0.5 - 26.8)
LANE_Y = BASE_H - 7.0      # 奥の帯でケーブルを寝かせる y


def col_y(i):
    return Y_MID + STAGGER[i]


def column_screw_points(i):
    return [(COL_X[i] + SLOT_X, col_y(i) + e * (KEY / 2 + TAB / 2)) for e in (-1, 1)]


THUMB_SCREW_Y = THUMB_Y
CH_X0 = THUMB_X - T_SLOT_X - THUMB_TRAVEL_X - 4.0
CH_X1 = THUMB_X + T_SLOT_X + THUMB_TRAVEL_X + 4.0


def bay_screw_points():
    x0, x1 = BAY
    return [(x0 + 4, BAY_Y0 + 4), (x1 - 4, BAY_Y0 + 4), (x0 + 4, BAY_Y1 - 4), (x1 - 4, BAY_Y1 - 4)]


LCD_HOLES = [(BAY_C[0] + sx * 13.5, BAY_C[1] + sy * (43.72 / 2 - 2.5)) for sx in (-1, 1) for sy in (-1, 1)]


def base_plate() -> Shape:
    s = box(0, BASE_W, 0, BASE_H, 0, BASE_T)
    for (x, y) in [p for i in range(5) for p in column_screw_points(i)] + bay_screw_points():
        # インサートの筒: φ3.2 × 3.2、その奥は φ2.4（ネジの先の逃げ）、入口に面取り
        s -= cyl(x, y, BASE_T - 3.2, BASE_T + 0.01, 3.2) + cyl(x, y, BASE_T - 4.2, BASE_T - 3.19, 2.4)
        s -= cyl(x, y, BASE_T - 0.3, BASE_T + 0.01, 3.8)
    s -= box(CH_X0, CH_X1, THUMB_SCREW_Y - 2.2, THUMB_SCREW_Y + 2.2, 1.0, 3.0)
    s -= box(CH_X0, CH_X1, THUMB_SCREW_Y - 1.2, THUMB_SCREW_Y + 1.2, 2.99, BASE_T + 0.01)
    s -= cyl(CH_X1, THUMB_SCREW_Y, 1.0, BASE_T + 0.01, 5.2)       # ナットを入れる口
    return s


def bay_plate() -> Shape:
    posts = union(cyl(x, y, BASE_T, Z_BAY, 6.0) for (x, y) in bay_screw_points())
    plate = box(BAY[0], BAY[1], BAY_Y0, BAY_Y1, Z_BAY, Z_BAY + 2.0)
    plate -= box(BAY_C[0] - 11.0, BAY_C[0] + 11.0, BAY_C[1] + 43.72 / 2 - 4.0, BAY_C[1] + 43.72 / 2 - 0.8, Z_BAY - 0.01, Z_BAY + 2.01)  # 液晶のピンの逃げ
    for (x, y) in bay_screw_points():
        plate -= cyl(x, y, Z_BAY - 0.01, Z_BAY + 2.01, 2.4)
    return posts + plate


def base_parts(module: str):
    pts = [p for i in range(5) for p in column_screw_points(i)] + bay_screw_points()
    out = [
        Part("base", base_plate(), (0.80, 0.83, 0.80), "底板"),
        Part("inserts", union(Pos(x, y, BASE_T - 3.0) * PT.insert_m2() for (x, y) in pts), (0.80, 0.62, 0.25), "ネジ"),
        Part("col_screws", union(Pos(x, y, Z0 + FLANGE_T) * PT.screw_m2(SCREW_LEN) for i in range(5) for (x, y) in column_screw_points(i)),
             (0.55, 0.55, 0.58), "ネジ"),
        Part("bay", bay_plate(), (0.85, 0.80, 0.70), "モジュール"),
        Part("hub", box(HUB[0], HUB[1], HUB[2], HUB[3], BASE_T, BASE_T + 1.6), (0.10, 0.42, 0.25), "Pico"),
        Part("pico", Pos(PICO_C[0], PICO_C[1], BASE_T + 1.6) * PT.pico(), (0.15, 0.50, 0.30), "Pico"),
    ]
    if module == "pad":
        out.append(Part("trackpad", Pos(BAY_C[0], BAY_C[1], Z_BAY + 2.0) * PT.trackpad(), (0.20, 0.20, 0.23), "モジュール"))
    else:
        z = Z_BAY + 2.0 + 5.0     # M2 × 5 のスペーサーの上
        out.append(Part("spacers", union(cyl(x, y, Z_BAY + 2.0, z, 4.0) - cyl(x, y, Z_BAY + 1.99, z + 0.01, 2.0) for (x, y) in LCD_HOLES),
                        (0.92, 0.92, 0.92), "モジュール"))
        out.append(Part("lcd", Pos(BAY_C[0], BAY_C[1], z) * PT.lcd_module(), (0.15, 0.30, 0.60), "モジュール"))
    return out


# ---- 置き方 ---------------------------------------------------------------------------------------
def thumb_pose(dx: float, dy: float, ang: float):
    """ネジは溝（y = THUMB_SCREW_Y）の上で、長穴の中心線との交点にある。t は長穴の中心からの位置。"""
    a = math.radians(ang)
    cx, cy = THUMB_X + dx, THUMB_Y + dy
    screws = []
    for sx in (-1, 1):
        px = cx + sx * T_SLOT_X * math.cos(a)
        py = cy + sx * T_SLOT_X * math.sin(a)
        t = (THUMB_SCREW_Y - py) / math.cos(a)
        screws.append((px - t * math.sin(a), THUMB_SCREW_Y, t))
    return (cx, cy, ang), screws


def thumb_fix_parts(screws):
    return [
        Part("thumb_screws", union(Pos(x, y, Z0 + FLANGE_T) * PT.screw_m2(SCREW_LEN) for (x, y, _t) in screws), (0.55, 0.55, 0.58), "ネジ"),
        Part("thumb_nuts", union(Pos(x, y, 1.2) * PT.hex_nut_m2() for (x, y, _t) in screws), (0.70, 0.70, 0.72), "ネジ"),
    ]


WIRE_D = 0.9


def cable_paths(col_dy, thumb):
    """ケーブル（4 本の電線）の通り道。列: プラグの後ろ → 下へ → 奥の帯（列ごとに高さを変えて重ねる）→ 真ん中の基板。"""
    paths = []
    zc = Z_PCB_TOP + PT.ZH_H / 2
    for i in range(5):
        x = COL_X[i] + CONN_X
        y_s = col_y(i) + col_dy[i] + HDR_BACK + PT.ZH_MATED
        z_lane = BASE_T + WIRE_D / 2 + i * (WIRE_D + 0.1)
        paths.append([(x, y_s, zc), (x, y_s + 2.0, zc), (x, LANE_Y - 3.0, z_lane), (x, LANE_Y, z_lane),
                      (HUB[0] - 1.0, LANE_Y, z_lane), (HUB[0] + 1.5, LANE_Y, BASE_T + 1.6 + WIRE_D / 2)])
    # 親指: プラグの後ろ（+y）→ 右の端の通り道 → 奥へ → 真ん中の基板の右の辺
    (cx, cy, a), _ = thumb_pose(*thumb)
    ar = math.radians(a)

    def tw(x, y):
        return cx + x * math.cos(ar) - y * math.sin(ar), cy + x * math.sin(ar) + y * math.cos(ar)
    p0 = tw(T_CONN_X, T_HDR_BACK + PT.ZH_MATED)
    p1 = tw(T_CONN_X, T_HDR_BACK + PT.ZH_MATED + 2.0)
    lane_x = BASE_W - 3.0
    route_y = BAY_Y0 + 10.0
    zl = BASE_T + WIRE_D / 2
    paths.append([(*p0, zc), (*p1, zc), (p1[0], p1[1] + 5.0, zl), (lane_x, p1[1] + 5.0, zl),
                  (lane_x, route_y, zl), (HUB[1] + 1.0, route_y, zl), (HUB[1] - 1.5, route_y, BASE_T + 1.6 + WIRE_D / 2)])
    return paths


def cables(col_dy, thumb) -> list:
    """1 本のケーブル（4 本の電線）ずつ別の部品にする（ぶつかりを測る範囲を狭くするため）。"""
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
}


def col_loc(i, dy):
    return Location((COL_X[i], col_y(i) + dy, 0))


def thumb_loc(thumb):
    (cx, cy, a), _ = thumb_pose(*thumb)
    return Pos(cx, cy, 0) * Rot(0, 0, a)


def world_parts(spec, module, local_cols, local_thumb):
    """置き方 spec の全部の部品を、(まとまりの名前, Part) の並びで返す。"""
    out = [("base", p) for p in base_parts(module)]
    for i in range(5):
        loc = col_loc(i, spec["col"][i])
        out += [(f"col{i}", Part(p.name, loc * p.shape, p.color, p.category)) for p in local_cols]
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


def pair_hits(items, same_unit: bool):
    hits = []
    for ai in range(len(items)):
        for bi in range(ai + 1, len(items)):
            (ua, pa), (ub, pb) = items[ai], items[bi]
            if (ua == ub) != same_unit or (ua == ub == "cables"):
                continue
            if frozenset([pa.name, pb.name]) in ALLOWED and (ua == ub or "cables" in (ua, ub) or {ua, ub} == {"base", "thumb_fix"}):
                continue
            t = time.time()
            v = vol(pa.shape, pb.shape)
            if time.time() - t > 5:
                print(f"  （遅い組み合わせ {pa.name} × {pb.name}: {time.time() - t:.0f} 秒）", flush=True)
            if v > 1e-3:
                hits.append((f"{unit_label(ua)}:{pa.category}（{pa.name}）", f"{unit_label(ub)}:{pb.category}（{pb.name}）", round(v, 3)))
    return hits


def check_rigid(local_cols, local_thumb, module):
    """一緒に動くまとまりの中（置き方で変わらない）を 1 回だけ確かめる。"""
    items = [("col0", p) for p in local_cols] + [("thumb", p) for p in local_thumb] + [("base", p) for p in base_parts(module)]
    return pair_hits(items, same_unit=True)


def check(spec, module, local_cols, local_thumb):
    """まとまりどうしを、置き方ごとに確かめる。"""
    items, screws = world_parts(spec, module, local_cols, local_thumb)
    hits = []
    for (_x, _y, t) in screws:
        if abs(t) > TRAVEL + 1e-6:
            hits.append(("親指のネジ", "長穴の端", round(abs(t) - TRAVEL, 2)))
    return items, hits + pair_hits(items, same_unit=False)


def main():
    local_cols, local_thumb = column_parts(), thumb_parts()
    print(f"底板 {BASE_W} × {BASE_H:.1f} mm", flush=True)
    for module in ("pad", "lcd"):
        t = time.time()
        print("まとまりの中", module, check_rigid(local_cols, local_thumb, module) or "ぶつかりなし", f"{time.time() - t:.0f} 秒", flush=True)
    for name, spec in POSES.items():
        t = time.time()
        _, hits = check(spec, "pad", local_cols, local_thumb)
        print(name, hits or "ぶつかりなし", f"{time.time() - t:.0f} 秒", flush=True)


if __name__ == "__main__":
    main()
