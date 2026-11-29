#!/usr/bin/env python3
"""片側 18 キー（5 列 × 3 段 ＋ 親指 3 個）の配列をパラメータから生成する。

出力する keys.json が配列の唯一の元データで、基板・ケース・キーキャップ・ファームはここから作る。

座標: 左手側。x は右向き、y は下向き、単位 mm。列 0 が小指、列 4 が人差し指の内側。
回転 rot_deg は y が下向きの座標での回転で、正の値は画面上で時計回り。
- 列のずらし col_stagger_mm: 正の値でその列が上（y が小さい方）へ動く
- 扇形 col_splay_deg: 列ごとに、その列の中段のキーの中心を軸に回す
- 親指 thumb: 列 4 の下段のキーの中心からの位置と回転
キーキャップどうしのすき間が min_gap_mm より狭くなると、その列を右へ、親指を下へずらして広げる。

usage: .venv/bin/python ulpsplit/scripts/layout.py ulpsplit/data/layout_params.json ulpsplit/data/parts.json ulpsplit/build/layout
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

N_COLS, N_ROWS = 5, 3
PUSH_STEP_MM = 0.05


def _rot(dx: float, dy: float, deg: float) -> tuple[float, float]:
    t = math.radians(deg)
    return dx * math.cos(t) - dy * math.sin(t), dx * math.sin(t) + dy * math.cos(t)


def keycap_corners(k: dict, parts: dict) -> list[tuple[float, float]]:
    hw, hd = parts["keycap"]["w"] / 2, parts["keycap"]["d"] / 2
    out = []
    for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
        dx, dy = _rot(sx * hw, sy * hd, k["rot_deg"])
        out.append((k["x_mm"] + dx, k["y_mm"] + dy))
    return out


def _overlap(a: list, b: list) -> bool:
    """凸多角形どうしが重なるか（分離軸の定理）。"""
    for poly in (a, b):
        for i in range(len(poly)):
            (x1, y1), (x2, y2) = poly[i], poly[(i + 1) % len(poly)]
            nx, ny = y2 - y1, x1 - x2
            pa = [nx * x + ny * y for x, y in a]
            pb = [nx * x + ny * y for x, y in b]
            if max(pa) < min(pb) or max(pb) < min(pa):
                return False
    return True


def _point_seg(p, s1, s2) -> float:
    (px, py), (ax, ay), (bx, by) = p, s1, s2
    vx, vy = bx - ax, by - ay
    t = max(0.0, min(1.0, ((px - ax) * vx + (py - ay) * vy) / (vx * vx + vy * vy)))
    return math.hypot(px - ax - t * vx, py - ay - t * vy)


def _poly_gap(a: list, b: list) -> float:
    if _overlap(a, b):
        return 0.0
    d = math.inf
    for p, q in ((a, b), (b, a)):
        for pt in p:
            for i in range(len(q)):
                d = min(d, _point_seg(pt, q[i], q[(i + 1) % len(q)]))
    return d


def min_keycap_gap(keys: list[dict], parts: dict) -> float:
    polys = [keycap_corners(k, parts) for k in keys]
    return min(_poly_gap(polys[i], polys[j]) for i in range(len(polys)) for j in range(i + 1, len(polys)))


def _gap_to(new: list[dict], placed: list[dict], parts: dict) -> float:
    if not placed:
        return math.inf
    return min(min_keycap_gap([n, p], parts) for n in new for p in placed)


def _column(c: int, x0: float, params: dict, parts: dict) -> list[dict]:
    py = parts["keycap"]["pitch_y"]
    cx, cy = x0, py - params["col_stagger_mm"][c]
    deg = params["col_splay_deg"][c]
    keys = []
    for r in range(N_ROWS):
        dx, dy = _rot(0.0, (r - 1) * py, deg)
        keys.append({"col": c, "row": r, "kind": "main", "x_mm": cx + dx, "y_mm": cy + dy, "rot_deg": deg})
    return keys


def _left(params: dict, parts: dict) -> list[dict]:
    gap = params["min_gap_mm"]
    placed: list[dict] = []
    x = 0.0
    for c in range(N_COLS):
        col = _column(c, x, params, parts)
        while _gap_to(col, placed, parts) < gap:
            x += PUSH_STEP_MM
            col = _column(c, x, params, parts)
        placed += col
        x += parts["keycap"]["pitch_x"]
    base = next(k for k in placed if k["col"] == N_COLS - 1 and k["row"] == N_ROWS - 1)
    for i, t in enumerate(params["thumb"]):
        dy = t["dy_mm"]
        while True:
            key = {"col": i + 1, "row": N_ROWS, "kind": "thumb", "x_mm": base["x_mm"] + t["dx_mm"],
                   "y_mm": base["y_mm"] + dy, "rot_deg": t["rot_deg"]}
            if _gap_to([key], placed, parts) >= gap:
                break
            dy += PUSH_STEP_MM
        placed.append(key)
    return placed


def generate(params: dict, parts: dict, side: str) -> list[dict]:
    keys = _left(params, parts)
    out = []
    for i, k in enumerate(keys):
        k = {"id": i, "side": side, **k}
        if side == "right":
            k["x_mm"], k["rot_deg"] = -k["x_mm"], -k["rot_deg"]
        k["x_mm"], k["y_mm"], k["rot_deg"] = round(k["x_mm"], 4), round(k["y_mm"], 4), round(k["rot_deg"], 4)
        out.append(k)
    return out


def render_svg(keys: list[dict], parts: dict, margin: float = 10.0, ruler: bool = True) -> str:
    """mm 単位の SVG。拡大縮小なしで印刷すると 1:1 になる。縁に 50 mm の目盛りを入れる。"""
    pts = [p for k in keys for p in keycap_corners(k, parts)]
    x0, y0 = min(p[0] for p in pts) - margin, min(p[1] for p in pts) - margin
    w, h = max(p[0] for p in pts) + margin - x0, max(p[1] for p in pts) + margin * 2 - y0
    s = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{w:.2f}mm" height="{h:.2f}mm" '
         f'viewBox="{x0:.2f} {y0:.2f} {w:.2f} {h:.2f}" font-family="sans-serif">',
         f'<rect x="{x0:.2f}" y="{y0:.2f}" width="{w:.2f}" height="{h:.2f}" fill="white"/>']
    for k in keys:
        poly = " ".join(f"{x:.3f},{y:.3f}" for x, y in keycap_corners(k, parts))
        fill = "#d9a441" if k["kind"] == "thumb" else "#e8e8e8"
        s.append(f'<polygon points="{poly}" fill="{fill}" stroke="#222" stroke-width="0.2"/>')
        s.append(f'<text x="{k["x_mm"]:.2f}" y="{k["y_mm"] + 1:.2f}" font-size="3" text-anchor="middle">'
                 f'{k["col"]},{k["row"]}</text>')
    if ruler:
        ry = y0 + h - margin / 2
        s.append(f'<line x1="{x0 + 5:.2f}" y1="{ry:.2f}" x2="{x0 + 55:.2f}" y2="{ry:.2f}" stroke="#c00" stroke-width="0.4"/>')
        s.append(f'<text x="{x0 + 30:.2f}" y="{ry - 1.5:.2f}" font-size="3" text-anchor="middle">50 mm</text>')
    s.append("</svg>")
    return "\n".join(s)


def render_print_html(w_mm: float, h_mm: float, title: str) -> str:
    """layout.svg を A4 に実寸で置く HTML。Chrome の --print-to-pdf で 1:1 の PDF にする。"""
    return (f'<!doctype html><html><head><meta charset="utf-8"><style>'
            f'@page {{ size: A4; margin: 0 }} html,body {{ margin: 0 }}'
            f'img {{ position: absolute; left: 30mm; top: 40mm; width: {w_mm:.2f}mm; height: {h_mm:.2f}mm }}'
            f'p {{ position: absolute; left: 30mm; top: 25mm; font: 11pt sans-serif }}'
            f'</style></head><body><p>{title}</p><img src="layout.svg"></body></html>')


def main() -> None:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from parts import load_parts

    params = json.loads(Path(sys.argv[1]).read_text())
    parts = load_parts(Path(sys.argv[2]))
    out = Path(sys.argv[3])
    out.mkdir(parents=True, exist_ok=True)
    left, right = generate(params, parts, "left"), generate(params, parts, "right")
    (out / "keys.json").write_text(json.dumps({"left": left, "right": right}, ensure_ascii=False, indent=1))
    svg = render_svg(left, parts)
    (out / "layout.svg").write_text(svg)
    w_mm, h_mm = (float(svg.split(f'{a}="')[1].split("mm")[0]) for a in ("width", "height"))
    title = (f"ulpsplit 左手（1:1、間隔 {parts['keycap']['pitch_x']:g} mm・キートップ {parts['keycap']['w']:g} mm）"
             " — 赤い線が 50 mm なら正しい大きさ")
    (out / "print.html").write_text(render_print_html(w_mm, h_mm, title))
    print(f"keys: {len(left)} + {len(right)}, min gap {min_keycap_gap(left, parts):.2f} mm")


if __name__ == "__main__":
    main()
