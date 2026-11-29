#!/usr/bin/env python3
"""片側の配列が、iPad mini の半分の外形に収まるかを判定する。

左右をつなぐと iPad mini の画面を覆う 1 枚になる。片側はその半分で、2 つの置き方がある:
- upright: 打つときの向きのまま、iPad の長い辺に沿って左右に並べる。片側は 幅 = 長い辺 / 2、奥行き = 短い辺
- rotated: 持ち歩くときに片側を 90° 回して並べる。片側は 幅 = 短い辺、奥行き = 長い辺 / 2
判定はケースの壁と、合わせ目の凸凹の分を引いた内側で行う。XIAO と電池はキーの下に重ねず、
キーの横（右側の帯）か上（奥側の帯）に置けることも確かめる。

usage: .venv/bin/python ulpsplit/scripts/outline.py ulpsplit/build/layout/keys.json ulpsplit/data/parts.json
"""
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


def check_fit(keys: list[dict], parts: dict, orientation: str) -> dict:
    pts = [p for k in keys for p in keycap_corners(k, parts)]
    kw = max(p[0] for p in pts) - min(p[0] for p in pts)
    kd = max(p[1] for p in pts) - min(p[1] for p in pts)
    iw, id_ = inner_area(parts, orientation)
    res = {"fits": False, "key_bbox": (kw, kd), "free_for_xiao_battery": (0.0, 0.0), "reason": ""}
    if kw > iw or kd > id_:
        res["reason"] = f"キーの囲み {kw:.1f} × {kd:.1f} mm が内側 {iw:.1f} × {id_:.1f} mm に入らない"
        return res
    xiao = (parts["xiao"]["w"], parts["xiao"]["l"])
    batt = (parts["battery"]["w"], parts["battery"]["l"])
    side = (iw - kw - PART_GAP_MM, id_)
    top = (iw, id_ - kd - PART_GAP_MM)
    res["free_for_xiao_battery"] = max(side, top, key=lambda b: max(b[0], 0) * max(b[1], 0))
    if _fits_two(*side, xiao, batt) or _fits_two(*top, xiao, batt):
        res["fits"] = True
        res["reason"] = "収まる"
    else:
        res["reason"] = "キーは入るが、XIAO と電池を置く場所が足りない"
    return res


def main() -> None:
    from parts import load_parts

    keys = json.loads(Path(sys.argv[1]).read_text())["left"]
    parts = load_parts(Path(sys.argv[2]))
    for o in ("upright", "rotated"):
        r = check_fit(keys, parts, o)
        fw, fd = r["free_for_xiao_battery"]
        print(f"{o}: 外形 {half_outline(parts, o)[0]:.1f} × {half_outline(parts, o)[1]:.1f}, "
              f"内側 {inner_area(parts, o)[0]:.1f} × {inner_area(parts, o)[1]:.1f}, "
              f"キー {r['key_bbox'][0]:.1f} × {r['key_bbox'][1]:.1f}, 空き {fw:.1f} × {fd:.1f} → {r['reason']}")


if __name__ == "__main__":
    main()
