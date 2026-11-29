#!/usr/bin/env python3
"""ケース（STL）に、基板・XIAO・電池・キーキャップを箱で重ねた組み立て図を PNG に描く（見た目の確かめ用）。

usage: .venv/bin/python ulpsplit/scripts/render.py ulpsplit/data/parts.json ulpsplit/data/layout_params.json ulpsplit/build
出力: ulpsplit/build/render/{assembly_left.png, typing_top.png, carry_top.png}
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
matplotlib.rcParams["font.family"] = ["Hiragino Sans", "sans-serif"]
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from matplotlib.patches import Polygon  # noqa: E402
from mpl_toolkits.mplot3d.art3d import Poly3DCollection  # noqa: E402
from stl import mesh  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent))
from gen_case import LEDGE_TOP, TAPE_T  # noqa: E402
from layout import generate, keycap_corners  # noqa: E402
from matrix import assign  # noqa: E402
from netlist import XIAO_L, XIAO_W, board_items  # noqa: E402
from outline import inner_area  # noqa: E402
from parts import load_parts  # noqa: E402

CASE_C, CAP_C, PCB_C, XIAO_C, BAT_C = "#3a3a3a", "#1b1b1b", "#2f6f3a", "#5b6c8f", "#b08a3c"


def _box(x0, y0, z0, x1, y1, z1):
    v = np.array([[x0, y0, z0], [x1, y0, z0], [x1, y1, z0], [x0, y1, z0],
                  [x0, y0, z1], [x1, y0, z1], [x1, y1, z1], [x0, y1, z1]])
    f = [(0, 1, 2, 3), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    return [[v[i] for i in face] for face in f]


def _prism(poly, z0, z1):
    faces = [[(x, y, z0) for x, y in poly], [(x, y, z1) for x, y in poly]]
    for i in range(len(poly)):
        (ax, ay), (bx, by) = poly[i], poly[(i + 1) % len(poly)]
        faces.append([(ax, ay, z0), (bx, by, z0), (bx, by, z1), (ax, ay, z1)])
    return faces


def _shade(faces, color, light=(-0.4, -0.6, 1.0)):
    l = np.array(light) / np.linalg.norm(light)
    base = np.array(matplotlib.colors.to_rgb(color))
    cols = []
    for f in faces:
        p = np.array(f[:3], dtype=float)
        n = np.cross(p[1] - p[0], p[2] - p[0])
        n = n / (np.linalg.norm(n) or 1)
        k = 0.55 + 0.45 * abs(float(n @ l))
        cols.append(np.clip(base * k, 0, 1))
    return cols


def _pcb_faces(o, side, z0, z1):
    """基板の外形（手前の丸い角、電池の切り欠き）を、切り欠きで分けた 2 つの柱と上下の面で描く。"""
    x0, y0, x1, y1, r = o["x0"], o["y0"], o["x1"], o["y1"], o["r_front"]
    nx0, ny0, nx1, ny1 = o["notch"]
    arc = lambda cx, cy, a0, a1: [(cx + r * math.cos(math.radians(t)), cy + r * math.sin(math.radians(t)))  # noqa: E731
                                  for t in np.linspace(a0, a1, 12)]
    if side == "left":
        poly = [(x0, y0), (x1, y0), (x1, ny0), (nx0, ny0), (nx0, ny1), (x1, ny1)] + arc(x1 - r, y1 - r, 0, 90) \
            + arc(x0 + r, y1 - r, 90, 180)
    else:
        poly = [(x0, y0), (x1, y0)] + arc(x1 - r, y1 - r, 0, 90) + arc(x0 + r, y1 - r, 90, 180) \
            + [(x0, ny1), (nx1, ny1), (nx1, ny0), (x0, ny0)]
    # 凹んだ多角形なので、上下の面は扇に分けず、細い帯に切って塗る
    faces = []
    for i in range(len(poly)):
        (ax, ay), (bx, by) = poly[i], poly[(i + 1) % len(poly)]
        faces.append([(ax, ay, z0), (bx, by, z0), (bx, by, z1), (ax, ay, z1)])
    ys = np.linspace(y0, y1, 120)
    for ya, yb in zip(ys[:-1], ys[1:]):
        ym = (ya + yb) / 2
        xs = []
        for i in range(len(poly)):
            (ax, ay), (bx, by) = poly[i], poly[(i + 1) % len(poly)]
            if (ay <= ym < by) or (by <= ym < ay):
                xs.append(ax + (ym - ay) * (bx - ax) / (by - ay))
        xs.sort()
        for xa, xb in zip(xs[0::2], xs[1::2]):
            faces.append([(xa, ya, z1), (xb, ya, z1), (xb, yb, z1), (xa, yb, z1)])
    return faces


def assembly_faces(side, parts, left_keys, case_stl):
    it = board_items(side, left_keys, parts)
    pcb_top = LEDGE_TOP + TAPE_T + parts["pcb"]["t"]
    groups = []
    m = mesh.Mesh.from_file(str(case_stl))
    groups.append((list(m.vectors), CASE_C))
    o = it["outline"]
    nx0, ny0, nx1, ny1 = o["notch"]
    groups.append((_pcb_faces(o, side, pcb_top - parts["pcb"]["t"], pcb_top), PCB_C))
    x = it["xiao"]
    groups.append((_box(x["x_mm"] - XIAO_L / 2, x["y_mm"] - XIAO_W / 2, pcb_top, x["x_mm"] + XIAO_L / 2,
                        x["y_mm"] + XIAO_W / 2, pcb_top + parts["xiao"]["h_total"] - 1.0), XIAO_C))
    bx0, by0, bx1, by1 = it["battery"]
    groups.append((_box(bx0, by0, 1.0, bx1, by1, 1.0 + parts["battery"]["t"]), BAT_C))
    cap_top = pcb_top + parts["ulp"]["height_above_pcb"] + parts["keycap"]["top_above_switch"] - 0.4
    for s in it["switches"]:
        poly = keycap_corners(s, parts)
        groups.append((_prism(poly, cap_top - 1.2, cap_top), CAP_C))
    return groups


def draw3d(groups, path, elev, azim, title, width=1400, height=1000):
    """正射影の Z バッファで三角形を塗る（matplotlib の 3D は大きな面と小さな面の前後を取り違えるため）。"""
    tris, cols = [], []
    for faces, color in groups:
        sh = _shade(faces, color)
        for f, c in zip(faces, sh):
            f = np.asarray(f, dtype=float)
            for k in range(1, len(f) - 1):
                tris.append((f[0], f[k], f[k + 1]))
                cols.append(c)
    t = np.array(tris)
    a, e = math.radians(azim), math.radians(elev)
    rz = np.array([[math.cos(a), -math.sin(a), 0], [math.sin(a), math.cos(a), 0], [0, 0, 1]])
    rx = np.array([[1, 0, 0], [0, math.cos(e), -math.sin(e)], [0, math.sin(e), math.cos(e)]])
    p = t.reshape(-1, 3) @ (rx @ rz).T
    p[:, 1] *= -1
    mn, mx = p[:, :2].min(0), p[:, :2].max(0)
    sc = min((width - 40) / (mx[0] - mn[0]), (height - 40) / (mx[1] - mn[1]))
    xy = (p[:, :2] - mn) * sc + 20
    z = p[:, 2]
    xy, z = xy.reshape(-1, 3, 2), z.reshape(-1, 3)
    img = np.ones((height, width, 3))
    zb = np.full((height, width), -np.inf)
    for (v, zz, c) in zip(xy, z, cols):
        x0, y0 = np.floor(v.min(0)).astype(int)
        x1, y1 = np.ceil(v.max(0)).astype(int)
        x0, y0, x1, y1 = max(x0, 0), max(y0, 0), min(x1, width - 1), min(y1, height - 1)
        if x1 < x0 or y1 < y0:
            continue
        gx, gy = np.meshgrid(np.arange(x0, x1 + 1) + 0.5, np.arange(y0, y1 + 1) + 0.5)
        (ax_, ay), (bx, by), (cx, cy) = v
        d = (by - cy) * (ax_ - cx) + (cx - bx) * (ay - cy)
        if abs(d) < 1e-9:
            continue
        w0 = ((by - cy) * (gx - cx) + (cx - bx) * (gy - cy)) / d
        w1 = ((cy - ay) * (gx - cx) + (ax_ - cx) * (gy - cy)) / d
        w2 = 1 - w0 - w1
        m = (w0 >= -1e-6) & (w1 >= -1e-6) & (w2 >= -1e-6)
        if not m.any():
            continue
        depth = w0 * zz[0] + w1 * zz[1] + w2 * zz[2]
        sub = zb[y0:y1 + 1, x0:x1 + 1]
        upd = m & (depth > sub)
        sub[upd] = depth[upd]
        img[y0:y1 + 1, x0:x1 + 1][upd] = c
    fig, ax = plt.subplots(figsize=(width / 160, height / 160), dpi=160)
    ax.imshow(img); ax.axis("off"); ax.set_title(title, fontsize=10)
    fig.savefig(path, bbox_inches="tight", facecolor="white")
    plt.close(fig)


def draw_top(halves, path, title, parts):
    fig, ax = plt.subplots(figsize=(9, 6), dpi=160)
    for poly_list, color in halves:
        for poly in poly_list:
            ax.add_patch(Polygon(poly, closed=True, facecolor=color, edgecolor="#111", linewidth=0.3))
    ax.autoscale(); ax.set_aspect("equal"); ax.invert_yaxis(); ax.axis("off")
    ax.set_title(title, fontsize=10)
    fig.savefig(path, bbox_inches="tight", facecolor="white")
    plt.close(fig)


def _outline_poly(parts, side, tf):
    iw, id_ = inner_area(parts, "rotated")
    wall = parts["case"]["wall_t"]
    y0, y1 = -(wall + 2.4), id_ + wall
    x0, x1 = -wall, iw + wall
    r = parts["ipad"]["corner_r"]
    pts = [(x0, y0), (x1, y0)]
    for a in np.linspace(0, 90, 10):
        pts.append((x1 - r + r * math.cos(math.radians(a)), y1 - r + r * math.sin(math.radians(a))))
    for a in np.linspace(90, 180, 10):
        pts.append((x0 + r + r * math.cos(math.radians(a)), y1 - r + r * math.sin(math.radians(a))))
    return [tf(p) for p in pts]


def main() -> None:
    parts = load_parts(Path(sys.argv[1]))
    left = assign(generate(json.loads(Path(sys.argv[2]).read_text()), parts, "left"))
    build = Path(sys.argv[3])
    out = build / "render"
    out.mkdir(parents=True, exist_ok=True)
    draw3d(assembly_faces("left", parts, left, build / "case/case_left.stl"), out / "assembly_left.png",
           elev=40, azim=-30, title="左手側（ケース・基板・XIAO・電池・キーキャップ）")

    iw, id_ = inner_area(parts, "rotated")
    gap = 40.0
    halves = []
    for side, dx in (("left", 0.0), ("right", iw + 2.4 + gap)):
        it = board_items(side, left, parts)
        tf = lambda p, dx=dx: (p[0] + dx, p[1])  # noqa: E731
        halves.append(([_outline_poly(parts, side, tf)], "#d9d9d9"))
        halves.append(([[tf(p) for p in keycap_corners(s, parts)] for s in it["switches"]], "#222"))
        x = it["xiao"]
        halves.append(([[tf(p) for p in ((x["x_mm"] - XIAO_L / 2, x["y_mm"] - XIAO_W / 2), (x["x_mm"] + XIAO_L / 2, x["y_mm"] - XIAO_W / 2),
                                          (x["x_mm"] + XIAO_L / 2, x["y_mm"] + XIAO_W / 2), (x["x_mm"] - XIAO_L / 2, x["y_mm"] + XIAO_W / 2))]], XIAO_C))
        bx0, by0, bx1, by1 = it["battery"]
        halves.append(([[tf(p) for p in ((bx0, by0), (bx1, by0), (bx1, by1), (bx0, by1))]], BAT_C))
    draw_top(halves, out / "typing_top.png", "打つとき（左右を離す）", parts)

    # 持ち歩くとき: 左を左に 90° 回し、右を右に 90° 回して奥の辺どうしを合わせる（上から見た図）
    joint = -(parts["case"]["wall_t"] + 2.4)
    carry = []
    for side, sgn in (("left", 1), ("right", -1)):
        it = board_items(side, left, parts)
        # 奥の辺（y = joint）を中央の線 X = 0 に合わせ、x を縦に並べる
        tf = (lambda p, s=sgn: (s * (p[1] - joint), p[0])) if side == "left" else (lambda p: (-(p[1] - joint), iw - p[0]))
        carry.append(([_outline_poly(parts, side, tf)], "#d9d9d9" if side == "left" else "#c4c4c4"))
        carry.append(([[tf(p) for p in keycap_corners(s, parts)] for s in it["switches"]], "#555"))
    ipad_w, ipad_h = max(parts["ipad"]["w"], parts["ipad"]["h"]), min(parts["ipad"]["w"], parts["ipad"]["h"])
    wall = parts["case"]["wall_t"]
    carry.insert(0, ([[(-ipad_w / 2, -wall), (ipad_w / 2, -wall), (ipad_w / 2, ipad_h - wall), (-ipad_w / 2, ipad_h - wall)]], "#9fc3e6"))
    draw_top(carry, out / "carry_top.png", "持ち歩くとき（iPad mini の画面にかぶせる。青が iPad の外形、キーは画面側）", parts)
    print(f"render: {', '.join(p.name for p in sorted(out.glob('*.png')))}")


if __name__ == "__main__":
    main()
