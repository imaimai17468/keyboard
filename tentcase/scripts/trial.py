#!/usr/bin/env python3
"""ケースと一体で刷る、3 段の傾斜の足の試し片（2 つ目の形）。

座標は mm。x は外側の端（0）から内側の端（130）、y は手前から奥、z は上。台に付く面が z = 0。
足と棒は、たたんだ状態で本体と一度に刷る。棒の付け根は本体の壁の軸、先は足の上面ののこぎり形の溝。足を開くと、棒が自分の
重さで下がって溝に掛かる。裏返すと溝から離れるので、そのまま足を閉じられる。
1 つ目の形（棒の付け根が足、溝が天井に下向き）は 2027-01-02 に刷り、3 つのすき間とも動いたが、溝が糸を引き、棒が溝と反対へ倒れ、
反対側から押さないと掛からなかった（git の 27e2558）。

usage: .venv/bin/python tentcase/scripts/trial.py   （tentcase/build/tent-trial-2.stl を出す）
"""
import math
from pathlib import Path

import numpy as np
from build123d import (Align, Box, Circle, Compound, Cylinder, Plane, Polyline, Pos, Rot, export_step, export_stl, extrude,
                       make_face)
from matplotlib.path import Path as MplPath

OUT = Path(__file__).resolve().parent.parent / "build"
NAME = "tent-trial-2"
W, H, FLOOR, WALL = 130.0, 11.6, 2.0, 2.0
LOW = 6.0                          # 足の無い所の壁の高さ（印刷の時間を減らすため。本番は H）
GAP = 0.4                          # 動く部品の横のすき間。1 つ目の試し片で 0.3・0.4・0.5 とも動いた。軸のまわりは +0.1
ANGLES = (5, 10, 15)
HX, PZ, PIN = 88.0, 4.0, 4.0       # 足の軸
LEG_L, LEG_R = 36.0, 4.0           # 足の先の丸みの中心までと、丸み
LEG_T, ARM_T = 4.4, 1.8            # 足の幅と、棒の左右の腕の幅
YI = LEG_T / 2 + GAP + ARM_T + GAP # 本体の壁の内側の面
WIDE = YI - GAP                    # 足の軸のまわりと先の、幅の半分
SX, SZ, SPIN, SHUB = 100.5, 5.5, 3.6, 3.4   # 棒の軸（本体に付く）、直径、根元の丸み
TX, TZ = 122.0, 6.2                # たたんだときの棒の先の角
BAR_TOP, BAR_B = 8.7, 5.6          # 先をつなぐ横棒の上の面と、奥行き（短いと 5° で先に折れる。strength.py）
SEAT, TOOTH = 4.2, 5.2             # 溝の底と、歯の先の高さ（足をたたんだときの z）
NOSE, CREST = 0.8, 0.45            # 横棒の先と歯の先に残す平らな幅。尖らせると、線の幅より細い所がスライサーに省かれて掛かりが浅くなる
NECK = 3.2                         # 棒の軸の下を通る所の、足の高さ
ROOF = 9.6                         # 天井の下の面（力は受けない）
CH0 = HX - LEG_R - 0.8             # 足の部屋の外側の端
BOTTOM_C = 0.4                     # 台に付く角の面取り（1 層目の広がりで、すき間が埋まるのを防ぐ）
REACH = math.hypot(TX - SX, TZ - SZ)
REST = math.atan2(TZ - SZ, TX - SX)   # たたんだときの、軸から先への向き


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


def to_body(phi, r, h):
    """足の上の点（軸からの距離 r、足の中心線からの高さ h）の、本体での (x, z)。"""
    c, s = math.cos(phi), math.sin(phi)
    return HX + r * c + h * s, PZ - r * s + h * c


def seat(deg):
    """その角度で棒の先が来る所: (足の軸からの距離 r、棒の回転 psi。psi はたたんだ位置から先が下がる向きの rad)。"""
    phi, h = leg_angle(deg), SEAT - PZ
    x0, z0 = to_body(phi, 0, h)
    c, s, bx, bz = math.cos(phi), -math.sin(phi), x0 - SX, z0 - SZ
    b = bx * c + bz * s
    r = -b + math.sqrt(b * b - bx * bx - bz * bz + REACH ** 2)
    x, z = to_body(phi, r, h)
    return r, REST - math.atan2(z - SZ, x - SX)


def xz(pts, y0, y1):
    """x-z 平面の図形を y0 から y1 まで伸ばす。"""
    sk = make_face(Polyline(*pts, close=True)) if isinstance(pts, (list, tuple)) else pts
    return extrude(Plane((0, y1, 0), x_dir=(1, 0, 0), z_dir=(0, -1, 0)) * sk, y1 - y0)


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


def teeth():
    """足の上面の線（たたんだときの x, z）。溝の内側の壁は垂直で、足が閉じる力を受ける。反対側は次の溝への坂。"""
    r1, r2, r3 = (HX + seat(a)[0] + 0.05 for a in ANGLES)
    line = [(r3 - 4.5, TOOTH)]
    for x in (r3, r2, r1):
        line += [(x - NOSE, SEAT), (x, SEAT), (x, TOOTH), (x + CREST, TOOTH)]
    return line[:-1]


def leg_line():
    """足のまん中の部分の断面（たたんだときの x, z）。"""
    step, under = TX + GAP, SPIN / 2 + GAP + 0.1
    top = [(HX, 2 * LEG_R), (SX - under - 2.6, 2 * LEG_R), (SX - under, NECK), (SX + under, NECK), (SX + under + TOOTH - NECK, TOOTH)]
    return [(HX, 0), *top, *teeth(), (step, TOOTH), (step, 0)]


def bar_line():
    """棒の先の横棒の断面。先は下の角だけが溝の壁に当たる。前の面は、棒の傾き（最大 約 32°）でも壁に当たらないよう後ろへ傾ける。"""
    return [(TX, TZ), (TX - (BAR_TOP - TZ) * 0.65, BAR_TOP), (TX - BAR_B, BAR_TOP), (TX - BAR_B, TZ + 1.9), (TX - NOSE, TZ)]


def leg():
    half = LEG_T / 2
    step = TX + GAP                                            # これより先は、横棒が入らないので高く、広くする
    foot = math.sqrt(LEG_R ** 2 - (step - HX - LEG_L) ** 2)
    s = xz(leg_line(), -half, half)
    s = ease(s, (-half, half))
    wide = Pos(HX, PZ) * Circle(LEG_R)
    s += ease(xz(wide, -WIDE, WIDE), (-WIDE, WIDE))
    tip = xz(Pos(HX + LEG_L, PZ) * Circle(LEG_R), -WIDE, WIDE) + xz([(step, PZ - foot), (HX + LEG_L, 0), (HX + LEG_L, 2 * LEG_R), (step, PZ + foot)], -WIDE, WIDE)
    tip += xz([(step, 0), (HX + LEG_L, 0), (HX + LEG_L, PZ), (step, PZ)], -WIDE, WIDE)
    tip -= box(HX, step, -9, 9, -1, 20)
    s += ease(tip, (-WIDE, WIDE))
    return s - ycyl(HX, PZ, PIN / 2 + GAP + 0.1, -9, 9)


def arm():
    """つっかえ棒。左右の腕を、先の横棒でつなぐ。"""
    dx, dz = TX - 4.0 - SX, BAR_TOP - SZ                        # 根元の丸みから横棒の上の面への接線
    t = math.atan2(dz, dx) + math.acos(SHUB / math.hypot(dx, dz))
    side = [(SX - SHUB, 0), (SX - SHUB, SZ), (SX + SHUB * math.cos(t), SZ + SHUB * math.sin(t)), (TX - 4.0, BAR_TOP), (TX, BAR_TOP), (TX, TZ - 0.6), (TX - TZ + 0.6, 0)]
    y0, y1 = LEG_T / 2 + GAP, LEG_T / 2 + GAP + ARM_T
    s = None
    for a, b in ((-y1, -y0), (y0, y1)):
        p = ease(xz(side, a, b) + ycyl(SX, SZ, SHUB, a, b), (a, b))
        s = p if s is None else s + p
    s += xz(bar_line(), -y0 - 0.1, y0 + 0.1)
    return s - ycyl(SX, SZ, SPIN / 2 + GAP + 0.1, -9, 9)


def body():
    yo = YI + WALL
    s = box(0, CH0, -yo, yo, 0, FLOOR)
    for y0, y1 in ((-yo, -YI), (YI, yo)):
        s += box(0, W, y0, y1, 0, LOW) + box(CH0 - 3, W, y0, y1, 0, H)
    s += box(CH0 - 3, CH0, -yo, yo, 0, H) + box(CH0 - 1, TX + 3, -yo, yo, ROOF, H)
    s = ease(s, (-YI, YI), CH0)
    s += ycyl(HX, PZ, PIN / 2, -YI - 0.1, YI + 0.1) + ycyl(SX, SZ, SPIN / 2, -YI - 0.1, YI + 0.1)
    # 足 1 本でも倒れずに試せるよう、外側の端を広げ、内側の左右に重りを載せる床を付ける
    s += box(0, 10, -25, 25, 0, FLOOR) + box(0, 3, -25, 25, 0, LOW)
    for a, b in ((-25, -yo + 0.1), (yo - 0.1, 25)):
        s += box(W - 32, W, a, b, 0, FLOOR)
    return s


def drop(phi, step=math.radians(0.25)):
    """足を phi 開いたとき、棒がたたんだ位置から自分の重さで下がって、足に載って止まる回転（rad）。横棒と足の断面で見る。"""
    def dense(pts, n=40):
        p = np.array(pts + pts[:1])
        return np.concatenate([a + (b - a) * np.linspace(0, 1, n, endpoint=False)[:, None] for a, b in zip(p, p[1:])])
    def spin(p, o, a):
        c, s, q = math.cos(a), math.sin(a), p - o
        return np.stack([q[:, 0] * c + q[:, 1] * s, -q[:, 0] * s + q[:, 1] * c], 1) + o
    leg_p, bar = spin(np.array(leg_line()), (HX, PZ), phi), dense(bar_line())
    edge, psi = dense([tuple(q) for q in leg_p]), 0.0
    while psi < math.radians(110):
        b = spin(bar, (SX, SZ), psi + step)
        if MplPath(leg_p).contains_points(b, radius=-1e-3).any() or MplPath(spin(np.array(bar_line()), (SX, SZ), psi + step)).contains_points(edge).any():
            break
        psi += step
    return psi


def turn(s, x, z, a):
    """(x, z) を通る y の軸のまわりに、内側の端が下がる向きへ a（rad）回す。"""
    return Pos(x, 0, z) * Rot(0, math.degrees(a), 0) * Pos(-x, 0, -z) * s


def posed(phi, psi):
    """足を phi 開き、棒の先を psi 下げた置き方。"""
    return turn(leg(), HX, PZ, phi), turn(arm(), SX, SZ, psi)


def overlap(a, b):
    c = a & b
    return 0.0 if c is None else sum(abs(s.volume) for s in (c.solids() if hasattr(c, "solids") else c))


def main():
    OUT.mkdir(exist_ok=True)
    parts = [body(), leg(), arm()]
    assert [len(p.solids()) for p in parts] == [1, 1, 1], [len(p.solids()) for p in parts]
    c = Compound(children=parts)
    export_stl(c, str(OUT / f"{NAME}.stl"), tolerance=0.02, angular_tolerance=0.15)
    export_step(c, str(OUT / f"{NAME}.step"))
    print("大きさ", [round(v, 1) for v in c.bounding_box().size], "体積 cm3", round(sum(p.volume for p in parts) / 1000, 1), "足のある所の奥行", 2 * (YI + WALL))
    for a in ANGLES:
        r, psi = seat(a)
        phi = leg_angle(a)
        print(f"{a}°: 足 {math.degrees(phi):.1f}° 溝 r={r:.1f} 棒 {math.degrees(psi):.1f}° 足の先 x={HX + LEG_L * math.cos(phi):.1f}")


if __name__ == "__main__":
    main()
