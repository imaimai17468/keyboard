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

import json
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from gen_case import FLOOR_T, LEDGE_TOP, TAPE_T  # noqa: E402
from outline import JOINT_DEPTH_MM, inner_area  # noqa: E402

TYPING_GAP_MM = 60.0
PAD_T = 0.5  # 持ち歩くとき画面に当てる、底の柔らかいパッドの厚さ


def _joint_y(parts: dict) -> float:
    return -(parts["case"]["wall_t"] + JOINT_DEPTH_MM + parts["case"]["joint_clear"])


def carry_matrix(side: str, parts: dict) -> list[list[float]]:
    """CAD の座標の 4 × 4 行列。iPad の画面の中心が X = Y = 0、iPad の底が Z = 0。"""
    iw, _ = inner_area(parts, "rotated")
    jy = _joint_y(parts)
    zs = parts["ipad"]["t"] + parts["film"]["t"] + PAD_T  # 底のパッドが画面（フィルム）に触れる
    if side == "left":  # (x, y, z) → (−(y − jy), x − iw/2, z + zs)。裏返さず 90° 回すだけ
        return [[0, -1, 0, jy], [1, 0, 0, -iw / 2], [0, 0, 1, zs], [0, 0, 0, 1]]
    # (x, y, z) → (y − jy, −(x − iw/2), z + zs)
    return [[0, 1, 0, -jy], [-1, 0, 0, iw / 2], [0, 0, 1, zs], [0, 0, 0, 1]]


def typing_matrix(side: str, parts: dict) -> list[list[float]]:
    iw, _ = inner_area(parts, "rotated")
    wall = parts["case"]["wall_t"]
    dx = -(iw + wall) - TYPING_GAP_MM / 2 if side == "left" else wall + TYPING_GAP_MM / 2
    return [[1, 0, 0, dx], [0, 1, 0, 0], [0, 0, 1, 0], [0, 0, 0, 1]]


def _place(x: float, y: float, z: float, rot_deg: float = 0.0) -> list[list[float]]:
    c, s = math.cos(math.radians(rot_deg)), math.sin(math.radians(rot_deg))
    return [[c, -s, 0, x], [s, c, 0, y], [0, 0, 1, z], [0, 0, 0, 1]]


def build_assets(parts: dict, left_keys: list[dict], out: Path) -> dict:
    from build123d import Axis, Box, Pos, export_stl, extrude, fillet

    from contour import contour
    from gen_case import make_case
    from gen_keycap import make_keycap
    from netlist import XIAO_L, XIAO_W, board_items

    out.mkdir(parents=True, exist_ok=True)
    pcb_t = parts["pcb"]["t"]
    pcb_top = LEDGE_TOP + TAPE_T + pcb_t
    sw_h = parts["ulp"]["height_above_pcb"]
    cap_z0 = pcb_top + sw_h + 1.45  # キーキャップのスカートの下端をスイッチの天面に置く（厚さの見積もりと同じ安全側）

    colors: dict = {}

    def save(shape, name, rgb):
        export_stl(shape, str(out / f"{name}.stl"), tolerance=0.02, angular_tolerance=0.2)
        colors[name] = rgb

    k = parts["keycap"]
    save(make_keycap(k["w"], k["d"], False), "keycap", (0.13, 0.13, 0.14))
    save(make_keycap(k["w"], k["d"], True), "keycap_homing", (0.13, 0.13, 0.14))
    save(Pos(0, 0, sw_h / 2) * Box(13.08, 13.6, sw_h), "switch", (0.86, 0.86, 0.84))
    xh = parts["xiao"]["h_total"]
    xiao = Pos(0, 0, 0.5) * Box(XIAO_L, XIAO_W, 1.0) + Pos(-1.5, 0, 1.0 + (xh - 1.0) / 2 - 0.6) * Box(14, 12, xh - 2.2) \
        + Pos(XIAO_L / 2 - 3.5, 0, xh - 1.6) * Box(7.4 + 1.5, 9.0, 3.2)
    save(xiao, "xiao", (0.32, 0.38, 0.52))
    b = parts["battery"]
    save(Pos(0, 0, b["t"] / 2) * Box(b["w"], b["l"], b["t"]), "battery", (0.72, 0.60, 0.36))
    ip = parts["ipad"]
    ipad = Pos(0, 0, ip["t"] / 2) * Box(max(ip["w"], ip["h"]), min(ip["w"], ip["h"]), ip["t"])
    ipad = fillet(ipad.edges().filter_by(Axis.Z), ip["corner_r"])
    save(ipad, "ipad", (0.42, 0.43, 0.46))
    screen = Pos(0, 0, ip["t"] + 0.01) * Box(max(ip["w"], ip["h"]) - 16, min(ip["w"], ip["h"]) - 16, 0.02)
    save(screen, "screen", (0.05, 0.06, 0.08))

    scene: dict = {"units": "mm", "halves": {}, "ipad": {"assets": ["ipad", "screen"]}, "colors": colors}
    for side in ("left", "right"):
        items = board_items(side, left_keys, parts)
        shp = contour(items, parts, side)
        save(make_case(side, parts, items), f"case_{side}", (0.10, 0.10, 0.11))
        save(Pos(0, 0, pcb_top - pcb_t) * extrude(shp["pcb"], pcb_t), f"pcb_{side}", (0.17, 0.42, 0.24))
        inst = [{"asset": f"case_{side}", "m": _place(0, 0, 0)}, {"asset": f"pcb_{side}", "m": _place(0, 0, 0)}]
        for i, (key, s) in enumerate(zip(left_keys, items["switches"])):
            homing = key["kind"] == "main" and key["row"] == 1 and key["col"] == 3
            inst.append({"asset": "switch", "m": _place(s["x_mm"], s["y_mm"], pcb_top, s["rot_deg"])})
            inst.append({"asset": "keycap_homing" if homing else "keycap",
                         "m": _place(s["x_mm"], s["y_mm"], cap_z0, s["rot_deg"])})
        x = items["xiao"]
        inst.append({"asset": "xiao", "m": _place(x["x_mm"], x["y_mm"], pcb_top, x["rot_deg"])})
        bx0, by0, bx1, by1 = items["battery"]
        inst.append({"asset": "battery", "m": _place((bx0 + bx1) / 2, (by0 + by1) / 2, FLOOR_T)})
        scene["halves"][side] = {"typing": typing_matrix(side, parts), "carry": carry_matrix(side, parts),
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
    build_assets(parts, left, out)
    for old in out.glob("*.glb"):
        old.unlink()
    total = sum(p.stat().st_size for p in out.glob("*.stl"))
    print(f"viewer assets: {len(list(out.glob('*.stl')))} stl, {total / 1e6:.1f} MB → {out}")


if __name__ == "__main__":
    main()
