#!/usr/bin/env python3
"""足の強さの概算。押す力を足 1 本で受けたときに、部品ごとにかかる応力（MPa）と、壊れる目安の力を出す。

力のつり合い（足・棒・軸）と、はりの曲げ・せん断の式だけを使う。すき間によるがた、角の応力の集中、衝撃は入っていない。
PETG の強さは印刷した物の一般的な目安で、手元の物では測っていない: 層に沿った向き 40、層どうし（引き剥がし・せん断）15 MPa。

usage: .venv/bin/python tentcase/scripts/strength.py
"""
import math

import trial as T

ALONG, SHEAR, BETWEEN = 40.0, 24.0, 15.0


def arm_stress(a, t):
    """棒を a（N）で押したときの、曲げと圧縮の応力のいちばん大きい所。太さが変わるので、軸の穴の外から先まで順に見る。"""
    dz, e = T.PZ - T.TIP_R, T.ARM_TAPER
    b = math.acos((T.ARM_R - T.TIP_R) / math.hypot(e, dz)) - math.atan2(dz, e)      # 上の面の接線の向き
    worst = 0.0
    for i in range(int((T.TIP[0] - T.ARM_R) * 10) + 1):
        x = T.ARM_R + i / 10
        top = max(T.TIP_R - dz, (T.ARM_R - math.cos(b) * x) / math.sin(b)) if x < e else T.TIP_R - dz
        h, off = top + T.PZ, abs(-dz * x / T.TIP[0] - (top - T.PZ) / 2)
        worst = max(worst, a * off / (t * h * h / 6) + a / (t * h))
    return worst


def stresses(deg, g, p=10.0):
    """内側の端を p（N）で真下に押し、足 1 本で受けたとき。{所: (応力, 強さの目安)}"""
    al, phi = math.radians(deg), T.leg_angle(deg)
    up = (math.sin(al), math.cos(al))                       # 本体から見た真上
    fx, fz = T.HX + T.LEG_L * math.cos(phi), T.PZ - T.LEG_L * math.sin(phi)
    cx, cz = fx - T.LEG_R * up[0], fz - T.LEG_R * up[1]     # 机に付く点
    lever = lambda x, z: x * up[1] - z * up[0]              # 机に沿った、外側の端からの距離
    n = p * lever(T.W, T.H) / lever(cx, cz)                 # 足が机から受ける力
    tx = T.seat(deg)[0]
    mx, mz = T.HX + T.ARM_X * math.cos(phi), T.PZ - T.ARM_X * math.sin(phi)
    d = math.hypot(tx - mx, T.SEAT_Z - mz)
    ux, uz = (tx - mx) / d, (T.SEAT_Z - mz) / d             # 棒の向き（軸から先）
    cross = lambda ax, az, bx, bz: ax * bz - az * bx
    a = n * cross(cx - T.HX, cz - T.PZ, *up) / cross(mx - T.HX, mz - T.PZ, ux, uz)   # 棒を押す力
    h = math.hypot(n * up[0] - a * ux, n * up[1] - a * uz)                           # 足の軸にかかる力
    t = T.LEG_W - 2 * T.CHEEK - 2 * g                       # 棒の幅
    slot, pin_z = T.LEG_W - 2 * T.CHEEK, math.pi * T.PIN ** 3 / 32
    span = T.LEG_W + 2 * g
    bend = abs(cross(cx - mx, cz - mz, *up)) * n            # 棒の軸の所で、足を曲げる力
    # 溝の内側の壁: 次の溝までの残りが、天井から水平にせん断される（奥は左右の壁とつながるが、数えない）
    xs = sorted(T.seat(q)[0] for q in T.ANGLES)
    nxt = [x for x in xs if x > tx]
    land = T.ROOF_END - tx - T.TIP_R
    if nxt:
        q = T.ANGLES[[round(T.seat(v)[0], 3) for v in T.ANGLES].index(round(nxt[0], 3))]
        psi = T.seat(q)[1]
        land = nxt[0] - T.TIP_R / math.sin(psi) - (T.SEAT_Z - T.ROOF) / math.tan(psi) - 0.3 + 1.6 / math.tan(psi) - tx - T.TIP_R
    return {
        "力: 棒": (a, None), "力: 足の軸": (h, None),
        "棒の曲げと圧縮": (arm_stress(a, t), ALONG),
        "棒の軸の曲げ": (a * slot / 8 / pin_z, ALONG),
        "棒の軸のせん断": (a / 2 / (math.pi * T.PIN ** 2 / 4) * 4 / 3, SHEAR),
        "足の軸の曲げ": (h * span / 8 / pin_z, ALONG),
        "足の曲げ": (bend / (2 * T.CHEEK * (2 * T.LEG_R) ** 2 / 6), ALONG),
        "溝の壁のせん断": (abs(a * ux) / (land * 4.8), BETWEEN),
        "天井の曲げ": (abs(a * uz) * span / 8 / (10 * (T.H - T.ROOF - 1.6) ** 2 / 6), ALONG),
        # 棒が天井を押し上げ、天井が左右の壁から剥がれる向き。溝のまわり 10 mm だけで受けるとみる
        "天井と壁の境": (abs(a * uz) / (2 * T.WALL * 10) + abs(a * uz) * span / 8 / (10 * T.WALL ** 2 / 6), BETWEEN),
    }


def main():
    for g in T.GAPS:
        for deg in T.ANGLES:
            r = stresses(deg, g)
            lim = {k: 10 * m / s for k, (s, m) in r.items() if m}
            weak = sorted(lim, key=lim.get)[:3]
            print(f"すき間 {g} {deg:>2}°: 10 N で 棒 {r['力: 棒'][0]:.0f} N・足の軸 {r['力: 足の軸'][0]:.0f} N ／ 壊れる目安 "
                  + "、".join(f"{k} {lim[k]:.0f} N" for k in weak))


if __name__ == "__main__":
    main()
