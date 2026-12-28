#!/usr/bin/env python3
"""ケースの空洞・基板・ケースの外形の輪郭を作る。直線的な形（主の長方形 ＋ 親指を囲む凸多角形）にする。

座標は ulpsplit/scripts/netlist.py と同じ（左手側。原点は奥の辺の左端、x 右、y 手前、mm）。
- 空洞 = 主のキー・XIAO・電池を囲む長方形と、親指側の凸多角形の和
- 基板 = 空洞を joint_clear だけ内側へ縮め、電池の逃げを切ったもの
- 外形 = 空洞を壁の厚さだけ広げ、奥に合わせ目の厚い壁を足したもの
右手側は左手側の鏡写し。

usage: .venv/bin/python ulpsplit/scripts/contour.py ulpsplit/data/parts.json ulpsplit/data/layout_params.json ulpsplit/build/layout/contour.json
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

from build123d import Circle, Face, Kind, Plane, Polyline, Pos, Rectangle, make_face, mirror, offset

sys.path.insert(0, str(Path(__file__).resolve().parent))
from layout import keycap_corners  # noqa: E402
from netlist import (COPPER_EDGE_MM, NOTCH_CLEAR_MM, SW_FP_D, SW_FP_W, XIAO_COPPER_HALF_Y,  # noqa: E402
                     XIAO_L, XIAO_W, rect_poly)
from outline import JOINT_DEPTH_MM, inner_area  # noqa: E402

BACK_CORNER_R = 3.0
CHORD_MM = 0.1
KEY_OPEN_CLEAR = 0.5  # 上面の開口とキーキャップのすき間
XIAO_WINDOW_CLEAR = 0.8  # 上面の XIAO の窓と XIAO のすき間
BOSS_D = 6.0  # ネジの柱。M2 のインサート（外径 3 × 長さ 3 mm、macjis の残り）を φ3.2 の穴にエポキシで接着する
INSERT_HOLE_D = 3.2
HOLE_WALL = 0.8  # インサートの穴とトップケースの外面の間に残す肉
BACK_BOSS_CLEAR = 0.6  # 柱（壁から内側へふくらむ）と基板の切り欠きのすき間
PART_CLEAR = 0.3  # 基板の切り欠きと部品（スイッチ・ダイオード・XIAO・電池）の距離
DIODE_PAD = (4.6, 1.4)
# 奥の壁を外へ厚くする分（2026-12-26）。重ねて引き離すと、奥の両端のネジの間（約 118 mm）でボトムプレートが開いたので、
# 奥の壁にもネジを足す。元の 3.4 mm（空洞の広げ分を除く）ではインサートの穴 φ3.2 と両側の肉 0.8 mm が入らないので 4.8 mm にする。
# 空洞と基板は動かさない（基板は発注済み）。合わせ目の凸、横につなぐ磁石、鉄片の窓、USB の切り欠きは奥の面と一緒に動く。
# 左右をつなぐと iPad mini の長い辺より約 0.16 mm 長くなり、端が iPad の外形から最大約 0.07 mm 出る（使う人が約 0.1 mm として了承）
BACK_EXTRA_T = 1.4
# 奥の壁に足すネジの x（空洞の左端から、左手側）。右手側の凹（はめ込む凸の受け）、横につなぐ磁石の部屋、USB の切り欠きを避け、
# 奥の両端のネジ（2.05、120.05）との間が約 41・37・40 mm になる所。43 は 2 つ目の凸を 48 からに縮めて空けた（2026-12-26）。
# 柱は作らず、厚くした壁の中にインサートを入れる
BACK_SCREW_X = (43.0, 80.0)
# 手前に足すネジ（左手側の座標、2026-12-29）。重ねて引き離すと、手前の角のネジの間（約 114 mm）でもボトムプレートが開いたため。
# 1 本目は主キーと親指の間の斜辺の、中まで詰まった所。2 本目は親指キーの下で、壁が 1.0 mm しかないので、
# 外形をこのネジのまわりまで外へ広げて（最大 4.0 mm、gen_case._cover_outer）壁の中に入れる。
# 間隔は約 41・41・39 mm になり、奥の辺とそろう。柱は作らず、基板も切り欠かない（基板は発注済み）
FRONT_SCREWS = ((40.5, 77.75), (79.65, 89.62))


def back_wall_t(parts: dict, extra: float = BACK_EXTRA_T) -> float:
    """奥の壁の厚さ（空洞の奥の辺から奥の面まで）。extra=0 は厚くする前（角の 4 本のネジの位置を決めた形）。"""
    return parts["case"]["wall_t"] + JOINT_DEPTH_MM + parts["case"]["joint_clear"] + extra


def face_from_points(pts) -> Face:
    pts = [(float(x), float(y)) for x, y in pts]
    return make_face(Polyline(*pts, close=True)).faces()[0]


def _rect(x0, y0, x1, y1) -> Face:
    return (Pos((x0 + x1) / 2, (y0 + y1) / 2) * Rectangle(x1 - x0, y1 - y0)).faces()[0]


def _fuse(faces: list[Face]) -> Face:
    s = faces[0]
    for f in faces[1:]:
        s = s.fuse(f)
    s = s.clean()
    return max(s.faces(), key=lambda f: f.area)


def _union(faces: list[Face]):
    """離れた島も残したまま合わせる（一番大きい面だけにしない）。"""
    s = faces[0]
    for f in faces[1:]:
        s = s.fuse(f)
    return s.clean()


def _grow(shape, r: float) -> Face:
    return _fuse(offset(shape, r, kind=Kind.ARC).faces())


def _hull(pts: list[tuple[float, float]]) -> list[tuple[float, float]]:
    """点の集まりの凸包（反時計回り）。"""
    pts = sorted(set((round(x, 6), round(y, 6)) for x, y in pts))
    cross = lambda o, a, b: (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])  # noqa: E731
    lo, hi = [], []
    for p in pts:
        while len(lo) >= 2 and cross(lo[-2], lo[-1], p) <= 0:
            lo.pop()
        lo.append(p)
    for p in reversed(pts):
        while len(hi) >= 2 and cross(hi[-2], hi[-1], p) <= 0:
            hi.pop()
        hi.append(p)
    return lo[:-1] + hi[:-1]


def _key_points(s: dict, d: dict, parts: dict, c: float, m: float) -> list:
    """キー 1 つ分（キーキャップ ＋ すき間、スイッチとダイオードの銅箔 ＋ 余白）が占める点。"""
    k = parts["keycap"]
    return (rect_poly(s["x_mm"], s["y_mm"], k["w"] + 2 * c, k["d"] + 2 * c, s["rot_deg"])
            + rect_poly(s["x_mm"], s["y_mm"], SW_FP_W + 2 * m, SW_FP_D + 2 * m, s["rot_deg"])
            + rect_poly(d["x_mm"], d["y_mm"], DIODE_PAD[0] + 2 * m, DIODE_PAD[1] + 2 * m, d["rot_deg"]))


def _left(items: dict, parts: dict) -> dict:
    """直線的な輪郭: 主のキー・XIAO・電池を囲む長方形と、親指のキーを囲む凸多角形を合わせる。"""
    iw, _ = inner_area(parts, "rotated")
    c = parts["case"]["joint_clear"]
    m = COPPER_EDGE_MM + c + CHORD_MM
    sw, di = items["switches"], items["diodes"]
    n_main = 15  # 列 0〜4 × 段 0〜2（layout.generate の順）。残りの 3 つが親指
    main_pts = [p for s, d in zip(sw[:n_main], di[:n_main]) for p in _key_points(s, d, parts, c, m)]
    x = items["xiao"]
    half = XIAO_COPPER_HALF_Y + m
    main_pts += [(x["x_mm"] - half, 0.0), (x["x_mm"] + half, x["y_mm"] + XIAO_L / 2 + m)]
    bx0, by0, bx1, by1 = items["battery"]
    main_pts += [(bx0 - c, by0 - c), (bx1 + c, by1 + c)]
    for p in items["bat_pads"]:
        main_pts += [(p["x_mm"] - 1.5 - m, p["y_mm"] - 1.5 - m), (p["x_mm"] + 1.5 + m, p["y_mm"] + 1.5 + m)]
    xs, ys = [q[0] for q in main_pts], [q[1] for q in main_pts]
    rect = _rect(min(xs), 0.0, max(xs), max(ys))
    # 親指: 親指のキーと、それに続く主の列 3・4 の下の段を凸多角形で囲む
    thumb_pts = [p for s, d in zip(sw[n_main:], di[n_main:]) for p in _key_points(s, d, parts, c, m)]
    thumb_pts += [p for i in (3 * 3 + 2, 4 * 3 + 2) for p in _key_points(sw[i], di[i], parts, c, m)]
    # 主の長方形の右下の角も含める。含めないと、電池の切り欠きの右に細い帯が残り、
    # 帯の下の端と親指の間が開いて、帯が片側だけでつながる形になる（2026-12-20 に使う人が埋めると決めた）
    hull = face_from_points(_hull(thumb_pts + [(max(xs), max(ys))]))
    cavity = _fuse((rect.fuse(hull)).clean().faces())

    pcb = _fuse(offset(cavity, -c, kind=Kind.ARC).faces())
    pcb = _fuse((pcb - _rect(bx0 - NOTCH_CLEAR_MM, by0 - NOTCH_CLEAR_MM, bx1 + NOTCH_CLEAR_MM, by1 + NOTCH_CLEAR_MM)).faces())

    # キーごとに開口し、キーの間に基板を隠す上面を残す。
    k = parts["keycap"]
    cap_openings = [
        rect_poly(s["x_mm"], s["y_mm"], k["w"] + 2 * KEY_OPEN_CLEAR,
                  k["d"] + 2 * KEY_OPEN_CLEAR, s["rot_deg"])
        for s in sw
    ]
    w2 = XIAO_W / 2 + XIAO_WINDOW_CLEAR
    xiao_window = _rect(x["x_mm"] - w2, -1.0, x["x_mm"] + w2,
                        x["y_mm"] + XIAO_L / 2 + XIAO_WINDOW_CLEAR)
    opening = _union([*(face_from_points(points) for points in cap_openings), xiao_window])

    # ネジ柱はキーの間の細い桟を避け、上面の広い部分に置く。
    mx, my = zip(*(point for cap in cap_openings[:n_main] for point in cap))
    main_area = _rect(min(mx), min(my), max(mx), max(my))
    thumb_area = face_from_points(_hull([point for cap in cap_openings[n_main:] for point in cap]))
    screw_keepout = _union([main_area, thumb_area, xiao_window])

    # 主キー側と電池側から親指の張り出しまで、外装をそれぞれ直線でつなぐ。
    main_corners = [(min(xs), 0.0), (max(xs), 0.0), (min(xs), max(ys)), (max(xs), max(ys))]
    case_profile = face_from_points(_hull(main_corners + thumb_pts))

    outer = outer_with_back(case_profile, parts)
    d = {"cavity": cavity, "pcb": pcb, "outer": outer, "profile": case_profile,
         "opening": opening, "screw_keepout": screw_keepout}
    # ネジはすべてトップケースの外側の壁に置き、柱を内側へふくらませる。基板は柱のまわりを切り欠く
    d["screws"] = _find_screws(items, parts, d)
    for sx, sy in d["screws"]:
        pcb = _fuse((pcb - Pos(sx, sy) * Circle(BOSS_D / 2 + BACK_BOSS_CLEAR)).faces())
    d["pcb"] = pcb
    # 奥の壁に足すネジ。壁の中に収まり、基板は切り欠かない
    d["back_screws"] = [(x, round(-back_wall_t(parts) + INSERT_HOLE_D / 2 + HOLE_WALL, 3)) for x in BACK_SCREW_X]
    d["front_screws"] = list(FRONT_SCREWS)
    return d


def outer_with_back(profile: Face, parts: dict, back_extra: float = BACK_EXTRA_T) -> Face:
    """外周の壁を加え、奥の縁を厚くして角を丸める。"""
    wall = parts["case"]["wall_t"]
    back_t = back_wall_t(parts, back_extra)
    outer = _grow(profile, wall)
    bb = outer.bounding_box()
    outer = _fuse((outer & _rect(bb.min.X - 1, -wall, bb.max.X + 1, 1000.0)).faces())
    outer = _fuse([outer, _rect(bb.min.X, -back_t, bb.max.X, 0.0)])
    back_corners = [v for v in outer.vertices() if abs(v.Y + back_t) < 1e-6]
    return outer.fillet_2d(BACK_CORNER_R, back_corners)


def contour(items: dict, parts: dict, side: str) -> dict:
    """side の基板に載せる物の位置（board_items の結果）から、空洞・基板・外形の輪郭（Face）を返す。
    右手側でも、鏡写しの前の左手側の位置から作って鏡写しにする（左右で同じ形にするため）。"""
    if side == "left":
        return _left(items, parts)
    iw, _ = inner_area(parts, "rotated")
    left = _left(_unmirror(items, iw), parts)
    plane = Plane.YZ.offset(iw / 2)
    out = {}
    for k, v in left.items():
        if k in ("screws", "back_screws", "front_screws"):
            out[k] = [(round(iw - x, 3), y) for x, y in v]
            continue
        fs = []
        for f in mirror(v, plane).faces():
            if f.normal_at().Z < 0:  # 鏡写しで表裏が逆になるので、押し出しの向き（+Z）にそろえる
                f = Face(f.wrapped.Reversed())
            fs.append(f)
        out[k] = fs[0] if len(fs) == 1 else _union(fs)
    return out


def _unmirror(items: dict, iw: float) -> dict:
    m = lambda d: {**d, "x_mm": iw - d["x_mm"], "rot_deg": -d["rot_deg"]}  # noqa: E731
    bx0, by0, bx1, by1 = items["battery"]
    return {**items, "switches": [m(s) for s in items["switches"]], "diodes": [m(d) for d in items["diodes"]],
            "xiao": {**items["xiao"], "x_mm": iw - items["xiao"]["x_mm"]},
            "battery": (iw - bx1, by0, iw - bx0, by1),
            "bat_pads": [{**p, "x_mm": iw - p["x_mm"]} for p in items["bat_pads"]]}


def _pts_in_poly(px, py, poly):
    import numpy as np
    x, y = np.asarray(poly)[:, 0], np.asarray(poly)[:, 1]
    x2, y2 = np.roll(x, -1), np.roll(y, -1)
    inside = np.zeros(px.shape, bool)
    for a, b, c, d in zip(x, y, x2, y2):
        cond = ((b > py) != (d > py)) & (px < (c - a) * (py - b) / ((d - b) if d != b else 1e-12) + a)
        inside ^= cond
    return inside


def _dist_to_poly(px, py, poly):
    import numpy as np
    p = np.asarray(poly)
    a, b = p, np.roll(p, -1, axis=0)
    best = np.full(px.shape, np.inf)
    for (ax, ay), (bx, by) in zip(a, b):
        vx, vy = bx - ax, by - ay
        t = np.clip(((px - ax) * vx + (py - ay) * vy) / (vx * vx + vy * vy + 1e-12), 0, 1)
        best = np.minimum(best, np.hypot(px - ax - t * vx, py - ay - t * vy))
    return best


def screw_positions(items: dict, parts: dict, shp: dict) -> list[tuple[float, float]]:
    """トップケースとボトムプレートを留めるネジ（contour が決めた位置）。"""
    return list(shp["screws"]) + list(shp["back_screws"]) + list(shp["front_screws"])


def _find_screws(items: dict, parts: dict, shp: dict) -> list[tuple[float, float]]:
    """左手側の座標で、ネジ 4 本の位置を決める。キーの間には置かない（柱が入らず、ドライバーも通らない）。
    - 奥の壁に 2 本（左右の角にいちばん近い所）
    - 手前の左右に 1 本ずつ: トップケースの外周の内側で、インサートの穴の外に HOLE_WALL の肉が残り、
      柱がキーの開口・部品・鉄片の窓から離れる所のうち、左手前・右手前の角にいちばん近い所
    柱は外側の壁と一体にし、内側へふくらんだ分は基板を切り欠く。"""
    import numpy as np

    from gen_case import _cover_outer, _ipad_window

    wall, c = parts["case"]["wall_t"], parts["case"]["joint_clear"]
    back_t = wall + JOINT_DEPTH_MM + c  # 基板の切り欠きに合わせた元の奥の壁の厚さ（奥の壁を厚くしても、この 4 本は動かさない）
    cb = shp["cavity"].bounding_box()
    back_y = -back_t + INSERT_HOLE_D / 2 + HOLE_WALL

    # 基板の切り欠きに合わせた位置から動かさないよう、奥の壁を厚くする前の外形で決める
    cover = polygon_points(_cover_outer(parts, shp, back_extra=0.0), 0.5)
    ob = _cover_outer(parts, shp, back_extra=0.0).bounding_box()
    gx, gy = np.meshgrid(np.arange(ob.min.X, ob.max.X, 0.5), np.arange(ob.min.Y, ob.max.Y, 0.5))
    px, py = np.append(gx.ravel(), np.arange(ob.min.X, ob.max.X, 0.25)), np.append(gy.ravel(), np.full(len(np.arange(ob.min.X, ob.max.X, 0.25)), back_y))
    r = BOSS_D / 2
    ok = _pts_in_poly(px, py, cover) & (_dist_to_poly(px, py, cover) >= INSERT_HOLE_D / 2 + HOLE_WALL)
    is_back = np.abs(py - back_y) < 1e-9
    # 手前はキーの並び全体（キーの間を含む）を避ける。奥はキー 1 つずつの開口を避ける（列の段差の上の角も使う）
    for f in shp["screw_keepout"].faces():
        opn = polygon_points(f, 0.5)
        ok &= is_back | (~_pts_in_poly(px, py, opn) & (_dist_to_poly(px, py, opn) >= r + 0.3))
    for f in shp["opening"].faces():
        opn = polygon_points(f, 0.5)
        ok &= ~_pts_in_poly(px, py, opn) & (_dist_to_poly(px, py, opn) >= r + 0.3)
    notch = r + BACK_BOSS_CLEAR + PART_CLEAR
    obstacles = [rect_poly(s["x_mm"], s["y_mm"], SW_FP_W, SW_FP_D, s["rot_deg"]) for s in items["switches"]]
    obstacles += [rect_poly(d["x_mm"], d["y_mm"], *DIODE_PAD, d["rot_deg"]) for d in items["diodes"]]
    bx0, by0, bx1, by1 = items["battery"]
    obstacles.append([(bx0, by0), (bx1, by0), (bx1, by1), (bx0, by1)])
    x = items["xiao"]
    obstacles.append(rect_poly(x["x_mm"], x["y_mm"], XIAO_L, 2 * XIAO_COPPER_HALF_Y, x["rot_deg"]))
    for p in items["bat_pads"]:
        obstacles.append(rect_poly(p["x_mm"], p["y_mm"], 3.0, 3.0, 0.0))
    for o in obstacles:
        ok &= ~_pts_in_poly(px, py, o) & (_dist_to_poly(px, py, o) >= notch)
    for s in ("left", "right"):  # 鉄片の窓（右手側の窓も左手側の座標に置いて避ける）
        wb = _ipad_window(s, parts, shp["outer"]).bounding_box()
        win = [(wb.min.X, wb.min.Y), (wb.max.X, wb.min.Y), (wb.max.X, wb.max.Y), (wb.min.X, wb.max.Y)]
        ok &= ~_pts_in_poly(px, py, win) & (_dist_to_poly(px, py, win) >= INSERT_HOLE_D / 2 + HOLE_WALL)
    mid = (cb.min.X + cb.max.X) / 2
    # 奥: 奥の壁の中ほどの高さで、左右の角にいちばん近い所
    back = [q for q in zip(px[ok & is_back], py[ok & is_back])]
    out = [min((q for q in back if q[0] <= mid), key=lambda q: q[0]),
           max((q for q in back if q[0] > mid), key=lambda q: q[0])]
    ok &= py >= (cb.min.Y + cb.max.Y) / 2
    cand = list(zip(px[ok], py[ok]))
    # 左は左手前の角、右は右手前の角にいちばん近い所（ボトムプレートの四隅を押さえる）
    left = [q for q in cand if q[0] <= mid]
    right = [q for q in cand if q[0] > mid]
    if left:
        out.append(max(left, key=lambda q: q[1] - q[0]))
    if right:
        out.append(max(right, key=lambda q: q[1] + q[0]))
    return [(round(float(a), 3), round(float(b), 3)) for a, b in out]


def polygon_points(face: Face, step: float = 0.5) -> list[tuple[float, float]]:
    """外の輪郭を、ほぼ step mm ごとの点の列にする（KiCad の外形線や図に使う）。"""
    w = face.outer_wire()
    n = max(int(w.length / step), 8)
    pts = [w.position_at(i / n) for i in range(n)]
    return [(round(p.X, 4), round(p.Y, 4)) for p in pts]


def hole_points(face: Face, step: float = 0.5) -> list[list[tuple[float, float]]]:
    """内側の輪郭（電池の切り欠きのように、外周に開いていない穴）を、それぞれ点の列にする。"""
    out = []
    for w in face.inner_wires():
        n = max(int(w.length / step), 8)
        out.append([(round(p.X, 4), round(p.Y, 4)) for p in (w.position_at(i / n) for i in range(n))])
    return out


def main() -> None:
    from layout import generate
    from matrix import assign
    from netlist import board_items
    from parts import load_parts

    parts = load_parts(Path(sys.argv[1]))
    left = assign(generate(json.loads(Path(sys.argv[2]).read_text()), parts, "left"))
    out = {}
    for side in ("left", "right"):
        shp = contour(board_items(side, left, parts), parts, side)
        out[side] = {k: polygon_points(shp[k]) for k in ("cavity", "pcb", "outer")}
        out[side]["pcb_holes"] = hole_points(shp["pcb"])
        out[side]["screws"] = screw_positions(board_items(side, left, parts), parts, shp)
        print(f"contour {side}: outer {shp['outer'].area / 100:.1f} cm², pcb {shp['pcb'].area / 100:.1f} cm²")
    Path(sys.argv[3]).write_text(json.dumps(out))


if __name__ == "__main__":
    main()
