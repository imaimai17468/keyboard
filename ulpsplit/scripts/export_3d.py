#!/usr/bin/env python3
"""3D で見るための STL と、部品の置き方・色（scene.json）を書き出す。

座標は配列・基板の座標（mm、Z が上、ulpsplit/scripts/netlist.py と同じ x・y）。STL のまま書き出し、表示する側で
y を反転して実物の向きにする（gen_case.physical と同じ）。glTF は OCC の書き出しで底面が表示されなかったので使わない。
- 打つとき: 左右を離して、キーを上に向けて並べる
- 横につなぐ: 左右を 90° 回して奥の辺（合わせ目）を合わせ、iPad の画面の上に置く。キーは外を向く
- 重ねる: 右を裏返して左の下に置き、底どうしを合わせる（底の磁石で付く）。左右は鏡写しの形なので外形が重なる
  どれも回転と平行移動だけで、鏡写しにはしない

usage: .venv/bin/python ulpsplit/scripts/export_3d.py ulpsplit/data/parts.json ulpsplit/data/layout_params.json ulpsplit/build/viewer
"""
from __future__ import annotations

import base64
import json
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from gen_case import FOOT_D, RUBBER_T, foot_proud, stack_magnet_proud, zlevels  # noqa: E402
from outline import JOINT_DEPTH_MM, inner_area  # noqa: E402

TYPING_GAP_MM = 50.0  # 「打つとき」の左右のケース内側どうしの距離
WHITE_SOLDER_MASK = (0.92, 0.92, 0.90)  # 白レジスト（2026-12-19 に使う人が選んだ）
CLEAR_PETG = (0.84, 0.88, 0.90)  # 透明 PETG のトップケースとボトムプレート（2026-12-20 に使う人が選んだ）
CLEAR_PETG_OPACITY = 0.35


def _joint_y(parts: dict) -> float:
    from contour import back_wall_t

    return -back_wall_t(parts)


def carry_matrix(side: str, parts: dict, y_offset: float = 0.0) -> list[list[float]]:
    """CAD の座標の 4 × 4 行列。iPad の画面の中心が X = Y = 0、iPad の底が Z = 0。"""
    iw, _ = inner_area(parts, "rotated")
    jy = _joint_y(parts)
    zs = parts["ipad"]["t"] + parts["film"]["t"] + foot_proud(parts)  # 底のゴム足が画面（フィルム）に触れる
    if side == "left":  # (x, y, z) → (−(y − jy), x − iw/2, z + zs)。裏返さず 90° 回すだけ
        return [[0, -1, 0, jy], [1, 0, 0, y_offset - iw / 2], [0, 0, 1, zs], [0, 0, 0, 1]]
    # (x, y, z) → (y − jy, −(x − iw/2), z + zs)
    return [[0, 1, 0, -jy], [-1, 0, 0, y_offset + iw / 2], [0, 0, 1, zs], [0, 0, 0, 1]]


def stack_matrix(side: str, parts: dict) -> list[list[float]]:
    """底どうしを合わせて重ねる。左はキーが上、右は Y 軸まわりに 180° 回してキーが下。
    右の (x, y, z) → (W − x, y, −z) で左の外形と重なる（W は鏡写しの軸の 2 倍、foot_positions と同じ）。
    ゴム足どうしが当たるので、ボトムプレートどうしの間は 2 × ゴム足の出。下の右のキーの天面が Z ≈ 0 に来るよう持ち上げる。"""
    iw, _ = inner_area(parts, "rotated")
    fp = foot_proud(parts)
    dz = STACK_LIFT_MM
    if side == "left":
        return [[1, 0, 0, -iw / 2], [0, 1, 0, 0], [0, 0, 1, dz + 2 * fp], [0, 0, 0, 1]]
    return [[-1, 0, 0, iw / 2], [0, 1, 0, 0], [0, 0, -1, dz], [0, 0, 0, 1]]


STACK_LIFT_MM = 7.0


def carry_y_offset(parts: dict, left_outline) -> float:
    """左右を合わせた外形を iPad の短辺方向に中央寄せする。"""
    bb = left_outline.bounding_box()
    return (inner_area(parts, "rotated")[0] - bb.min.X - bb.max.X) / 2


def ipad_outline(parts: dict):
    from build123d import RectangleRounded

    ip = parts["ipad"]
    return RectangleRounded(max(ip["w"], ip["h"]), min(ip["w"], ip["h"]), ip["corner_r"])


def typing_matrix(side: str, outline) -> list[list[float]]:
    bb = outline.bounding_box()
    dx = -TYPING_GAP_MM / 2 - bb.max.X if side == "left" else TYPING_GAP_MM / 2 - bb.min.X
    return _place(dx, 0, 0)


def _place(x: float, y: float, z: float, rot_deg: float = 0.0) -> list[list[float]]:
    c, s = math.cos(math.radians(rot_deg)), math.sin(math.radians(rot_deg))
    return [[c, -s, 0, x], [s, c, 0, y], [0, 0, 1, z], [0, 0, 0, 1]]


def build_assets(parts: dict, left_keys: list[dict], out: Path) -> dict:
    from build123d import Box, Cylinder, Pos, RectangleRounded, Rot, export_stl, extrude

    from contour import contour, screw_positions
    from gen_case import (SCREW_HEAD_D, SCREW_HEAD_H, SCREW_L, foot_positions, make_case, make_plate, side_magnet_positions,
                          stack_magnet_positions)
    from netlist import XIAO_L, XIAO_W, board_items

    out.mkdir(parents=True, exist_ok=True)
    pcb_t = parts["pcb"]["t"]
    z = zlevels(parts)
    pcb_top = z["pcb_top"]
    sw_h = parts["ulp"]["height_above_pcb"]
    # 市販キャップの天板の下面を Z = 0 とした表示用の近似。
    cap_z0 = pcb_top + sw_h

    colors: dict = {}

    def save(shape, name, rgb):
        export_stl(shape, str(out / f"{name}.stl"), tolerance=0.02, angular_tolerance=0.2)
        colors[name] = rgb

    k = parts["keycap"]
    cap = Pos(0, 0, k["top_above_switch"] - k["height"]) * extrude(
        RectangleRounded(k["w"], k["d"], 1.5), k["height"])
    # 自分で刷る透明 PETG のキャップ（gen_keycap_fdm.py）。F・J は天面の溝（HOMING_GROOVE と同じ寸法）
    groove = Pos(0, 0, k["top_above_switch"] - 0.2) * Box(6.0, 1.2, 0.4)
    save(cap, "keycap", (0.80, 0.85, 0.88))
    save(cap - groove, "keycap_homing", (0.80, 0.85, 0.88))
    # 表示用の近似。薄い台座と、天板を支える上部が見分けられる形にする。
    sw_w, sw_d = parts["ulp"]["body_w"], parts["ulp"]["body_d"]
    base_t, wing_t = 0.35, 0.85
    base = Pos(0, 0, base_t / 2) * Box(sw_w, sw_d, base_t)
    hub = Pos(0, 0, sw_h / 2) * Box(sw_w * 0.5, sw_d * 0.5, sw_h)
    wings = Pos(0, 0, sw_h - wing_t / 2) * Box(sw_w, sw_d * 0.74, wing_t)
    save(base + hub + wings, "switch", (0.68, 0.69, 0.66))
    xh = parts["xiao"]["h_total"]
    xiao = Pos(0, 0, 0.5) * Box(XIAO_L, XIAO_W, 1.0) + Pos(-1.5, 0, 1.0 + (xh - 1.0) / 2 - 0.6) * Box(14, 12, xh - 2.2) \
        + Pos(XIAO_L / 2 - 3.5, 0, xh - 1.6) * Box(7.4 + 1.5, 9.0, 3.2)
    save(xiao, "xiao", (0.32, 0.38, 0.52))
    b = parts["battery"]
    save(Pos(0, 0, b["t"] / 2) * Box(b["w"], b["l"], b["t"]), "battery", (0.72, 0.60, 0.36))
    ip = parts["ipad"]
    ipad = extrude(ipad_outline(parts), ip["t"])
    save(ipad, "ipad", (0.42, 0.43, 0.46))
    screen = Pos(0, 0, ip["t"] + 0.01) * Box(max(ip["w"], ip["h"]) - 16, min(ip["w"], ip["h"]) - 16, 0.02)
    save(screen, "screen", (0.05, 0.06, 0.08))
    save(Pos(0, 0, RUBBER_T / 2 - foot_proud(parts)) * Cylinder(FOOT_D / 2, RUBBER_T), "plate_foot", (0.30, 0.31, 0.33))
    sm = parts["magnet"]
    save(Pos(0, 0, sm["t"] / 2 - stack_magnet_proud(parts)) * Cylinder(sm["d"] / 2, sm["t"]), "plate_magnet", (0.62, 0.64, 0.68))
    # 横につなぐ磁石。軸は y（奥の面に垂直）
    xm = parts["magnet"]
    save(Rot(90, 0, 0) * Cylinder(xm["d"] / 2, xm["t"]), "magnet_side", (0.62, 0.64, 0.68))
    # M2 × 4 スリムヘッド小ねじ（頭の寸法は仮）。頭の座面が Z = 0、頭は下へ、軸は上へ伸びる
    screw = Pos(0, 0, -SCREW_HEAD_H / 2) * Cylinder(SCREW_HEAD_D / 2, SCREW_HEAD_H) \
        + Pos(0, 0, SCREW_L / 2) * Cylinder(1.0, SCREW_L)
    save(screw, "screw", (0.78, 0.78, 0.80))
    from gen_case import INSERT_D, INSERT_L, INSERT_Z0
    save(Pos(0, 0, INSERT_L / 2) * (Cylinder(INSERT_D / 2, INSERT_L) - Cylinder(0.8, INSERT_L + 0.1)), "screw_insert", (0.80, 0.62, 0.25))

    scene: dict = {"units": "mm", "halves": {}, "ipad": {"assets": ["ipad", "screen"]}, "colors": colors, "opacity": {}}
    first_outline = contour(board_items("left", left_keys, parts), parts, "left")["outer"]
    y_offset = carry_y_offset(parts, first_outline)
    for side in ("left", "right"):
        items = board_items(side, left_keys, parts)
        shp = contour(items, parts, side)
        shell = make_case(side, parts, items)
        # トップケースは透明 PETG（2026-12-20 に使う人が決めた）。FDM では層の筋ですりガラスのようになるので、半透明で表示する
        save(shell, f"case_{side}", CLEAR_PETG)
        scene["opacity"][f"case_{side}"] = CLEAR_PETG_OPACITY
        save(make_plate(side, parts, items), f"plate_{side}", CLEAR_PETG)  # ボトムプレートも透明 PETG（2026-12-20）
        scene["opacity"][f"plate_{side}"] = CLEAR_PETG_OPACITY
        save(Pos(0, 0, pcb_top - pcb_t) * extrude(shp["pcb"], pcb_t), f"pcb_{side}", WHITE_SOLDER_MASK)
        inst = [{"asset": f"case_{side}", "m": _place(0, 0, 0)}, {"asset": f"plate_{side}", "m": _place(0, 0, 0)},
                {"asset": f"pcb_{side}", "m": _place(0, 0, 0)}]
        # 頭の座面はボトムプレートの裏の面
        for sx, sy in screw_positions(items, parts, shp):
            inst.append({"asset": "screw", "m": _place(sx, sy, 0)})
            inst.append({"asset": "screw_insert", "m": _place(sx, sy, INSERT_Z0)})
        for fx, fy in foot_positions(side, parts, items):
            inst.append({"asset": "plate_foot", "m": _place(fx, fy, 0)})
        for mx, my in stack_magnet_positions(side, parts, items):
            inst.append({"asset": "plate_magnet", "m": _place(mx, my, 0)})
        for mx, my, mz in side_magnet_positions(side, parts, items):
            inst.append({"asset": "magnet_side", "m": _place(mx, my, mz)})
        for i, (key, s) in enumerate(zip(left_keys, items["switches"])):
            homing = key["kind"] == "main" and key["row"] == 1 and key["col"] == 3
            inst.append({"asset": "switch", "m": _place(s["x_mm"], s["y_mm"], pcb_top, s["rot_deg"])})
            inst.append({"asset": "keycap_homing" if homing else "keycap",
                         "m": _place(s["x_mm"], s["y_mm"], cap_z0, s["rot_deg"])})
        x = items["xiao"]
        inst.append({"asset": "xiao", "m": _place(x["x_mm"], x["y_mm"], pcb_top, -x["rot_deg"])})
        bx0, by0, bx1, by1 = items["battery"]
        inst.append({"asset": "battery", "m": _place((bx0 + bx1) / 2, (by0 + by1) / 2, z["plate_t"])})
        scene["halves"][side] = {"typing": typing_matrix(side, shell), "carry": carry_matrix(side, parts, y_offset),
                                 "stack": stack_matrix(side, parts),
                                 "parts": inst}
    (out / "scene.json").write_text(json.dumps(scene))
    return scene


def main() -> None:
    from layout import generate
    from matrix import assign
    from parts import load_parts

    parts = load_parts(Path(sys.argv[1]))
    left = assign(generate(json.loads(Path(sys.argv[2]).read_text()), parts, "left"))
    out = Path(sys.argv[3])
    scene = build_assets(parts, left, out)
    assets = {name: base64.b64encode((out / f"{name}.stl").read_bytes()).decode("ascii") for name in scene["colors"]}
    template = Path(__file__).with_name("viewer.html").read_text()
    (out / "index.html").write_text(template.replace("__MODEL_DATA__", json.dumps({"model": scene, "assets": assets})))
    for old in out.glob("*.glb"):
        old.unlink()
    total = sum(p.stat().st_size for p in out.glob("*.stl"))
    print(f"viewer assets: {len(list(out.glob('*.stl')))} stl, {total / 1e6:.1f} MB → {out}")


if __name__ == "__main__":
    main()
