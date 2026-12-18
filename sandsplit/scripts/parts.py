"""部品の形。adjsplit/scripts/parts.py の同じ名前の関数から写し、寸法を docs/research.md の値で直した。

出典と未確認:
- MX: Cherry MX2A のデータシート（全高 18.5、上のハウジング 15.6 角）。プレートの上面から基板の上面まで 5.0。
  上のハウジングの細かい形（まっすぐ立つ高さ、上面の穴、LED の窓）は見た目のための値（未確認）。
  足が基板の下へ 3.3 は一般的な値（未確認）。
- ホットスワップソケット（Kailh MX 用）: 厚さ 1.8 と外形は一般的な値（未確認、届いたら測る）。
- 液晶: Waveshare 1.9inch Touch LCD（秋月 131295）。ガラス 28.80 × 52.36、基板 26.60 × 51.00、表示部 23.10 × 43.12。
  厚さは未確認。タッチ無し版の 3D データで 4.6（液晶と基板）なので、仮に 4.6。裏のコネクタの出っ張り 2.4 もタッチ無し版の値。
- トラックパッド: Azoteq TPS43-201A-S（40.30 × 43.30）。0.2 の Mylar のカバーをメーカーが貼った型で、厚さ 2.03 ＋ 0.2 = 2.23。
  裏の部品の位置と大きさは仮の値。
- マイコン: Seeed XIAO nRF52840 Plus（21 × 17.8）。部品と USB-C の高さは一般的な値（未確認）。
- 電池: 片手に単 3 を 1 本。φ14.5 × 50.5 は JIS の寸法（メーカーで少し違う）。秋月の電池ボックス（単 3 × 1 本）に入れ、
  秋月の 3.3V 出力昇圧モジュール（XCL102）で 3.3 V にする。
"""
from __future__ import annotations

import math

from build123d import Align, Axis, Box, Circle, Cylinder, Location, Plane, Pos, Rectangle, RectangleRounded, Rot, Shape, Sphere, extrude, fillet, loft


def box(x0, x1, y0, y1, z0, z1):
    return Pos((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2) * Box(x1 - x0, y1 - y0, z1 - z0)


def cyl(x, y, z0, z1, d):
    return Pos(x, y, (z0 + z1) / 2) * Cylinder(d / 2, z1 - z0)


def frustum(w0, d0, w1, d1, z0, z1, r=0.0):
    a = Plane.XY.offset(z0) * (RectangleRounded(w0, d0, r) if r else Rectangle(w0, d0))
    b = Plane.XY.offset(z1) * (RectangleRounded(w1, d1, r) if r else Rectangle(w1, d1))
    return loft([a, b])


# ---- MX スイッチとキーキャップ ------------------------------------------------------------------
MX_PCB_TO_PLATE_TOP = 5.0
MX_LEG = 3.3
MX_HOLE = 14.0
MX_CLIP_T = 1.5                      # スイッチの爪が掛かるプレートの縁の厚さ
MX_POCKET = 15.0                     # 厚いプレートで、スイッチの穴の下を掘る四角（爪と下のハウジングの逃げ）


MX_TOP_H = 6.6                       # プレートの上面から上のハウジングの上面まで
MX_STEM_TOP = 11.6                   # プレートの上面から軸の先まで（押していないとき）
MX_SKIRT = 1.0                       # 上のハウジングの下の、まっすぐ立つ所の高さ
MX_OPEN = (7.0, 5.0)                 # 上のハウジングの上面の、軸の土台が見える穴（x, y）
MX_SLIDER = (6.6, 4.6)               # 軸の土台（スライダーの上の面）
MX_LED = (5.0, 1.6, 3.8)             # LED の窓（x, y、中心の y）。上面の奥（+y）の側


def mx_switch(z_pcb_top: float, z_plate_top: float) -> Shape:
    """ハウジングと足。中心が原点（x, y）。基板の上面 z_pcb_top、プレートの上面 z_plate_top。軸は mx_stem で別に作る
    （色を分けるため）。見た目は Cherry MX に寄せた: 上のハウジングは下の 1 mm がまっすぐ立ち、その上が細くなる。上面には
    軸の土台が見える穴と、奥の側に LED の窓のくぼみがある。外形（15.6 角、高さ 6.6）は前の簡単な形と同じ。"""
    zt = z_plate_top
    bottom = box(-6.95, 6.95, -6.95, 6.95, z_pcb_top, zt)
    skirt = Pos(0, 0, zt + MX_SKIRT / 2) * extrude(RectangleRounded(15.6, 15.6, 0.8), MX_SKIRT / 2, both=True)
    top = skirt + frustum(15.6, 15.6, 11.4, 10.2, zt + MX_SKIRT - 0.01, zt + MX_TOP_H, r=0.8)
    top -= box(-MX_OPEN[0] / 2, MX_OPEN[0] / 2, -MX_OPEN[1] / 2, MX_OPEN[1] / 2, zt + MX_TOP_H - 1.0, zt + MX_TOP_H + 0.01)
    lx, ly, lc = MX_LED
    top -= box(-lx / 2, lx / 2, lc - ly / 2, lc + ly / 2, zt + MX_TOP_H - 0.6, zt + MX_TOP_H + 0.01)
    zb = z_pcb_top - MX_LEG
    legs = (cyl(0, 0, zb, z_pcb_top, 4.0) + cyl(-3.81, 2.54, zb, z_pcb_top, 1.5) + cyl(2.54, 5.08, zb, z_pcb_top, 1.5)
            + cyl(-5.08, 0, zb + 0.6, z_pcb_top, 1.7) + cyl(5.08, 0, zb + 0.6, z_pcb_top, 1.7))
    return bottom + top + legs


def mx_stem(z_plate_top: float) -> Shape:
    """軸。上のハウジングの穴の中に見える土台と、十字。中心が原点（x, y）。ハウジングとは重ならない。"""
    zt = z_plate_top
    sx, sy = MX_SLIDER
    slider = box(-sx / 2, sx / 2, -sy / 2, sy / 2, zt + MX_TOP_H - 1.0, zt + MX_TOP_H - 0.2)
    z0 = zt + MX_TOP_H - 0.21
    cross = box(-2.0, 2.0, -0.6, 0.6, z0, zt + MX_STEM_TOP) + box(-0.65, 0.65, -2.0, 2.0, z0, zt + MX_STEM_TOP)
    return slider + cross


MX_HOLES = [(0, 0, 4.2), (-3.81, 2.54, 1.6), (2.54, 5.08, 1.6), (-5.08, 0, 1.8), (5.08, 0, 1.8)]
KEYCAP_H = 7.6
KEYCAP_Z = 7.0                       # プレートの上面からキーキャップの下の端まで


def keycap(z_plate_top: float) -> Shape:
    """DSA の形。下 18.2 角、上 12.7 角、高さ 7.6。"""
    z0 = z_plate_top + KEYCAP_Z
    h = KEYCAP_H
    outer = frustum(18.2, 18.2, 12.7, 12.7, z0, z0 + h, r=1.2)
    inner = frustum(16.0, 16.0, 11.0, 11.0, z0 - 0.01, z0 + h - 1.4, r=0.8)
    cap = outer - inner
    cap -= Pos(0, 0, z0 + h - 0.8 + 30.0) * Sphere(30.0)
    tube = cyl(0, 0, z0, z0 + h - 1.39, 5.5)
    hole = box(-2.05, 2.05, -0.65, 0.65, z0 - 0.02, z_plate_top + 11.6) + box(-0.7, 0.7, -2.05, 2.05, z0 - 0.02, z_plate_top + 11.6)
    return cap + (tube - hole)


# ---- ホットスワップソケット（基板の裏） ------------------------------------------------------------
HOTSWAP_T = 1.8


def hotswap_socket() -> Shape:
    """Kailh MX 用。上面（基板の下面に付く面）が z = 0、スイッチの中心が原点。2 つの穴を包む本体と、左右のはんだ付けの端子。"""
    body = box(-6.3, -1.3, 0.3, 4.8, -HOTSWAP_T, 0) + box(0.0, 5.1, 2.8, 7.3, -HOTSWAP_T, 0) + box(-3.0, 1.0, 2.8, 4.8, -HOTSWAP_T, 0)
    tabs = box(-8.3, -6.3, 1.5, 3.6, -HOTSWAP_T, -HOTSWAP_T + 0.3) + box(5.1, 7.1, 4.0, 6.1, -HOTSWAP_T, -HOTSWAP_T + 0.3)
    return body + tabs


# ---- ネジとスペーサー ----------------------------------------------------------------------------
SLIM_HEAD_D, SLIM_HEAD_H = 4.5, 0.6  # M2 スリムヘッド（遊舎工房、黒）の頭。商品ページに寸法がなく、写真からの仮の値。届いたら測って替える
CBORE_D = SLIM_HEAD_D + 0.4          # ざぐりの径（刷ったときの縮みと位置のずれの分）
CBORE_DEPTH = SLIM_HEAD_H + 0.2      # ざぐりの深さ（頭が面から 0.2 沈む）
SCREW_TOP_L, SCREW_BOTTOM_L = 5.0, 4.0   # プレート 3.0 − ざぐり 0.8 ＋ 2.8、底板 2.0 − 0.8 ＋ 2.8。どちらもスペーサーに 2.8 入る


def screw_m2_slim(length: float, head_up: bool = True) -> Shape:
    """M2 スリムヘッド。頭の座面が原点。head_up なら頭が +z で軸が -z（上から締める）、そうでなければ逆（底板の下から締める）。"""
    s = 1 if head_up else -1
    head = cyl(0, 0, min(0, s * SLIM_HEAD_H), max(0, s * SLIM_HEAD_H), SLIM_HEAD_D)
    return head + cyl(0, 0, min(0, -s * length), max(0, -s * length), 1.9)


def counterbore_m2(z0: float, z1: float, top: bool) -> Shape:
    """板（下面 z0、上面 z1）に開ける通し穴 φ2.2 と、スリムヘッドが沈むざぐり。top なら上の面、そうでなければ下の面にざぐる。"""
    hole = cyl(0, 0, z0 - 0.01, z1 + 0.01, 2.2)
    if top:
        return hole + cyl(0, 0, z1 - CBORE_DEPTH, z1 + 0.01, CBORE_D)
    return hole + cyl(0, 0, z0 - 0.01, z0 + CBORE_DEPTH, CBORE_D)


SPACER_D = 4.0                       # M2 の丸いスペーサー（φ4、両めねじ）。柱の場所は φ4.5 でとる


def spacer_m2(h: float) -> Shape:
    """下面が z = 0。めねじの穴 φ1.6 は通してある（ネジの先が入る）。"""
    return cyl(0, 0, 0, h, SPACER_D) - cyl(0, 0, -0.01, h + 0.01, 2.0)


def rubber_foot() -> Shape:
    """φ8 × 2.0 の丸いゴム足。上面が z = 0。"""
    return cyl(0, 0, -2.0, 0, 8.0)


# ---- モジュール ------------------------------------------------------------------------------------
TPS43_W, TPS43_H, TPS43_T = 40.3, 43.3, 2.23   # Mylar のカバー付き（-S）
TPS43_BACK = 0.6                     # 裏の部品の高さ（仮の値）
TPS43_BACK_PARTS = [(-6, 6, -6, 6), (-11, -4, 8, 12)]   # 裏の部品の外形（x0, x1, y0, y1、3D の向き、仮の値）


def trackpad_tps43() -> Shape:
    """縦向き。基板の裏の面が z = 0、中心が原点。厚さ TPS43_T（基板、テープ、Mylar）の下に、裏の部品が 0.6 出る（位置と高さは仮の値）。"""
    body = extrude(RectangleRounded(TPS43_W, TPS43_H, 1.0), TPS43_T)
    for x0, x1, y0, y1 in TPS43_BACK_PARTS:
        body += box(x0, x1, y0, y1, -TPS43_BACK, 0)
    return body


LCD_W, LCD_H = 28.8, 52.36
LCD_PCB_W, LCD_PCB_H, LCD_PCB_T = 26.6, 51.0, 1.6
LCD_AA = (23.10, 43.12)
LCD_T = 4.6
LCD_CONN = (8.0, 4.5, 2.4)           # 裏のコネクタ（幅、奥行き、出っ張り）。タッチ無し版の値で、場所は基板の下の端の中央（仮）


def lcd_module(t: float = LCD_T) -> Shape:
    """基板の下面が z = 0、中心が原点。基板の上に、ガラスの外形の液晶。"""
    pcb = box(-LCD_PCB_W / 2, LCD_PCB_W / 2, -LCD_PCB_H / 2, LCD_PCB_H / 2, 0, LCD_PCB_T)
    panel = box(-LCD_W / 2, LCD_W / 2, -LCD_H / 2, LCD_H / 2, LCD_PCB_T, t)
    return pcb + panel


def lcd_back_connector() -> Shape:
    w, d, h = LCD_CONN
    y = LCD_PCB_H / 2 - 3.0 - d / 2
    return box(-w / 2, w / 2, y - d / 2, y + d / 2, -h, 0)


# ---- マイコンと電池 --------------------------------------------------------------------------------
XIAO_L, XIAO_W = 21.0, 17.8
XIAO_H = 4.4                         # 基板 1.2 ＋ USB-C 3.2


def xiao() -> Shape:
    """基板の下面が z = 0、中心が原点、USB-C は +x の端。"""
    pcb = box(-XIAO_L / 2, XIAO_L / 2, -XIAO_W / 2, XIAO_W / 2, 0, 1.2)
    can = box(-XIAO_L / 2 + 1.0, XIAO_L / 2 - 8.0, -6.0, 6.0, 1.2, 3.2)
    usb = box(XIAO_L / 2 - 7.5, XIAO_L / 2 + 1.0, -4.5, 4.5, 1.2, XIAO_H)
    return pcb + can + usb


CELL_D, CELL_L = 14.5, 50.5             # 単 3（JIS の寸法）
N_CELLS = 1                            # 片手に 1 本（2026-12-18 に利用者が単 3 を 1 本ずつと決めた）
# 電池ボックス 単 3 × 1 本 ピン（秋月 100308、BH-311-1P24）。商品ページの外形 57 × 17（幅）× 14（高さ）、上が開いていて上から入れる。
# 中の寸法（電池の入る所）は分からないので、外形と電池から決めた仮の値。電池は上に少し出る
HOLDER_L, HOLDER_W, HOLDER_H = 57.0, 17.0, 14.0
HOLDER_FLOOR = 1.0
# 3.3V 出力昇圧 DCDC コンバーター（秋月 113066、AE-XCL102D333CR-G）。基板 10 × 7.5。部品の高さは仮の値
BOOST_L, BOOST_W, BOOST_H = 10.0, 7.5, 2.2
CRADLE_FIT = 0.3                       # 電池ボックスと溝の隙間（片側）
CRADLE_WALL, CRADLE_FLOOR = 1.2, 1.6   # 横の壁、底（線の溝 1.0 を掘る）
GROOVE_W, GROOVE_D = 2.0, 1.0          # 底の上面の線の溝
BOOST_BAY = BOOST_L + 1.0              # 閉じた端の、昇圧モジュールを置く所の長さ
SLOT_W = HOLDER_W + 2 * CRADLE_FIT
SLOT_L = BOOST_BAY + N_CELLS * (HOLDER_L + CRADLE_FIT)
CRADLE_W = SLOT_W + 2 * CRADLE_WALL
CRADLE_L = SLOT_L + 2 * CRADLE_WALL
CRADLE_H = CRADLE_FLOOR + HOLDER_H      # 電池ボックスの上面にそろえる


def _xcyl(x0, x1, y, z, d):
    """x 向きの円柱。"""
    return Pos((x0 + x1) / 2, y, z) * (Rot(0, 90, 0) * Cylinder(d / 2, x1 - x0))


def battery_cradle() -> Shape:
    """電池ボックスと昇圧モジュールを入れる溝（上が開いている）。閉じた端（昇圧モジュールの側）が x = 0、
    下面が z = 0、y の中心が 0。底の上面に線を通す溝を掘る。"""
    out = box(0, CRADLE_L, -CRADLE_W / 2, CRADLE_W / 2, 0, CRADLE_H)
    out -= box(CRADLE_WALL, CRADLE_WALL + SLOT_L, -SLOT_W / 2, SLOT_W / 2, CRADLE_FLOOR, CRADLE_H + 0.01)
    out -= box(CRADLE_WALL, CRADLE_WALL + SLOT_L, -GROOVE_W / 2, GROOVE_W / 2, CRADLE_FLOOR - GROOVE_D, CRADLE_FLOOR + 0.01)
    return out


def _holder_x0(i: int) -> float:
    return CRADLE_WALL + BOOST_BAY + CRADLE_FIT + i * (HOLDER_L + CRADLE_FIT)


def battery_holders() -> Shape:
    """溝の中の電池ボックス（上が開いた箱として近似）。"""
    out = None
    for i in range(N_CELLS):
        x0 = _holder_x0(i)
        h = box(x0, x0 + HOLDER_L, -HOLDER_W / 2, HOLDER_W / 2, CRADLE_FLOOR, CRADLE_FLOOR + HOLDER_H)
        h -= box(x0 + (HOLDER_L - CELL_L - 0.3) / 2, x0 + (HOLDER_L + CELL_L + 0.3) / 2, -(CELL_D + 0.3) / 2, (CELL_D + 0.3) / 2,
                 CRADLE_FLOOR + HOLDER_FLOOR, CRADLE_FLOOR + HOLDER_H + 0.01)
        out = h if out is None else out + h
    return out


def battery_cells() -> Shape:
    """電池ボックスの中の電池。"""
    zc = CRADLE_FLOOR + HOLDER_FLOOR + CELL_D / 2
    out = None
    for i in range(N_CELLS):
        x0 = _holder_x0(i) + (HOLDER_L - CELL_L) / 2
        c = _xcyl(x0, x0 + CELL_L, 0, zc, CELL_D)
        out = c if out is None else out + c
    return out


def boost_module() -> Shape:
    """閉じた端に平らに置いた昇圧モジュール。"""
    x0 = CRADLE_WALL + (BOOST_BAY - BOOST_L) / 2
    return box(x0, x0 + BOOST_L, -BOOST_W / 2, BOOST_W / 2, CRADLE_FLOOR, CRADLE_FLOOR + BOOST_H)
