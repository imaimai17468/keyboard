"""G-code を頭から動かして、ノズルがすでに刷った所に当たらないか、線の下にある厚みと出す量が合うかを調べる。どの部品にも使う道具。

刷った線を 0.1 mm ごとの点にして、XY の 0.2 mm の格子ごとに刷ってある高さの最大を覚える。線を出す動きのたびに、
- ノズルの先の平らな所（中心から nozzle_r の内）に、ノズルより高く刷ってある所が無いか（当たる）
- ノズルの穴の真下（同じ 0.2 mm の格子）の高さとノズルの高さの差（線の高さ）が 0 より大きく、上限を超えないか
- 1 mm あたりの E を線の断面積（幅 w、高さ = 線の高さ）で割った値が、線ごとにそろっているか
を見る。E は相対値（M83）とする。

  python3 tools/print/gcode_check.py <.gcode> [nozzle_r]
"""
import math
import re
import sys
from collections import defaultdict, deque

import numpy as np

CELL = 0.2


def _area(h, w):
    return (w - h) * h + math.pi * (h / 2) ** 2


def check(text, nozzle_r=0.5, w=None, skip_first=True):
    if w is None:
        w = float(re.search(r"^; outer_wall_line_width = ([\d.]+)", text, re.M).group(1))
    body = text[text.index("; CHANGE_LAYER"):]
    end = re.search(r"; (?:MACHINE_END_GCODE_START|filament end gcode)", body)
    body = body[:end.start()] if end else body
    top = defaultdict(float)
    x = y = z = 0.0
    feat = None
    hits, beads, ratio = [], defaultdict(list), defaultdict(list)
    first_z = None
    travel = 0.0
    pending = deque()
    for line in body.splitlines():
        if line.startswith("; FEATURE:"):
            feat = line.split(":", 1)[1].strip()
        code = line.split(";")[0].strip()
        if not code.startswith(("G0", "G1")):
            continue
        v = {k: float(m) for k, m in re.findall(r"([XYZE])(-?[\d.]+)", code)}
        nx, ny, nz = v.get("X", x), v.get("Y", y), v.get("Z", z)
        e = v.get("E", 0.0)
        d = math.hypot(nx - x, ny - y)
        if e > 0 and d > 0:
            if first_z is None:
                first_z = nz
            n = max(int(d / 0.1), 1)
            ts = (np.arange(n) + 0.5) / n
            px, py, pz = x + (nx - x) * ts, y + (ny - y) * ts, z + (nz - z) * ts
            hb = []
            for qx, qy, qz in zip(px, py, pz):
                i, j = int(qx // CELL), int(qy // CELL)
                r = int(math.ceil(nozzle_r / CELL))
                hi = max((top[(i + a, j + b)] for a in range(-r, r + 1) for b in range(-r, r + 1)
                          if math.hypot(a, b) * CELL <= nozzle_r), default=0.0)
                if hi > qz + 1e-3:
                    hits.append((round(qx, 2), round(qy, 2), round(qz, 3), round(hi, 3), feat))
                under = top[(i, j)]
                hb.append(qz - under)
            h = float(np.median(hb))
            if not (skip_first and abs(nz - first_z) < 1e-6):
                beads[feat].append(h)
                if h > 0.005:
                    ratio[feat].append(e / d / _area(min(h, w), w))
            # いま刷った点は、ノズルが 1 mm 先へ進んでから覚える（刷ったばかりの同じ線を下の厚みと見なさない）
            for qx, qy, qz in zip(px, py, pz):
                travel += d / n
                pending.append((travel, int(qx // CELL), int(qy // CELL), qz))
            while pending and pending[0][0] < travel - 1.0:
                _, i, j, qz = pending.popleft()
                top[(i, j)] = max(top[(i, j)], qz)
        elif d > 0 or "Z" in v:   # 移動したら、刷った点をすべて覚える
            while pending:
                _, i, j, qz = pending.popleft()
                top[(i, j)] = max(top[(i, j)], qz)
        x, y, z = nx, ny, nz
    return hits, beads, ratio


def main():
    text = open(sys.argv[1]).read()
    nozzle_r = float(sys.argv[2]) if len(sys.argv) > 2 else 0.5
    hits, beads, ratio = check(text, nozzle_r)
    print(f"ノズルが刷った所より低くなった動き: {len(hits)}")
    for h in hits[:10]:
        print("  ", h)
    for f in beads:
        b = np.array(beads[f])
        r = np.array(ratio[f])
        print(f"{f}: 線の高さ 中央 {np.median(b):.3f}、1〜99 % {np.percentile(b, 1):.3f}〜{np.percentile(b, 99):.3f} mm、"
              f"E / 断面積 中央 {np.median(r) if len(r) else 0:.3f}、5〜95 % {np.percentile(r, 5) if len(r) else 0:.3f}〜{np.percentile(r, 95) if len(r) else 0:.3f}")
    sys.exit(1 if hits else 0)


if __name__ == "__main__":
    main()
