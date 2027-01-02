#!/usr/bin/env python3
"""足の強さの概算。押す力を足 1 本で受けたときに、部品ごとにかかる応力（MPa）と、壊れる目安の力を出す。

力のつり合い（足・棒・軸）と、はりの曲げ・せん断の式だけを使う。がた、角の応力の集中、衝撃は入っていない。
PETG の強さは印刷した物の一般的な目安で、手元の物では測っていない: 層に沿った向き 40、層どうし（引き剥がし・せん断）15 MPa。

usage: .venv/bin/python tentcase/scripts/strength.py
"""
import math

import trial as T

ALONG, SHEAR, BETWEEN = 40.0, 24.0, 15.0


def cross(ax, az, bx, bz):
    return ax * bz - az * bx


def area(p):
    return abs(sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(p, p[1:] + p[:1]))) / 2


def stresses(deg, p=10.0):
    """内側の端を p（N）で真下に押し、足 1 本で受けたとき。{所: (応力, 強さの目安)}"""
    al, phi, (r, psi) = math.radians(deg), T.leg_angle(deg), T.seat(deg)
    up = (math.sin(al), math.cos(al))                       # 本体から見た真上
    fx, fz = T.to_body(phi, T.LEG_L, 0)
    cx, cz = fx - T.LEG_R * up[0], fz - T.LEG_R * up[1]     # 机に付く点
    lever = lambda x, z: x * up[1] - z * up[0]              # 机に沿った、外側の端からの距離
    n = p * lever(T.W, T.H) / lever(cx, cz)                 # 足が机から受ける力
    a_ = T.REST - psi
    ux, uz = math.cos(a_), math.sin(a_)                     # 棒の向き（軸から先）
    tx, tz = T.SX + T.REACH * ux, T.SZ + T.REACH * uz
    a = n * cross(cx - T.HX, cz - T.PZ, *up) / -cross(tx - T.HX, tz - T.PZ, ux, uz)   # 棒を押す力
    h = math.hypot(n * up[0] + a * ux, n * up[1] + a * uz)                           # 足の軸にかかる力
    bend = lambda q, top: abs(cross(cx - q[0], cz - q[1], *up)) * n / (T.LEG_T * top ** 2 / 6)
    hinge = lambda d: h * abs(math.sin(math.atan2(n * up[1] + a * uz, n * up[0] + a * ux) + phi)) * d / (T.LEG_T * T.NECK ** 2 / 6)
    rs = sorted([T.seat(q)[0] for q in T.ANGLES])
    nxt = [q for q in rs if q > r + 0.1]
    base = (nxt[0] if nxt else T.LEG_L) - r                 # 歯の根元の長さ
    half = T.ARM_T / 2 + T.GAP                              # 軸の根元（壁）から腕のまん中まで
    bar = area(T.bar_line())
    ax = T.TX - 2.0                                         # 腕の先の細くなった所
    low = ax - (T.TX - T.TZ + 0.6)
    high = T.BAR_TOP - low
    off = abs((T.BAR_TOP + low) / 2 - (T.SZ + (T.TZ - T.SZ) * (ax - T.SX) / (T.TX - T.SX)))
    return {
        "力: 棒": (a, None), "力: 足の軸": (h, None),
        "棒の軸の曲げ": (a / 2 * half / (math.pi * T.SPIN ** 3 / 32), ALONG),
        "棒の軸のせん断": (a / 2 / (math.pi * T.SPIN ** 2 / 4) * 4 / 3, SHEAR),
        "棒の腕の曲げと圧縮": (a / 2 * off / (T.ARM_T * high ** 2 / 6) + a / 2 / (T.ARM_T * high), ALONG),
        "横棒の曲げ": (a / 2 * (T.LEG_T / 4 + T.GAP) / (bar * T.BAR_B / 6), ALONG),
        "溝の歯のせん断": (a * math.cos(a_ + phi) / (base * T.LEG_T), BETWEEN),
        "足の曲げ（溝）": (bend((tx, tz), T.SEAT), ALONG),
        "足の曲げ（細い所）": (hinge(T.SX - T.HX + T.SPIN / 2 + T.GAP + 0.1), ALONG),
        "足の軸の曲げ": (h * 2 * T.YI / 8 / (math.pi * T.PIN ** 3 / 32), ALONG),
    }


def main():
    for deg in T.ANGLES:
        r = stresses(deg)
        lim = {k: 10 * m / s for k, (s, m) in r.items() if m}
        weak = sorted(lim, key=lim.get)[:4]
        print(f"{deg:>2}°: 10 N で 棒 {r['力: 棒'][0]:.0f} N・足の軸 {r['力: 足の軸'][0]:.0f} N ／ 壊れる目安 " + "、".join(f"{k} {lim[k]:.0f} N" for k in weak))


if __name__ == "__main__":
    main()
