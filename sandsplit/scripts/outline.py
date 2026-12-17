"""外形、モジュールの穴、XIAO の穴、ネジの位置。左手側で作り、右手側は x を反転する。

- モジュールの穴は、人差し指の内側の列（col 4）の右に置く。上の端はキーキャップの上の端にそろえる
- XIAO は基板の表に載せ、プレートに穴を開けて逃がす（XIAO の高さ 4.4 < プレートの上面までの 5.0）。
  モジュールの穴の下に置き、USB-C を外形の右の端に向ける
- ネジの柱（φ4.5）は外周に置き、キーキャップ・モジュールの穴・XIAO の穴から 0.4 mm 以上離す
- 外形は、キーキャップ ＋ 2.0、モジュールの区画、XIAO、柱 ＋ 1.0 を包む凸の形（角は丸い）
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
    """柱の中心。キーの位置から決める（キーとキーの間には置かない）。"""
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
    outer_thumb_left = min(p[0] for p in caps[(2, 3)])
    ring_right = max(p[0] for p in caps[(1, 2)])
    return [
        (cx(0), top(0) - clr),                                   # 小指の上
        (cx(4), top(4) - clr),                                   # 内側の列の上
        (cx(0), bottom(0) + clr),                                # 小指の下
        ((ring_right + outer_thumb_left) / 2, bottom(1) + 12.0), # 薬指の下と親指の左の間（外形の左下の角）
        (t1_cx - 2.0, t1_bottom + clr),                          # 中央の親指の下
        (wx1 + clr, wy0 + 2.5),                                  # モジュールの右上
        (wx1 + clr, wy1 - 2.5),                                  # モジュールの右下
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


def _circle_pts(x, y, r, n=32):
    rc = r / math.cos(math.pi / n)      # 外接する多角形にして、半径 r を下回らないようにする
    return [(x + rc * math.cos(2 * math.pi * i / n), y + rc * math.sin(2 * math.pi * i / n)) for i in range(n)]


def _hull(points):
    pts = sorted(set((round(x, 9), round(y, 9)) for x, y in points))
    cross = lambda o, a, b: (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])
    lower, upper = [], []
    for p in pts:
        while len(lower) >= 2 and cross(lower[-2], lower[-1], p) <= 0:
            lower.pop()
        lower.append(p)
    for p in reversed(pts):
        while len(upper) >= 2 and cross(upper[-2], upper[-1], p) <= 0:
            upper.pop()
        upper.append(p)
    return lower[:-1] + upper[:-1]


def outline(keys, side):
    lk = _left(keys, side)
    pts = []
    for k in lk:
        for x, y in keycap_corners(k):
            pts += _circle_pts(x, y, CAP_MARGIN)
    x0, x1, y0, y1 = _window_left(lk)
    for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1)):
        pts += _circle_pts(x, y, WINDOW_RIM)
    a0, a1, b0, b1 = xiao_rect_left(lk)
    for x, y in ((a0, b0), (a1, b0), (a1, b1), (a0, b1)):      # USB-C の口は外形の外へ出すので含めない
        pts += _circle_pts(x, y, XIAO_MARGIN)
    for x, y in _pillars_left(lk):
        pts += _circle_pts(x, y, PILLAR_D / 2 + PILLAR_EDGE)
    hull = _hull(pts)
    if side == "right":
        hull = [(-x, y) for x, y in reversed(hull)]
    return hull


FOOT_D = 8.0                        # 丸いゴム足 φ8
FOOT_PILLARS = (0, 5, 2, 7)         # 足を寄せる柱: 小指の上、モジュールの右上、小指の下、XIAO の下
FOOT_INSET = 7.0                    # 柱から外形の中心へ寄せる距離（皿ネジの頭 φ3.8 と重ならない）


def foot_points(keys, side):
    """ゴム足の位置。四隅の柱から外形の中心へ FOOT_INSET 寄せる。"""
    lk = _left(keys, side)
    ol = outline(lk, "left")
    cx, cy = sum(p[0] for p in ol) / len(ol), sum(p[1] for p in ol) / len(ol)
    pil = _pillars_left(lk)
    out = []
    for i in FOOT_PILLARS:
        x, y = pil[i]
        d = math.hypot(cx - x, cy - y)
        out.append((x + (cx - x) * FOOT_INSET / d, y + (cy - y) * FOOT_INSET / d))
    return [(-x, y) if side == "right" else (x, y) for x, y in out]
