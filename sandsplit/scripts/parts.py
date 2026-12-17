"""部品の形。adjsplit/scripts/parts.py の同じ名前の関数から写し、寸法を docs/research.md の値で直した。

出典と未確認:
- MX: Cherry MX2A のデータシート（全高 18.5、上のハウジング 15.6 角）。プレートの上面から基板の上面まで 5.0。
  足が基板の下へ 3.3 は一般的な値（未確認）。
- ホットスワップソケット（Kailh MX 用）: 厚さ 1.8 と外形は一般的な値（未確認、届いたら測る）。
- 液晶: Waveshare 1.9inch Touch LCD（秋月 131295）。ガラス 28.80 × 52.36、基板 26.60 × 51.00、表示部 23.10 × 43.12。
  厚さは未確認。タッチ無し版の 3D データで 4.6（液晶と基板）なので、仮に 4.6。裏のコネクタの出っ張り 2.4 もタッチ無し版の値。
- トラックパッド: Azoteq TPS43（40.30 × 43.30、接着層込み 2.03）。裏の部品の位置と大きさは仮の値。
- マイコン: Seeed XIAO nRF52840 Plus（21 × 17.8）。部品と USB-C の高さは一般的な値（未確認）。
- 電池: 仮に 403040（4.0 × 30 × 40）。買う物は未定。
"""
from __future__ import annotations

import math

from build123d import Align, Axis, Box, Circle, Cylinder, Location, Plane, Pos, Rectangle, RectangleRounded, Shape, Sphere, extrude, fillet, loft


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


def mx_switch(z_pcb_top: float, z_plate_top: float) -> Shape:
    """中心が原点（x, y）。基板の上面 z_pcb_top、プレートの上面 z_plate_top。"""
    zt = z_plate_top
    bottom = box(-6.95, 6.95, -6.95, 6.95, z_pcb_top, zt)
    top = frustum(15.6, 15.6, 11.4, 10.2, zt, zt + 6.6, r=0.8)
    cross = box(-2.0, 2.0, -0.6, 0.6, zt + 6.59, zt + 11.6) + box(-0.65, 0.65, -2.0, 2.0, zt + 6.59, zt + 11.6)
    zb = z_pcb_top - MX_LEG
    legs = (cyl(0, 0, zb, z_pcb_top, 4.0) + cyl(-3.81, 2.54, zb, z_pcb_top, 1.5) + cyl(2.54, 5.08, zb, z_pcb_top, 1.5)
            + cyl(-5.08, 0, zb + 0.6, z_pcb_top, 1.7) + cyl(5.08, 0, zb + 0.6, z_pcb_top, 1.7))
    return bottom + top + cross + legs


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
def screw_m2(length: float) -> Shape:
    """M2 なべ頭（頭 φ3.8 × 1.3）。頭の下面が原点で、軸は -z へ。"""
    head = Cylinder(1.9, 1.3, align=(Align.CENTER, Align.CENTER, Align.MIN))
    head = fillet(head.edges().group_by(Axis.Z)[-1], 0.5)
    head -= box(-1.1, 1.1, -0.3, 0.3, 0.7, 1.4) + box(-0.3, 0.3, -1.1, 1.1, 0.7, 1.4)
    return head + cyl(0, 0, -length, 0, 1.9)


SPACER_D = 4.0                       # M2 の丸いスペーサー（φ4、両めねじ）。柱の場所は φ4.5 でとる


def spacer_m2(h: float) -> Shape:
    """下面が z = 0。めねじの穴 φ1.6 は通してある（ネジの先が入る）。"""
    return cyl(0, 0, 0, h, SPACER_D) - cyl(0, 0, -0.01, h + 0.01, 2.0)


def rubber_foot() -> Shape:
    """φ8 × 2.0 の丸いゴム足。上面が z = 0。"""
    return cyl(0, 0, -2.0, 0, 8.0)


# ---- モジュール ------------------------------------------------------------------------------------
TPS43_W, TPS43_H, TPS43_T = 40.3, 43.3, 2.03


def trackpad_tps43() -> Shape:
    """縦向き。下面が z = 0、中心が原点。裏の部品は 0.6 の高さ（仮の値）。"""
    body = extrude(RectangleRounded(TPS43_W, TPS43_H, 1.0), TPS43_T - 0.6).moved(Location((0, 0, 0.6)))
    return body + box(-6, 6, -6, 6, 0, 0.6) + box(-11, -4, 8, 12, 0, 0.6)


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


BAT_L, BAT_W, BAT_T = 40.0, 30.0, 4.0


def battery(l: float = BAT_L, w: float = BAT_W, t: float = BAT_T) -> Shape:
    """下面が z = 0、中心が原点。"""
    return extrude(RectangleRounded(l, w, 1.5), t)



def screw_m2_flat(length: float) -> Shape:
    """M2 皿ネジ（頭 φ3.8、90°）。頭の上面（座面の反対）が z = 0 で、軸は +z へ（底板の下から締める）。底板より下に出ない。"""
    cone = loft([Plane.XY * Circle(1.9), Plane.XY.offset(0.95) * Circle(0.95)])
    return cone + cyl(0, 0, 0.5, length, 1.9)


def countersink_m2(z0: float, t: float) -> Shape:
    """板（下面 z0、厚さ t）に開ける皿ネジの穴。原点が中心。"""
    cone = loft([Plane.XY.offset(z0 - 0.01) * Circle(2.0), Plane.XY.offset(z0 + 1.0) * Circle(1.1)])
    return cone + cyl(0, 0, z0 - 0.01, z0 + t + 0.01, 2.2)
