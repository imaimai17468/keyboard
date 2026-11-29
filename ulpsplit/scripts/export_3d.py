#!/usr/bin/env python3
"""3D で見るための STL と、部品の置き方・色（scene.json）を書き出す。

座標は配列・基板の座標（mm、Z が上、ulpsplit/scripts/netlist.py と同じ x・y）。STL のまま書き出し、表示する側で
y を反転して実物の向きにする（gen_case.physical と同じ）。glTF は OCC の書き出しで底面が表示されなかったので使わない。
- 打つとき: 左右を離して、キーを上に向けて並べる
- 持ち歩くとき: 左右を 90° 回して奥の辺（合わせ目）を iPad の中心線に合わせ、底（パッド）を画面に当てる。
  キーは外を向く。どちらも回転と平行移動だけで、鏡写しにはしない

usage: .venv/bin/python ulpsplit/scripts/export_3d.py ulpsplit/data/parts.json ulpsplit/data/layout_params.json ulpsplit/build/viewer
"""
from __future__ import annotations

import base64
import json
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from gen_case import FOOT_D, RUBBER_T, foot_proud, zlevels  # noqa: E402
from outline import JOINT_DEPTH_MM, inner_area  # noqa: E402

TYPING_GAP_MM = 50.0  # 「打つとき」の左右のケース内側どうしの距離
BLACK_SOLDER_MASK = (0.018, 0.018, 0.02)


def _joint_y(parts: dict) -> float:
    return -(parts["case"]["wall_t"] + JOINT_DEPTH_MM + parts["case"]["joint_clear"])


def carry_matrix(side: str, parts: dict, y_offset: float = 0.0) -> list[list[float]]:
    """CAD の座標の 4 × 4 行列。iPad の画面の中心が X = Y = 0、iPad の底が Z = 0。"""
    iw, _ = inner_area(parts, "rotated")
    jy = _joint_y(parts)
    zs = parts["ipad"]["t"] + parts["film"]["t"] + foot_proud(parts)  # 底のゴム足が画面（フィルム）に触れる
    if side == "left":  # (x, y, z) → (−(y − jy), x − iw/2, z + zs)。裏返さず 90° 回すだけ
        return [[0, -1, 0, jy], [1, 0, 0, y_offset - iw / 2], [0, 0, 1, zs], [0, 0, 0, 1]]
    # (x, y, z) → (y − jy, −(x − iw/2), z + zs)
    return [[0, 1, 0, -jy], [-1, 0, 0, y_offset + iw / 2], [0, 0, 1, zs], [0, 0, 0, 1]]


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
    from build123d import Box, Circle, Cone, Cylinder, Kind, Pos, export_stl, extrude, offset

    from contour import contour, screw_positions
    from gen_case import CSK_D, CSK_DEPTH, PLATE_HOLE_D, SCREW_HEAD_D, foot_positions, ipad_windows, make_case, make_plate
    from gen_keycap import make_keycap
    from netlist import XIAO_L, XIAO_W, board_items

    out.mkdir(parents=True, exist_ok=True)
    pcb_t = parts["pcb"]["t"]
    z = zlevels(parts)
    pcb_top = z["pcb_top"]
    sw_h = parts["ulp"]["height_above_pcb"]
    # CHERRY Schnittstelle MX-ULP p.1: 天板の内側がスイッチの羽根に載り、スカートは周囲を覆う。
    # キーキャップの STEP は天板の内側が Z = 0。
    cap_z0 = pcb_top + sw_h

    colors: dict = {}

    def save(shape, name, rgb):
        export_stl(shape, str(out / f"{name}.stl"), tolerance=0.02, angular_tolerance=0.2)
        colors[name] = rgb

    k = parts["keycap"]
    save(make_keycap(k["w"], k["d"], False), "keycap", (0.13, 0.13, 0.14))
    save(make_keycap(k["w"], k["d"], True), "keycap_homing", (0.13, 0.13, 0.14))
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
    # M2 低頭皿ねじ（頭 φ3.0、90°、全長 4 mm）。頭の面が Z = 0、上へ伸びる
    head_h = (SCREW_HEAD_D - 2.0) / 2
    screw = Pos(0, 0, head_h / 2) * Cone(SCREW_HEAD_D / 2, 1.0, head_h) + Pos(0, 0, 2.0) * Cylinder(1.0, 4.0 - 0.02)
    save(screw, "screw", (0.78, 0.78, 0.80))
    from gen_case import INSERT_D, INSERT_L, INSERT_Z0
    save(Pos(0, 0, INSERT_L / 2) * (Cylinder(INSERT_D / 2, INSERT_L) - Cylinder(0.8, INSERT_L + 0.1)), "screw_insert", (0.80, 0.62, 0.25))

    scene: dict = {"units": "mm", "halves": {}, "ipad": {"assets": ["ipad", "screen"]}, "colors": colors}
    first_outline = contour(board_items("left", left_keys, parts), parts, "left")["outer"]
    y_offset = carry_y_offset(parts, first_outline)
    for side in ("left", "right"):
        items = board_items(side, left_keys, parts)
        shp = contour(items, parts, side)
        shell = make_case(side, parts, items)
        save(shell, f"case_{side}", (0.10, 0.10, 0.11))
        save(make_plate(side, parts, items), f"plate_{side}", BLACK_SOLDER_MASK)
        # iPad に付ける鉄片: 底板の窓（片側 0.2 mm 小さく）に入れ、下面を底板の下面にそろえる
        iron = extrude(offset(ipad_windows(side, parts, items), -0.2, kind=Kind.ARC), z["plate_t"])
        if iron.bounding_box().min.Z < -1e-6:
            iron = Pos(0, 0, z["plate_t"]) * iron
        save(iron, f"iron_{side}", (0.55, 0.56, 0.58))
        pcb = shp["pcb"]
        for sx, sy in screw_positions(items, parts, shp):
            if sy > 0:
                pcb = pcb - Pos(sx, sy) * Circle(PLATE_HOLE_D / 2)
        save(Pos(0, 0, pcb_top - pcb_t) * extrude(pcb, pcb_t), f"pcb_{side}", BLACK_SOLDER_MASK)
        inst = [{"asset": f"case_{side}", "m": _place(0, 0, 0)}, {"asset": f"plate_{side}", "m": _place(0, 0, 0)},
                {"asset": f"iron_{side}", "m": _place(0, 0, 0)},
                {"asset": f"pcb_{side}", "m": _place(0, 0, 0)}]
        # 頭は皿穴に沈む: 頭の円すいと皿穴の円すいが当たる高さ（裏の面から (CSK_D − 頭の径) / 2 引っ込む）
        for sx, sy in screw_positions(items, parts, shp):
            inst.append({"asset": "screw", "m": _place(sx, sy, (CSK_D - SCREW_HEAD_D) / 2)})
            inst.append({"asset": "screw_insert", "m": _place(sx, sy, INSERT_Z0)})
        for fx, fy in foot_positions(side, parts, items):
            inst.append({"asset": "plate_foot", "m": _place(fx, fy, 0)})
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
