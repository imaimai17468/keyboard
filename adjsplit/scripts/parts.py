"""部品の形。資料の寸法で作る。資料で確かめられなかった寸法は assembly.UNVERIFIED に書く。

出典:
- MX: Cherry MX2A のデータシート（全高 18.5、幅・奥行き 15.63）。プレート上面から基板上面まで 5.0、
  上のハウジングの高さ 6.6、軸の先端はプレート上面から 11.6、ピンは基板の下へ 3.3 は一般的な値（未確認）。
- ZH: JST の ZH コネクタのカタログ（横向きのヘッダー S4B-ZR: 幅 7.5、奥行き 4.6、高さ 3.7、
  プラグを挿すと奥行き 7.1。ハウジング ZHR-4: 幅 7.5、厚さ 3.4、長さ 4.2）。
- 液晶: M154-240240-RGB の仕様書（基板 32 × 43.72、厚さ 3.5 以下、表示部 27.72 角、φ2 の穴 4 つ、8 ピン 2.54 mm）。
- Pico・ダイオード（SOD-123）: KiCad の 3D モデル（models/）。
"""
from __future__ import annotations

import math
from pathlib import Path

from build123d import (Axis, Compound, Box, Cylinder, Plane, Pos, Rot, Sphere, Rectangle, RectangleRounded, RegularPolygon,
                       Shape, extrude, fillet, import_step, loft, Sketch, Location, Polyline, Circle, sweep, Wire,
                       BuildLine, Line, BuildSketch, Align)

MODELS = Path(__file__).resolve().parent.parent / "models"


def box(x0, x1, y0, y1, z0, z1):
    return Pos((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2) * Box(x1 - x0, y1 - y0, z1 - z0)


def cyl(x, y, z0, z1, d):
    return Pos(x, y, (z0 + z1) / 2) * Cylinder(d / 2, z1 - z0)


def frustum(w0, d0, w1, d1, z0, z1, r=0.0):
    """下の面 w0 × d0、上の面 w1 × d1 の四角錐台（角を丸める）。"""
    a = Plane.XY.offset(z0) * (RectangleRounded(w0, d0, r) if r else Rectangle(w0, d0))
    b = Plane.XY.offset(z1) * (RectangleRounded(w1, d1, r) if r else Rectangle(w1, d1))
    return loft([a, b])


# ---- MX スイッチ --------------------------------------------------------------------------------
def mx_switch(z_pcb_top: float, z_plate_top: float) -> Shape:
    """中心が原点（x, y）。基板の上面 z_pcb_top、プレートの上面 z_plate_top。"""
    zt = z_plate_top
    # 下のハウジング（プレートの穴を通る。爪の分だけ穴より 0.05 小さく）
    bottom = box(-6.95, 6.95, -6.95, 6.95, z_pcb_top, zt)
    # 上のハウジング: プレートの上で 15.6 角、上へ向かって細くなる
    top = frustum(15.6, 15.6, 11.4, 10.2, zt, zt + 6.6, r=0.8)
    # 軸: 根元の角柱と十字
    cross = box(-2.0, 2.0, -0.6, 0.6, zt + 6.59, zt + 11.6) + box(-0.65, 0.65, -2.0, 2.0, zt + 6.59, zt + 11.6)
    # 下に出る足: 中心の柱 φ4、端子 2 本、位置決めの足 2 本（PCB 取り付け型）
    zb = z_pcb_top - 3.3
    legs = (cyl(0, 0, zb, z_pcb_top, 4.0) + cyl(-3.81, 2.54, zb, z_pcb_top, 1.5) + cyl(2.54, 5.08, zb, z_pcb_top, 1.5)
            + cyl(-5.08, 0, zb + 0.6, z_pcb_top, 1.7) + cyl(5.08, 0, zb + 0.6, z_pcb_top, 1.7))
    return bottom + top + cross + legs


MX_HOLES = [(0, 0, 4.2), (-3.81, 2.54, 1.6), (2.54, 5.08, 1.6), (-5.08, 0, 1.8), (5.08, 0, 1.8)]


# ---- キーキャップ（DSA の形） -------------------------------------------------------------------
def keycap(z_plate_top: float) -> Shape:
    """下 18.2 角、上 12.7 角、高さ 7.6。上面は球面にくぼむ。裏は空で、十字の穴のある筒。"""
    z0 = z_plate_top + 7.0
    h = 7.6
    outer = frustum(18.2, 18.2, 12.7, 12.7, z0, z0 + h, r=1.2)
    inner = frustum(16.0, 16.0, 11.0, 11.0, z0 - 0.01, z0 + h - 1.4, r=0.8)
    cap = outer - inner
    # 上面のくぼみ（半径 30 の球、深さ 0.8）
    cap -= Pos(0, 0, z0 + h - 0.8 + 30.0) * Sphere(30.0)
    # 軸を受ける筒と十字の穴（軸の先端 z_plate_top + 11.6 に、穴の奥が当たる）
    tube = cyl(0, 0, z0 - 0.0, z0 + h - 1.39, 5.5)
    hole = box(-2.05, 2.05, -0.65, 0.65, z0 - 0.02, z_plate_top + 11.6) + box(-0.7, 0.7, -2.05, 2.05, z0 - 0.02, z_plate_top + 11.6)
    return cap + (tube - hole)


# ---- ZH コネクタ（横向き 4 極のヘッダー S4B-ZR と、ハウジング ZHR-4） ------------------------------
ZH_W, ZH_D, ZH_H = 7.5, 4.6, 3.7      # ヘッダーの幅・奥行き・高さ
ZH_MATED = 7.1                        # プラグを挿したときの奥行き（ヘッダーの後ろからプラグの後ろまで）
ZHR_W, ZHR_T = 7.5, 3.4               # ハウジングの幅・厚さ


def zh_header() -> Shape:
    """口が +y を向く。後ろの面が y = 0、基板の上面が z = 0、中心が x = 0。"""
    body = box(-ZH_W / 2, ZH_W / 2, 0, ZH_D, 0, ZH_H)
    body -= box(-ZH_W / 2 + 0.5, ZH_W / 2 - 0.5, 1.2, ZH_D + 0.01, 0.15, ZH_H - 0.15)  # プラグが入る口
    pins = None
    for k in range(4):
        x = -2.25 + 1.5 * k
        p = box(x - 0.25, x + 0.25, 0.6, 3.6, 1.57, 2.07)                 # 口の中のピン
        p += box(x - 0.25, x + 0.25, 0.67, 1.17, -3.4, 2.07)              # 基板を通る足
        pins = p if pins is None else pins + p
    return body + pins


def zh_plug() -> Shape:
    """ヘッダーに挿した状態のハウジング（ヘッダーと同じ座標）。"""
    return box(-ZHR_W / 2 + 0.55, ZHR_W / 2 - 0.55, 1.25, ZH_MATED, 0.2, ZH_H - 0.2) - box(-3.0, 3.0, 1.24, 3.7, 1.2, 2.5)


ZH_HOLES = [(-2.25 + 1.5 * k, 0.92, 0.8) for k in range(4)]


# ---- ネジ・インサート・ナット ----------------------------------------------------------------------
def screw_m2(length: float) -> Shape:
    """M2 なべ頭（頭 φ3.8 × 1.3、十字穴）。頭の下面が原点。"""
    head = Pos(0, 0, 0) * Cylinder(1.9, 1.3, align=(Align.CENTER, Align.CENTER, Align.MIN))
    head = fillet(head.edges().group_by(Axis.Z)[-1], 0.5)
    head -= box(-1.1, 1.1, -0.3, 0.3, 0.7, 1.4) + box(-0.3, 0.3, -1.1, 1.1, 0.7, 1.4)
    shank = cyl(0, 0, -length, 0, 1.9)
    return head + shank


def insert_m2() -> Shape:
    """インサート φ3 × 3（ローレット）。下面が原点。"""
    body = cyl(0, 0, 0, 3.0, 3.0) - cyl(0, 0, -0.01, 3.01, 1.7)
    for z in (0.6, 1.8):
        body -= cyl(0, 0, z, z + 0.5, 3.2) - cyl(0, 0, z - 0.01, z + 0.51, 2.7)
    return body


def hex_nut_m2() -> Shape:
    """M2 六角ナット（二面幅 4.0、厚さ 1.6）。下面が原点。"""
    return extrude(RegularPolygon(4.0 / math.sqrt(3), 6), 1.6) - cyl(0, 0, -0.01, 1.61, 1.7)


# ---- 電線 -----------------------------------------------------------------------------------------
def wire_polylines(points, n=4, pitch=1.0):
    """束の n 本それぞれの折れ線。並びは通り道に直角・水平方向にずらす。"""
    clean = [points[0]]
    for p in points[1:]:      # 同じ点が続くと立体が作れないので除く
        if math.dist(p, clean[-1]) > 1e-3:
            clean.append(p)
    points = [clean[0]]       # 同じ向きに続く点も除く
    for i in range(1, len(clean) - 1):
        a, b, c = points[-1], clean[i], clean[i + 1]
        u = [b[j] - a[j] for j in range(3)]
        v = [c[j] - b[j] for j in range(3)]
        cr = math.dist((0, 0, 0), (u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0]))
        if cr > 1e-6 * math.dist(a, b) * math.dist(b, c):
            points.append(b)
    points.append(clean[-1])
    lines = []
    for k in range(n):
        off = (k - (n - 1) / 2) * pitch
        pts = []
        for i, p in enumerate(points):
            a = points[max(i - 1, 0)]
            b = points[min(i + 1, len(points) - 1)]
            dx, dy = b[0] - a[0], b[1] - a[1]
            ln = math.hypot(dx, dy)
            nx, ny = (-dy / ln, dx / ln) if ln > 1e-6 else (1.0, 0.0)
            pts.append((p[0] + nx * off, p[1] + ny * off, p[2]))
        lines.append(pts)
    return lines, points


def wires(points, n=4, pitch=1.0, d=0.9):
    """折れ線に沿った n 本の電線（φd）。区間ごとの円柱と角の球の集まり（合体はしない: OCC の合体がこの形で失敗したため）。"""
    lines, points = wire_polylines(points, n, pitch)
    out = []
    for pts in lines:
        segs = []
        for i, (a, b) in enumerate(zip(pts, pts[1:])):
            v = (b[0] - a[0], b[1] - a[1], b[2] - a[2])
            ln = math.sqrt(sum(c * c for c in v))
            segs.append(extrude(Plane(origin=a, z_dir=v) * Circle(d / 2), ln))
            if i < len(pts) - 2:
                segs.append(Pos(*b) * Sphere(d / 2))
        out += segs
    # 合体はしない（OCC の合体がこの形で失敗したため）。円柱と球の集まりとして扱う
    total = sum(x.volume for x in out)
    expect = n * math.pi * (d / 2) ** 2 * sum(math.dist(a, b) for a, b in zip(points, points[1:]))
    if not (0.8 * expect < total < 1.5 * expect):
        raise ValueError(f"電線の立体がおかしい: 体積 {total:.1f}（想定 {expect:.1f}）")
    return Compound(children=out)


# ---- 買う部品 ---------------------------------------------------------------------------------------
def pico() -> Shape:
    """Raspberry Pi Pico（KiCad の 3D モデル）。基板の下面中心が原点、USB は +y。"""
    return import_step(str(MODELS / "RaspberryPi_Pico.step"))


def diode_sod123() -> Shape:
    """SOD-123（KiCad の 3D モデル）。基板に載る面が z = 0。"""
    return import_step(str(MODELS / "D_SOD-123.step"))


def trackpad() -> Shape:
    """Cirque TM040040（φ40）。表面の板 + 基板 + 裏のコネクタ。下面が z = 0（厚さは未確認）。"""
    pcb = cyl(0, 0, 0.6, 2.2, 40.0)
    overlay = cyl(0, 0, 2.2, 2.8, 40.0)
    parts = box(-6, 6, -4, 4, 0, 0.6) + box(4, 14, -8, -4, 0, 0.6)         # 裏の IC とコネクタ
    tail = box(-4.5, 4.5, -26, -19, 0.5, 0.6)                               # 12 ピンのフィルム
    return pcb + overlay + parts + tail


TPS43_W, TPS43_H, TPS43_T = 43.0, 40.0, 2.5


def trackpad_tps43() -> Shape:
    """Azoteq TPS43（43 × 40 mm、資料の値）。表面の板 + 基板 + 裏の部品。下面が z = 0（厚さ 2.5 は仮の値）。"""
    body = extrude(RectangleRounded(TPS43_W, TPS43_H, 1.0), TPS43_T - 0.6).moved(Location((0, 0, 0.6)))
    parts = box(-8, 8, -6, 6, 0, 0.6) + box(-18, -8, 12, 17, 0, 0.6)
    return body + parts


def lcd_module() -> Shape:
    """M154-240240-RGB。基板の下面が z = 0。基板の中心が原点。ピンヘッダーは付けず、電線を 8 つのパッドに直接はんだ付けする。"""
    W, H = 32.0, 43.72
    pcb = box(-W / 2, W / 2, -H / 2, H / 2, 0, 1.0)
    for sx in (-1, 1):
        for sy in (-1, 1):
            pcb -= cyl(sx * (W / 2 - 2.5), sy * (H / 2 - 2.5), -0.01, 1.01, 2.0)
    # バックライト付きの液晶（基板の下の端から 2.0、幅 31.52 × 33.72、厚さ 2.5）
    y0 = -H / 2 + 2.5 + 2.0
    panel = box(-31.52 / 2, 31.52 / 2, y0, y0 + 33.72, 1.0, 3.5)
    glass = box(-27.72 / 2, 27.72 / 2, y0 + 3.0, y0 + 3.0 + 27.72, 3.5, 3.51)
    return pcb + panel + glass


LCD_GLASS_CENTER_Y = -43.72 / 2 + 2.5 + 2.0 + 3.0 + 27.72 / 2   # 基板の中心から、表示部の中心まで
LCD_TOP = 3.51
