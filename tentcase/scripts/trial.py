#!/usr/bin/env python3
"""ケースと一体で刷る、3 段の傾斜の足の試し片。

座標は mm。x は外側の端（0）から内側の端（130）、y は手前から奥、z は上。台に付く面が z = 0。
足と棒は、たたんだ状態で本体と一度に刷る。足の中央のすき間に棒が入り、どちらも両側から支えられた丸い軸で回る。

usage: .venv/bin/python tentcase/scripts/trial.py   （tentcase/build/tent-trial.stl と、置いた姿勢の確認の結果を出す）
"""
import math
from pathlib import Path

from build123d import (Align, Box, Circle, Compound, Cylinder, Plane, Polyline, Pos, Rot, Text, export_step, export_stl,
                       extrude, make_face)

OUT = Path(__file__).resolve().parent.parent / "build"
W, H, FLOOR, WALL = 130.0, 11.6, 2.0, 2.0
LOW = 6.0                         # 足の無い所の壁の高さ（印刷の時間を減らすため。本番は H）
GAPS = (0.3, 0.4, 0.5)            # 列ごとの、動く部品の横のすき間。軸のまわりは +0.1
PITCH = 24.0                      # 列の間隔
ANGLES = (5, 10, 15)
HX, PZ = 90.0, 4.0                # 足の軸
PIN = 4.0                         # 軸の直径
LEG_L, LEG_R, LEG_W = 36.0, 4.0, 7.4
CHEEK = 1.8                       # 足の左右の板
ARM_X, ARM_R, TIP_R = 15.0, 4.0, 1.5   # 棒の軸（足の軸から）、根元と先の丸み
ARM_TAPER = 13.3                  # 棒の根元の太い所が、先の太さまで細くなる位置（軸から）。細いままだと根元が先に折れる（strength.py）
TIP = (18.3, TIP_R - PZ)          # 棒の先の中心（棒の軸から、たたんだとき）
ROOF, ROOF_END = 8.8, 125.0       # 足の上の天井の下の面、天井の内側の端
SEAT_Z = ROOF + 1.6 - TIP_R       # 溝に入った先の中心
CH0 = HX - LEG_R - 0.8            # 足の部屋の外側の端
BOTTOM_C = 0.4                    # 台に付く角の面取り（1 層目の広がりで、すき間が埋まるのを防ぐ）


def tilt(phi):
    """足を phi（rad）開いたときの本体の傾き（rad）。外側の下の角と足の先の丸みが机に付く。"""
    x, z = HX + LEG_L * math.cos(phi), PZ - LEG_L * math.sin(phi)
    return math.atan2(-z, x) + math.asin(LEG_R / math.hypot(x, z))


def leg_angle(deg):
    lo, hi = 0.0, math.radians(80)
    for _ in range(60):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if tilt(mid) < math.radians(deg) else (lo, mid)
    return lo


def seat(deg):
    """その角度で、棒の先の中心が来る x と、棒の回転（rad、たたんだ位置から）。"""
    phi = leg_angle(deg)
    mx, mz = HX + ARM_X * math.cos(phi), PZ - ARM_X * math.sin(phi)
    d, dz = math.hypot(*TIP), SEAT_Z - mz
    dx = math.sqrt(d * d - dz * dz)
    return mx + dx, math.atan2(dz, dx) - math.atan2(TIP[1], TIP[0])


def xz(sk, y0, t):
    """x-z 平面の図形を y0 から +y へ t だけ伸ばす。"""
    return extrude(Plane((0, y0 + t, 0), x_dir=(1, 0, 0), z_dir=(0, -1, 0)) * sk, t)


def hull(c1, r1, c2, r2):
    """2 つの円と、その共通の接線で囲んだ形。"""
    (x1, z1), (x2, z2) = c1, c2
    d, th = math.hypot(x2 - x1, z2 - z1), math.atan2(z2 - z1, x2 - x1)
    b = math.acos((r1 - r2) / d)
    pts = [(x + r * math.cos(th + t), z + r * math.sin(th + t)) for (x, z, r, t) in ((x1, z1, r1, b), (x1, z1, r1, -b), (x2, z2, r2, -b), (x2, z2, r2, b))]
    return Pos(*c1) * Circle(r1) + Pos(*c2) * Circle(r2) + make_face(Polyline(*pts, close=True))


def box(x0, x1, y0, y1, z0, z1):
    return Pos(x0, y0, z0) * Box(x1 - x0, y1 - y0, z1 - z0, align=(Align.MIN,) * 3)


def ycyl(x, z, r, y0, y1):
    return Pos(x, (y0 + y1) / 2, z) * Rot(90, 0, 0) * Cylinder(r, y1 - y0)


def ease(s, ys, x0=-1.0, x1=W + 9):
    """台に付く面の、x に沿った角（y = ys）を 45° に削る。"""
    for y in ys:
        tri = make_face(Polyline((y - BOTTOM_C, 0), (y, BOTTOM_C), (y + BOTTOM_C, 0), close=True))
        s -= extrude(Plane((x0, 0, 0), x_dir=(0, 1, 0), z_dir=(1, 0, 0)) * tri, x1 - x0)
    return s


def leg(g):
    """足。y の中心は 0。"""
    s = xz(hull((HX, PZ), LEG_R, (HX + LEG_L, PZ), LEG_R), -LEG_W / 2, LEG_W)
    s -= ycyl(HX, PZ, PIN / 2 + g + 0.1, -9, 9)
    x0 = HX + ARM_X - ARM_R - g - 1.8     # 15° で立てた棒の太い所が当たらない所まで
    s -= box(x0, HX + LEG_L, -LEG_W / 2 + CHEEK, LEG_W / 2 - CHEEK, -1, 20)
    s = ease(s, (-LEG_W / 2, LEG_W / 2))
    s = ease(s, (-LEG_W / 2 + CHEEK, LEG_W / 2 - CHEEK), x0, HX + LEG_L)
    return s + ycyl(HX + ARM_X, PZ, PIN / 2, -LEG_W / 2 + CHEEK - 0.1, LEG_W / 2 - CHEEK + 0.1)


def arm(g):
    """つっかえ棒。"""
    t = LEG_W - 2 * CHEEK - 2 * g
    mx = HX + ARM_X
    s = xz(hull((mx, PZ), ARM_R, (mx + ARM_TAPER, TIP_R), TIP_R), -t / 2, t) + box(mx, mx + TIP[0], -t / 2, t / 2, 0, 2 * TIP_R) + ycyl(mx + TIP[0], TIP_R, TIP_R, -t / 2, t / 2)
    return ease(s - ycyl(mx, PZ, PIN / 2 + g + 0.1, -9, 9), (-t / 2, t / 2))


def rail(g):
    """足 1 組を囲む、本体の 1 列。"""
    yi = LEG_W / 2 + g
    yo = yi + WALL
    s = box(0, CH0, -yo, yo, 0, FLOOR)
    for y0, y1 in ((-yo, -yi), (yi, yo)):
        s += box(0, W, y0, y1, 0, LOW) + box(CH0 - 3, W, y0, y1, 0, H)
    s += box(0, 3, -yo, yo, 0, LOW) + box(CH0 - 3, CH0, -yo, yo, 0, H)
    s += box(CH0 - 1, ROOF_END, -yo, yo, ROOF, H)
    for a in ANGLES:
        # 内側の壁は垂直で、足が閉じる向きの力を受ける。外側は棒の傾きに合わせて斜めにし、足を開く向きには先が滑って次の溝へ進む
        x, psi = seat(a)
        t, left = math.tan(psi), x - TIP_R / math.sin(psi) - (SEAT_Z - ROOF) / math.tan(psi) - 0.3
        top = SEAT_Z + TIP_R
        s -= xz(make_face(Polyline((left - 1 / t, ROOF - 1), (x + TIP_R, ROOF - 1), (x + TIP_R, top), (left + (top - ROOF) / t, top), close=True)), -2.4, 4.8)
    s = ease(s, (-yi, yi), CH0)
    s += ycyl(HX, PZ, PIN / 2, -yi - 0.1, yi + 0.1)
    return s + Pos(40, 0, FLOOR) * extrude(Text(f"{g}", font_size=7), 0.6)


def frame():
    """3 列をつなぐ本体。"""
    s = None
    for i, g in enumerate(GAPS):
        r = Pos(0, i * PITCH, 0) * rail(g)
        s = r if s is None else s + r
    for i in range(len(GAPS) - 1):
        y0 = i * PITCH + LEG_W / 2 + GAPS[i] + WALL - 0.5
        y1 = (i + 1) * PITCH - LEG_W / 2 - GAPS[i + 1] - WALL + 0.5
        s += box(0, 12, y0, y1, 0, FLOOR) + box(0, 3, y0, y1, 0, LOW)
        s += box(CH0 - 12, CH0, y0, y1, 0, FLOOR) + box(CH0 - 3, CH0, y0, y1, 0, LOW)
        s += box(W - 10, W, y0, y1, 0, FLOOR) + box(W - 3, W, y0, y1, 0, LOW)
    return s


def from_tip(x, z):
    """棒の先の中心が (x, z) に来る、足の開きと棒の回転（rad）。"""
    d, e = math.hypot(*TIP), math.hypot(x - HX, z - PZ)
    phi = math.acos((ARM_X ** 2 + e * e - d * d) / (2 * ARM_X * e)) - math.atan2(z - PZ, x - HX)
    mx, mz = HX + ARM_X * math.cos(phi), PZ - ARM_X * math.sin(phi)
    return phi, math.atan2(z - mz, x - mx) - math.atan2(TIP[1], TIP[0])


def turn(s, x, z, a):
    """(x, z) を通る y の軸のまわりに、x から z へ向かって a（rad）回す。"""
    return Pos(x, 0, z) * Rot(0, -math.degrees(a), 0) * Pos(-x, 0, -z) * s


def posed(g, phi, psi):
    """足を phi 開き、棒を本体に対して psi 回した置き方。"""
    a = turn(arm(g), HX + ARM_X, PZ, psi)
    dx, dz = ARM_X * (math.cos(phi) - 1), -ARM_X * math.sin(phi)
    return turn(leg(g), HX, PZ, -phi), Pos(dx, 0, dz) * a


def overlap(a, b):
    c = a & b
    return 0.0 if c is None else sum(abs(s.volume) for s in (c.solids() if hasattr(c, "solids") else c))


def clash(body, l, a):
    return max(overlap(body, l), overlap(body, a), overlap(l, a))


def main():
    OUT.mkdir(exist_ok=True)
    body = frame()
    assert len(body.solids()) == 1
    parts = [body]
    for i, g in enumerate(GAPS):
        parts += [Pos(0, i * PITCH, 0) * leg(g), Pos(0, i * PITCH, 0) * arm(g)]
    c = Compound(children=parts)
    bb = c.bounding_box()
    export_stl(c, str(OUT / "tent-trial.stl"), tolerance=0.02, angular_tolerance=0.15)
    export_step(c, str(OUT / "tent-trial.step"))
    print("大きさ", [round(v, 1) for v in bb.size], "体積 cm3", round(sum(p.volume for p in parts) / 1000, 1))
    for a in ANGLES:
        x, psi = seat(a)
        print(f"{a}°: 足 {math.degrees(leg_angle(a)):.1f}° 溝 x={x:.1f} 棒 {math.degrees(psi):.1f}° 足の先 x={HX + LEG_L * math.cos(leg_angle(a)):.1f} "
              f"内側の端 +{W * math.sin(math.radians(a)):.1f} mm")


if __name__ == "__main__":
    main()
