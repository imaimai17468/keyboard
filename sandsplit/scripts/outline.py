"""外形、モジュールの穴、XIAO の穴、ネジの位置。左手側で作り、右手側は x を反転する。

- モジュールの穴は、人差し指の内側の列（col 4）の右に置く。上の端はキーキャップの上の端にそろえる
- XIAO は基板の表に載せ、プレートに穴を開けて逃がす（XIAO の高さ 4.4 < プレートの上面までの 5.0）。
  モジュールの穴の下に置き、USB-C を外形の右の端に向ける
- ネジの柱（φ4.5）は外周に 6 本置き、キーキャップ・モジュールの穴・XIAO の穴から 0.4 mm 以上離す。柱どうしの
  いちばん長い間（76 mm）が 8 本のときと同じになる 6 本（2026-12-17 に利用者が決めた）
- 外形は、キーの列に沿った段々の形（Keyball の土台に寄せる。利用者が決めた）:
  キーキャップ ＋ 2.0 の四角、モジュールの穴 ＋ 3.0、XIAO ＋ 0.5 を合わせ、柱の所は、柱のある辺をその幅いっぱいに
  柱 ＋ 1.0 まで矩形で外へ出す。XIAO の下の矩形の左下の角から水平に左へ、親指まで埋める。親指の下は、中央の親指の
  柱に接し、右の親指のいちばん手前の角を通る直線まで埋める。3 mm より狭いすき間を埋め、角を 1 mm で丸める
"""
from __future__ import annotations

import math

from layout import keycap_corners

LCD_W, LCD_H = 28.8, 52.36          # Waveshare 1.9 インチ（タッチ版のガラスの外形）
TPS43_W, TPS43_H = 40.3, 43.3       # Azoteq TPS43（縦向き）
FIT = 0.4                           # 別々に作る部品どうしの片側のすき間
CAP_MARGIN = 2.0                    # キーキャップから外形まで
WINDOW_GAP = 1.0                    # キーキャップからモジュールの穴まで
WINDOW_RIM = 3.0                    # モジュールの穴から外形まで（下の枠がプレートの裏に乗る分）
PILLAR_D = 4.5                      # M2 のスペーサーの柱
PILLAR_EDGE = 1.0                   # 柱から外形まで
XIAO_L, XIAO_W = 21.0, 17.8
XIAO_USB_OUT = 1.0                  # USB-C が基板の端から出る長さ
USB_PAST = 0.5                      # USB-C の口の先を外形より外へ出す長さ（プラグの根元を基板の縁に当てない）
XIAO_MARGIN = 0.5                   # XIAO の基板から外形まで（最小）
WEB = 3.0                           # モジュールの穴と XIAO の穴の間に残すプレートの幅


def module_window() -> tuple[float, float]:
    return (max(LCD_W, TPS43_W) + 2 * FIT, max(LCD_H, TPS43_H) + 2 * FIT)


def _mirror_rect(r, side):
    x0, x1, y0, y1 = r
    return (-x1, -x0, y0, y1) if side == "right" else r


def _left(keys, side):
    """左手側の座標に戻したキー（右手側は x と回転を反転して渡される）。"""
    if side == "left":
        return keys
    return [{**k, "x_mm": -k["x_mm"], "rot_deg": -k["rot_deg"]} for k in keys]


def _window_left(keys):
    main = [k for k in keys if k["row"] != 3]
    x0 = max(p[0] for k in main if k["col"] == 4 for p in keycap_corners(k)) + WINDOW_GAP
    y0 = min(p[1] for k in main for p in keycap_corners(k))
    w, h = module_window()
    return (x0, x0 + w, y0, y0 + h)


def _pillars_left(keys):
    """柱の中心。キーの位置から決める（キーとキーの間には置かない）。順番は外形とゴム足で使う。"""
    caps = {(k["col"], k["row"]): keycap_corners(k) for k in keys}
    top = lambda c: min(p[1] for p in caps[(c, 0)])
    bottom = lambda c: max(p[1] for p in caps[(c, 2)])
    cx = lambda c: sum(p[0] for p in caps[(c, 0)]) / 4
    clr = PILLAR_D / 2 + 0.5
    wx0, wx1, wy0, wy1 = _window_left(keys)
    xr = xiao_rect_left(keys)
    t1 = caps[(3, 3)]
    t1_bottom = max(p[1] for p in t1)
    t1_cx = sum(p[0] for p in t1) / 4
    return [
        (cx(0), top(0) - clr),                                   # 小指の上
        (cx(4), top(4) - clr),                                   # 内側の列の上
        (cx(0), bottom(0) + clr),                                # 小指の下
        (t1_cx - 2.0, t1_bottom + clr),                          # 中央の親指の下
        (wx1 + clr, wy0 + 2.5),                                  # モジュールの右上
        ((xr[0] + xr[1]) / 2 - 2.0, xr[3] + clr),                # XIAO の下
    ]


def xiao_rect_left(keys):
    wx0, wx1, wy0, wy1 = _window_left(keys)
    edge = wx1 + PILLAR_D / 2 + 0.5 + PILLAR_D / 2 + PILLAR_EDGE   # 外形の右の端（モジュールの右の柱で決まる）
    x1 = edge + USB_PAST - XIAO_USB_OUT
    y0 = wy1 + FIT + WEB + FIT
    return (x1 - XIAO_L, x1, y0, y0 + XIAO_W)


def module_window_rect(keys, side):
    return _mirror_rect(_window_left(_left(keys, side)), side)


def xiao_rect(keys, side):
    return _mirror_rect(xiao_rect_left(_left(keys, side)), side)


def screw_points(keys, side):
    pts = _pillars_left(_left(keys, side))
    return [(-x, y) if side == "right" else (x, y) for x, y in pts]


CORNER_R = 1.0                      # 外形の出っ張った角の丸み
GAP_FILL = 3.0                      # これより狭いすき間は埋める（刃物 φ3 が通らない）


def _cs(pts):
    from manifold3d import CrossSection
    return CrossSection([[list(p) for p in pts]])


def _cells_left(keys):
    """外形を作る四角: キーキャップ ＋ CAP_MARGIN、モジュールの穴 ＋ WINDOW_RIM、XIAO ＋ XIAO_MARGIN。
    (中心, 回転, 半分の幅, 半分の奥行き)。"""
    cells = [((k["x_mm"], k["y_mm"]), math.radians(k["rot_deg"]), 9.0 + CAP_MARGIN, 9.0 + CAP_MARGIN) for k in keys]
    x0, x1, y0, y1 = _window_left(keys)
    cells.append((((x0 + x1) / 2, (y0 + y1) / 2), 0.0, (x1 - x0) / 2 + WINDOW_RIM, (y1 - y0) / 2 + WINDOW_RIM))
    a0, a1, b0, b1 = xiao_rect_left(keys)
    cells.append((((a0 + a1) / 2, (b0 + b1) / 2), 0.0, (a1 - a0) / 2 + XIAO_MARGIN, (b1 - b0) / 2 + XIAO_MARGIN))
    return cells


def _local_rect(cell, u0, u1, v0, v1):
    (cx, cy), a, _hu, _hv = cell
    ca, sa = math.cos(a), math.sin(a)
    return _cs([(cx + u * ca - v * sa, cy + u * sa + v * ca) for u, v in ((u0, v0), (u1, v0), (u1, v1), (u0, v1))])


def _to_local(cell, x, y):
    (cx, cy), a, _hu, _hv = cell
    return (x - cx) * math.cos(a) + (y - cy) * math.sin(a), -(x - cx) * math.sin(a) + (y - cy) * math.cos(a)


def _outline_cs(keys):
    """左手の外形（manifold3d の CrossSection）。"""
    from manifold3d import CrossSection, JoinType
    cells = _cells_left(keys)
    shape = None
    for c in cells:
        r = _local_rect(c, -c[2], c[2], -c[3], c[3])
        shape = r if shape is None else shape + r
    rr = PILLAR_D / 2 + PILLAR_EDGE
    thumbs = [k for k in keys if k["row"] == 3]
    pillars = _pillars_left(keys)
    p_thumb = pillars[3]                                   # 中央の親指の下（親指の下の直線で埋める）
    for x, y in pillars:
        if (x, y) == p_thumb:
            continue
        def gap(c):
            u, v = _to_local(c, x, y)
            return math.hypot(max(abs(u) - c[2], 0), max(abs(v) - c[3], 0))
        c = min(cells, key=gap)                            # 柱にいちばん近い四角の、柱のある辺を外へ出す
        u, v = _to_local(c, x, y)
        hu, hv = c[2], c[3]
        if abs(v) + rr > hv:
            s = 1 if v > 0 else -1
            shape += _local_rect(c, min(-hu, u - rr), max(hu, u + rr), *sorted((s * hv, v + s * rr)))
        if abs(u) + rr > hu:
            s = 1 if u > 0 else -1
            shape += _local_rect(c, *sorted((s * hu, u + s * rr)), min(-hv, v - rr), max(hv, v + rr))
        if abs(u) + rr > hu and abs(v) + rr > hv:
            su, sv = (1 if u > 0 else -1), (1 if v > 0 else -1)
            shape += _local_rect(c, *sorted((su * hu, u + su * rr)), *sorted((sv * hv, v + sv * rr)))
    # XIAO の下の矩形の左下の角から、水平に左へ親指まで埋める
    a0, a1, b0, b1 = xiao_rect_left(keys)
    xb = pillars[5][1] + rr
    top = _window_left(keys)[3]
    shape += _cs([(thumbs[2]["x_mm"], top), (a0 - XIAO_MARGIN, top), (a0 - XIAO_MARGIN, xb), (thumbs[2]["x_mm"], xb)])
    # 親指の下: 右の親指のいちばん手前の角から、中央の親指の柱（柱 ＋ 1.0 の円）に下から接する直線まで埋める
    c2 = next(c for c in cells if c[0] == (thumbs[2]["x_mm"], thumbs[2]["y_mm"]))
    lx, ly = max(((c2[0][0] + u * math.cos(c2[1]) - v * math.sin(c2[1]), c2[0][1] + u * math.sin(c2[1]) + v * math.cos(c2[1]))
                  for u in (-c2[2], c2[2]) for v in (-c2[3], c2[3])), key=lambda p: p[1])
    px, py = p_thumb
    d = math.hypot(px - lx, py - ly)
    ang = math.atan2(py - ly, px - lx) - math.asin((rr + 0.05) / d)  # 角から円への接線のうち、円の下を通るもの
    xl = thumbs[0]["x_mm"] - 9.0 - CAP_MARGIN
    yl = ly + (xl - lx) * math.tan(ang)
    shape += _cs([(xl, top), (lx, top), (lx, ly), (xl, yl)])
    g = GAP_FILL / 2
    shape = shape.offset(g, JoinType.Miter).offset(-g, JoinType.Miter)
    shape = shape.offset(-CORNER_R, JoinType.Round).offset(CORNER_R, JoinType.Round)
    polys = shape.to_polygons()
    outer = max(polys, key=lambda q: abs(CrossSection([q.tolist()]).area()))
    return CrossSection([outer.tolist()])                  # 内側に残った小さな穴は埋める


def outline(keys, side):
    lk = _left(keys, side)
    pts = [(float(x), float(y)) for x, y in _outline_cs(lk).to_polygons()[0]]
    if _area(pts) < 0:
        pts = pts[::-1]
    if side == "right":
        pts = [(-x, y) for x, y in reversed(pts)]
    return pts


def _area(pts):
    return 0.5 * sum(pts[i][0] * pts[(i + 1) % len(pts)][1] - pts[(i + 1) % len(pts)][0] * pts[i][1] for i in range(len(pts)))


FOOT_D = 8.0                        # 丸いゴム足 φ8
FOOT_PILLARS = (0, 4, 2, 5)         # 足を寄せる柱: 小指の上、モジュールの右上、小指の下、XIAO の下
FOOT_INSET = 7.5                    # 柱から足の中心まで（底板のざぐり φ4.9 から 1.0 離れる）
FOOT_EDGE = 1.0                     # 足から外形まで


def foot_points(keys, side):
    """ゴム足の位置。四隅の柱から FOOT_INSET の所で、足が外形の内側に FOOT_EDGE 以上残る向きのうち、外形の中心に
    いちばん近い向き（段々の外形では、中心へまっすぐ寄せると外へはみ出す所がある）。"""
    from manifold3d import CrossSection
    lk = _left(keys, side)
    shape = _outline_cs(lk)
    ol = shape.to_polygons()[0]
    cx, cy = sum(p[0] for p in ol) / len(ol), sum(p[1] for p in ol) / len(ol)
    pil = _pillars_left(lk)
    out = []
    for i in FOOT_PILLARS:
        x, y = pil[i]
        base = math.atan2(cy - y, cx - x)
        best = None
        for k in range(360):
            a = math.radians(k)
            f = (x + FOOT_INSET * math.cos(a), y + FOOT_INSET * math.sin(a))
            if (CrossSection.circle(FOOT_D / 2 + FOOT_EDGE + 0.05, 96).translate(list(f)) - shape).area() > 1e-6:
                continue
            da = abs((a - base + math.pi) % (2 * math.pi) - math.pi)
            if best is None or da < best[0]:
                best = (da, f)
        if best is None:
            raise ValueError(f"柱 {i} の近くにゴム足が入らない")
        out.append(best[1])
    return [(-x, y) if side == "right" else (x, y) for x, y in out]
