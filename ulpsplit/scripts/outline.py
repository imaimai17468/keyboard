#!/usr/bin/env python3
"""片側の配列が、iPad mini の半分の外形に収まるかを判定する。

左右をつなぐと iPad mini の画面を覆う 1 枚になる。片側はその半分で、2 つの置き方がある:
- upright: 打つときの向きのまま、iPad の長い辺に沿って左右に並べる。片側は 幅 = 長い辺 / 2、奥行き = 短い辺
- rotated: 持ち歩くときに片側を 90° 回して並べる。片側は 幅 = 短い辺、奥行き = 長い辺 / 2
判定はケースの壁と、合わせ目の凸凹の分を引いた内側で行う。XIAO と電池はキーの下に重ねず、
キー全体の外接矩形を使い、横（右側の帯）か上（奥側の帯）に置けるかを概算する。
- キーの囲みは内側の左奥の角に置き、壁とのすき間 case.joint_clear を四方に空ける
- 合わせ目は、rotated では奥の長い辺、upright では右の辺。合わせ目でない側の 2 つの角は iPad と同じに丸く
  （内側の半径 = ipad.corner_r − wall_t）、キーの角や XIAO・電池がそこに入らないことを確かめる

usage: .venv/bin/python ulpsplit/scripts/outline.py ulpsplit/build/layout/keys.json ulpsplit/data/parts.json
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from layout import keycap_corners  # noqa: E402

JOINT_DEPTH_MM = 2.0  # 合わせ目の凸の出っ張り（作り手の判断）
PART_GAP_MM = 1.0  # XIAO・電池どうし、キーとの間に空ける距離


def half_outline(parts: dict, orientation: str) -> tuple[float, float]:
    long, short = max(parts["ipad"]["w"], parts["ipad"]["h"]), min(parts["ipad"]["w"], parts["ipad"]["h"])
    return (long / 2, short) if orientation == "upright" else (short, long / 2)


def inner_area(parts: dict, orientation: str) -> tuple[float, float]:
    w, d = half_outline(parts, orientation)
    wall, joint = parts["case"]["wall_t"], JOINT_DEPTH_MM + parts["case"]["joint_clear"]
    w, d = w - 2 * wall, d - 2 * wall
    return (w - joint, d) if orientation == "upright" else (w, d - joint)


def _fits_two(band_w: float, band_d: float, a: tuple, b: tuple) -> bool:
    """長方形 a と b を、どちらも 90° 回してよいとして、帯の中に縦か横に並べられるか。"""
    for aw, ad in (a, a[::-1]):
        for bw, bd in (b, b[::-1]):
            if aw + PART_GAP_MM + bw <= band_w and max(ad, bd) <= band_d:
                return True
            if ad + PART_GAP_MM + bd <= band_d and max(aw, bw) <= band_w:
                return True
    return False


FIT_INPUTS = ["keycap.w", "keycap.d", "ipad.w", "ipad.h", "ipad.corner_r", "case.wall_t", "case.joint_clear",
              "xiao.w", "xiao.l", "battery.w", "battery.l"]


def _rounded_corners(parts: dict, orientation: str) -> tuple[float, list[tuple[float, float, int, int]]]:
    """内側の丸い角の半径と、角ごとの (中心 x, 中心 y, x の向き, y の向き)。向きは角の外側を指す。"""
    iw, id_ = inner_area(parts, orientation)
    r = max(parts["ipad"]["corner_r"] - parts["case"]["wall_t"], 0.0)
    if orientation == "rotated":  # 合わせ目は奥 → 手前の 2 つが丸い
        return r, [(r, id_ - r, -1, 1), (iw - r, id_ - r, 1, 1)]
    return r, [(r, r, -1, -1), (r, id_ - r, -1, 1)]  # 合わせ目は右 → 左の 2 つが丸い


def _in_corner(x: float, y: float, r: float, corners: list, clear: float) -> bool:
    for cx, cy, sx, sy in corners:
        if (x - cx) * sx > 0 and (y - cy) * sy > 0 and ((x - cx) ** 2 + (y - cy) ** 2) ** 0.5 > r - clear:
            return True
    return False


def check_fit(keys: list[dict], parts: dict, orientation: str, unverified: set[str] | None = None) -> dict:
    pts = [p for k in keys for p in keycap_corners(k, parts)]
    kw = max(p[0] for p in pts) - min(p[0] for p in pts)
    kd = max(p[1] for p in pts) - min(p[1] for p in pts)
    iw, id_ = inner_area(parts, orientation)
    c = parts["case"]["joint_clear"]
    r, corners = _rounded_corners(parts, orientation)
    res = {"fits": False, "key_bbox": (kw, kd), "free_for_xiao_battery": (0.0, 0.0), "reason": "",
           "assumes_unverified": sorted(set(FIT_INPUTS) & (unverified or set()))}
    if kw + 2 * c > iw or kd + 2 * c > id_:
        res["reason"] = (f"キーの囲み {kw:.1f} × {kd:.1f} mm に壁とのすき間 {c:g} mm を足すと、"
                         f"内側 {iw:.1f} × {id_:.1f} mm に入らない")
        return res
    xiao = (parts["xiao"]["w"], parts["xiao"]["l"])
    batt = (parts["battery"]["w"], parts["battery"]["l"])
    # 丸い角の範囲には置かない（安全側）: rotated は右の帯の手前、upright は奥の帯の左を r だけ削る
    side = (iw - kw - 2 * c - PART_GAP_MM, id_ - 2 * c - (r if orientation == "rotated" else 0.0))
    top = (iw - 2 * c - (r if orientation == "upright" else 0.0), id_ - kd - 2 * c - PART_GAP_MM)
    res["free_for_xiao_battery"] = max(side, top, key=lambda b: max(b[0], 0) * max(b[1], 0))
    if not (_fits_two(*side, xiao, batt) or _fits_two(*top, xiao, batt)):
        res["reason"] = "キー全体の外接矩形の外では XIAO と電池を置く帯が不足。実配置は CAD で確認する"
        return res
    x0, y0 = min(p[0] for p in pts), min(p[1] for p in pts)
    if any(_in_corner(x - x0 + c, y - y0 + c, r, corners, c) for x, y in pts):
        res["reason"] = f"キーの角が、ケースの丸い角（内側の半径 {r:.1f} mm）に当たる"
        return res
    res["fits"] = True
    res["reason"] = "収まる"
    return res


def main() -> None:
    from parts import load_parts, unverified_keys

    keys = json.loads(Path(sys.argv[1]).read_text())["left"]
    parts = load_parts(Path(sys.argv[2]))
    unverified = unverified_keys(Path(sys.argv[2]))
    for o in ("upright", "rotated"):
        r = check_fit(keys, parts, o, unverified)
        fw, fd = r["free_for_xiao_battery"]
        print(f"{o}: 外形 {half_outline(parts, o)[0]:.1f} × {half_outline(parts, o)[1]:.1f}, "
              f"内側 {inner_area(parts, o)[0]:.1f} × {inner_area(parts, o)[1]:.1f}, "
              f"キー {r['key_bbox'][0]:.1f} × {r['key_bbox'][1]:.1f}, 空き {fw:.1f} × {fd:.1f} → {r['reason']}"
              + (f"（未確認の値に頼っている: {', '.join(r['assumes_unverified'])}）" if r["assumes_unverified"] else ""))


if __name__ == "__main__":
    main()
