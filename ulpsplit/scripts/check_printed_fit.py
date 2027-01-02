#!/usr/bin/env python3
"""切った G-code の線で描かれたキーキャップを、スイッチの 3D データ（押す途中も）に重ね、当たりの深さと爪の掛かりを測る。

設計の形で当たらなくても、線の幅と層の厚さで形が変わる。90° で立てて刷った 1 個は、爪の出っ張りが刷られず、押すと戻らなかった
（2027-01-03）。刷る前に、刷られる形で確かめる。

usage: .venv/bin/python ulpsplit/scripts/check_printed_fit.py {flat|90|75} FILE.3mf ...
"""
import math
import re
import sys
import zipfile
from pathlib import Path

import numpy as np
from build123d import Pos, Rot, import_step

from gen_keycap_fdm import KEYCAP_H

STEP = Path(__file__).resolve().parent.parent / "build/ref/pg1316s/PG1316S.step"
PRESS = range(0, 22, 3)                     # 板の倒れる角度。21° で押し切り（約 1.8 mm）


def lines(path):
    """ふつうのキー 1 個の線を (層の下, 層の上, x0, y0, x1, y1, 幅) で返す。x・y は外形の中心から。"""
    g = zipfile.ZipFile(path).read("Metadata/plate_1.gcode").decode()
    x = y = z = 0.0
    prev, obj, feat, by = 0.0, "", "", {}
    for s in g[g.index("; Z_HEIGHT:"):].splitlines():
        if s.startswith("; Z_HEIGHT:"):
            z = float(s.split(":")[1])
        elif s.startswith("; LAYER_HEIGHT:"):
            prev = z - float(s.split(":")[1])
        elif s.startswith("; FEATURE:"):
            feat = s.split(":")[1].strip()
        elif m := re.match(r"; start printing object, unique label id: (\d+)", s):
            obj = m[1]
        elif m := re.match(r"G([0123])\s(.*)", s):
            v = {k: float(n) for k, n in re.findall(r"([XYEFIJ])(-?[\d.]+)", m[2])}
            nx, ny, e = v.get("X", x), v.get("Y", y), v.get("E", 0)
            d = math.hypot(nx - x, ny - y)
            if e > 0 and d > 0.03:
                h = z - prev
                by.setdefault(obj, []).append((prev, z, x, y, nx, ny, e * 2.405 / d / h + h * (1 - math.pi / 4), feat == "Outer wall"))
            x, y = nx, ny
    size = lambda v: sum(math.hypot(q[4] - q[2], q[5] - q[3]) * q[6] * (q[1] - q[0]) for q in v)
    keys = sorted((v for v in by.values() if size(v) < 1500), key=size)     # 捨てる柱（1500 mm³ 以上）を除く
    a = np.array(keys[len(keys) // 2], float)                               # 40 個ならふつうのキー（F・J は 2 個だけ）
    return a


def to_print(kind, p, a):
    """キーの座標（天面が z = 0、下が −z）を、刷った向きの座標に移す。"""
    if kind == "flat":                      # 天面が台

        mid = a[(a[:, 1] > 1.0) & (a[:, 7] == 1)]
        cx, cy = (mid[:, [2, 4]].min() + mid[:, [2, 4]].max()) / 2, (mid[:, [3, 5]].min() + mid[:, [3, 5]].max()) / 2
        return np.stack([p[:, 0] + cx, -p[:, 1] + cy, -p[:, 2]], 1)
    c, s, lift, ox, oy = frame(kind, a)
    u, w = p[:, 0], p[:, 2]                  # 形の左右が上下になり、天面は手前（斜めなら手前の斜め上）を向く
    return np.stack([-p[:, 1] + ox, u * c - w * s + oy, u * s + w * c + lift], 1)


def frame(angle, a):
    """角度 angle で立てたキーの (cos, sin, 中心の高さ, 置いた位置 x, y)。位置は、まん中の高さの層の、天面の線から求める。"""
    c, s = math.cos(math.radians(angle)), math.sin(math.radians(angle))
    lift = 8.0 if angle == 90 else 0.6 + 0.8 + 8.0 * s + KEYCAP_H * c        # 斜めは台座（0.6）から 0.8 上げてある
    mid = a[(a[:, 1] > lift - 1) & (a[:, 1] < lift + 1) & (a[:, 7] == 1)]
    long = mid[np.abs(mid[:, 4] - mid[:, 2]) > 8]
    near = []
    for z in np.unique(long[:, 1]):
        r = long[long[:, 1] == z]
        k = (r[:, 3] - r[:, 6] / 2).argmin()
        near.append((r[k, 3] - r[k, 6] / 2 - ((r[k, 0] + r[k, 1]) / 2 - lift) / s * c, (r[k, 2] + r[k, 4]) / 2))
    return c, s, lift, float(np.median([n[1] for n in near])), float(np.median([n[0] for n in near]))


def depth(a, q):
    """点 q が、刷られた線の中にどれだけ入っているか（mm。外なら 0）。"""
    out = np.zeros(len(q))
    for lo, hi in {(r[0], r[1]) for r in a}:
        k = np.where((q[:, 2] > lo) & (q[:, 2] <= hi))[0]
        if not len(k):
            continue
        r = a[(a[:, 0] == lo) & (a[:, 1] == hi)]
        p0, d = r[:, 2:4], r[:, 4:6] - r[:, 2:4]
        v = q[k, None, :2] - p0[None]
        t = np.clip((v * d).sum(2) / (d * d).sum(1), 0, 1)
        dist = np.linalg.norm(v - t[..., None] * d, axis=2)
        out[k] = np.maximum(0, (r[:, 6] / 2 - dist).max(1))
    return out


def surface(s, step=0.06):
    v, f = s.tessellate(0.01, 0.1)
    t = np.array([tuple(c) for c in v])[np.array(f)]
    size = np.linalg.norm(np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0]), axis=1) / 2
    n = np.maximum(1, (size / step ** 2).astype(int))
    rng = np.random.default_rng(0)
    i = np.repeat(np.arange(len(t)), n)
    u = rng.random((len(i), 2))
    u[u.sum(1) > 1] = 1 - u[u.sum(1) > 1]
    return np.concatenate([t[i, 0] + u[:, :1] * (t[i, 1] - t[i, 0]) + u[:, 1:] * (t[i, 2] - t[i, 0]), t.reshape(-1, 3)])


def plates():
    """押す途中の、左右の板の表面の点。板の上の端が z = 0。"""
    wing = Pos(-4.755, -6.265, -10.24) * import_step(str(STEP)).solids()[7]
    pivot = Pos(1.52, 0, 1.05)
    out = {}
    for deg in PRESS:
        p = surface(pivot * (Rot(0, deg, 0) * (pivot.inverse() * wing)))
        p = p[np.abs(p[:, 1]) > 5.5]        # キーが触れるのは前後の端だけ
        p[:, 2] -= (Pos(0, 0, 0) * (pivot * (Rot(0, deg, 0) * (pivot.inverse() * wing)))).bounding_box().max.Z
        out[deg] = np.concatenate([p, p * (-1, -1, 1)])
    return out


def check(kind, path, press):
    a = lines(path)
    if kind != "flat":                       # 支えは外すので除く（裏の縁より後ろ、上の端の壁の下に入る板、下の端より下）
        c, s, lift, ox, oy = frame(kind, a)
        my, mz = (a[:, 3] + a[:, 5]) / 2 - oy, (a[:, 0] + a[:, 1]) / 2 - lift
        u, w = my * c + mz * s, -my * s + mz * c
        ends = np.maximum(np.abs(a[:, 2] - ox), np.abs(a[:, 4] - ox))
        a = a[~((w < -KEYCAP_H) | (u < -8.0) | ((w < -1.25) & (ends < 5.65) & (u > 3) & (u < 6.95)))]
    grid = np.stack([np.zeros(200), np.zeros(200), -np.linspace(0.3, 1.2, 200)], 1)
    roof = float(-grid[depth(a, to_print(kind, grid, a)) > 0][:, 2].min())
    print(f"{Path(path).name}: 天板の裏 {roof:.2f} mm")
    worst = {}
    for deg, p in press.items():
        best = None                          # 板は、天板の裏から爪までのどこかに落ち着く。いちばん当たらない高さで見る
        for dz in (0.0, 0.03, 0.06, 0.1, 0.15):
            d = depth(a, to_print(kind, p - (0, 0, roof + dz), a))
            if best is None or d.max() < best[0]:
                i = d.argmax()
                best = (d.max(), dz, p[i] - (0, 0, roof + dz), int((d > 0.03).sum()))
        worst[deg] = best
        best = (float(best[0]), best[1], best[2], best[3])
        print(f"  {deg:>2}°: 当たり {best[0]:.2f} mm（{best[3]} 点、すき間の位置 {best[1]}、場所 {np.round(best[2], 2)}）")
    # 爪の掛かり: 板の端（前後 6.50 mm）より内側に、爪がどこまで来ているか
    hooks = []
    for sx in (-1, 1):
        for sy in (-1, 1):
            ys = np.linspace(6.9, 6.1, 161)
            best = []
            for x in (5.6, 6.0, 6.4):
                reach = 9.0
                for zz in np.arange(1.84, 2.2, 0.03):
                    k = depth(a, to_print(kind, np.stack([np.full(161, sx * x), sy * ys, np.full(161, -zz)], 1), a)) > 0
                    reach = min(reach, ys[k].min() if k.any() else 9.0)
                zs = np.linspace(roof + 0.05, 2.2, 200)
                k = depth(a, to_print(kind, np.stack([np.full(200, sx * x), np.full(200, sy * 6.45), -zs], 1), a)) > 0
                best.append((round(float(6.5 - reach), 2), round(float(zs[k].min() - roof), 2) if k.any() else None))
            hooks += best
            print(f"  爪 {'左右'[sx > 0]}{'前後'[sy > 0]}: (板への掛かり, 天板の裏からの距離) {best}")
    return worst, hooks


def ensure(kind, path):
    """平置きで戻った v2 と同じくらいに、爪が掛かり、押す途中で当たらないことを求める。"""
    worst, hooks = check(kind, path, plates())
    assert all(w[0] <= 0.03 for w in worst.values()), "板に当たる"
    assert all(reach >= 0.1 and gap and 1.08 <= gap <= 1.18 for reach, gap in hooks), "爪の掛かりかすき間"


if __name__ == "__main__":
    press = plates()
    for f in sys.argv[2:]:
        check(sys.argv[1] if sys.argv[1] == "flat" else int(sys.argv[1]), f, press)
