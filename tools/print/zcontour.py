"""Bambu Studio の G-code の、上を向いた曲面に出る線のノズルの高さを、元の形の面に沿わせて書き換える。どの部品にも使う道具。

スライサーは層ごとに水平に刷るので、上を向いた曲面（キーキャップのくぼみなど）に層の段が輪になって出る。
ここでは面の高さを返す関数 surface(x, y) を受け取り、線を出す動きを STEP ごとの点に分け、その点がこの層で
いちばん上に刷られる所なら、ノズルを面の高さまで下げる（上げない）。

スライスする形は、面を層の高さの半分だけ上げておく（くぼみなら浅くする）。スライサーは層の真ん中の高さで切るので、
各層がいちばん上になる所の本当の面の高さは、層の高さ − 層の厚み 〜 層の高さ の間に入り、ノズルを下げるだけで面に沿わせられる。
上げると、同じ層で先に刷った隣の線より低い所をノズルが通る動きが多くなった（キーキャップで 1,700 か所）。
下げる線の厚みは MIN_T より薄くしない。

材料を出す量は、ノズルの下の厚み（ノズルの高さ − 下の層の上の面）から、スライサーの 1 mm あたりの量を線の断面積の比で直す。
Z の書いてある線を出す行（helix_wall.py で螺旋にした外壁など）は書き換えない。E は相対値（M83）とする。

rewrite() を呼んで使う（面の関数を渡すため）。
"""
import math
import re

STEP = 0.3
MIN_T = 0.02     # 下げた線の最も薄い厚み（mm）


def _area(h, w):
    return (w - h) * h + math.pi * (h / 2) ** 2


def rewrite(text, surface, w=None):
    """surface(x, y): 板の上の位置の面の高さ（面の外なら None）。返り値は (書き換えた G-code, 書き換えた線の長さ mm, 層ごとの数)。"""
    if w is None:
        w = float(re.search(r"^; outer_wall_line_width = ([\d.]+)", text, re.M).group(1))
    out, x, y, z = [], 0.0, 0.0, 0.0
    zl, h = None, None
    changed = 0.0
    lifted = False      # ノズルの高さを層の高さから動かしたまま、次の行へ進んでいる
    for line in text.split("\n"):
        if line.startswith("; Z_HEIGHT:"):
            zl = float(line.split(":")[1])
        elif line.startswith("; LAYER_HEIGHT:"):
            h = float(line.split(":")[1])
        code = line.split(";")[0].strip()
        if not code.startswith(("G0", "G1", "G2", "G3")):
            out.append(line)
            continue
        v = {k: float(q) for k, q in re.findall(r"([XYZEF])(-?[\d.]+)", code)}
        nx, ny = v.get("X", x), v.get("Y", y)
        e = v.get("E", 0.0)
        d = math.hypot(nx - x, ny - y)
        if code.startswith("G1") and e > 0 and d > 0 and "Z" not in v and zl is not None and h and abs(z - zl) < 1e-4:
            n = max(int(math.ceil(d / STEP)), 1)
            pts = []
            for k in range(1, n + 1):
                t = k / n
                px, py = x + (nx - x) * t, y + (ny - y) * t
                mx, my = x + (nx - x) * (k - 0.5) / n, y + (ny - y) * (k - 0.5) / n
                s = surface(mx, my)
                zt = zl
                if s is not None and s < zl:
                    zt = max(s, zl - h + MIN_T)
                pts.append((px, py, zt))
            if any(abs(p[2] - zl) > 1e-4 for p in pts):
                f = f" F{v['F']:.0f}" if "F" in v else ""
                for k, (px, py, zt) in enumerate(pts):
                    ek = e / n * _area(zt - (zl - h), w) / _area(h, w)
                    out.append(f"G1 X{px:.3f} Y{py:.3f} Z{zt:.3f} E{ek:.5f}{f if k == 0 else ''}")
                changed += d
                lifted = abs(pts[-1][2] - zl) > 1e-4
                x, y = nx, ny
                continue
        if lifted:
            # 前の線をくぼみの高さで終えたので、この行の前に層の高さへ戻す（移動や次の線が元の高さで動くように）
            out.append(f"G1 Z{zl:.3f}")
            lifted = False
        out.append(line)
        x, y = nx, ny
        if "Z" in v:
            z = v["Z"]
    return "\n".join(out), changed
