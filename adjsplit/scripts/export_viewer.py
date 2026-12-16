#!/usr/bin/env python3
"""3D 表示のページを作る。部品は 1 回だけ STL にし、置き方（pose）ごとに位置（4×4 の行列）を渡す。

  .venv/bin/python adjsplit/scripts/export_viewer.py adjsplit/scripts/viewer.html adjsplit/docs/artifact/index.html

ぶつかりの結果は assembly.check / check_rigid で、置き方ごとに測ったものを載せる。
"""
from __future__ import annotations

import base64
import json
import math
import sys
import tempfile
from pathlib import Path

from build123d import export_stl

sys.path.insert(0, str(Path(__file__).resolve().parent))
import assembly as A  # noqa: E402
import parts as PT  # noqa: E402


def stl_b64(shape, coarse=False) -> str:
    with tempfile.NamedTemporaryFile(suffix=".stl") as f:
        export_stl(shape, f.name, tolerance=0.1 if coarse else 0.05, angular_tolerance=0.6 if coarse else 0.4)
        return base64.b64encode(Path(f.name).read_bytes()).decode()


def mat(x=0.0, y=0.0, ang=0.0):
    a = math.radians(ang)
    c, s = math.cos(a), math.sin(a)
    return [c, -s, 0, x, s, c, 0, y, 0, 0, 1, 0, 0, 0, 0, 1]


def main(template: Path, out: Path):
    assets, colors, cats = {}, {}, {}

    def add(key, part, coarse=False):
        assets[key] = stl_b64(part.shape, coarse)
        colors[key] = part.color
        cats[key] = part.category

    local_cols, local_thumb = A.column_parts(), A.thumb_parts()
    pad, lcd = A.base_parts("pad"), A.base_parts("lcd")
    side_only = {"trackpad", "riser", "cover", "lcd", "spacers"}
    fixed = [p.name for p in pad if p.name not in side_only]
    for p in pad:
        add(p.name, p)
    for p in lcd:
        if p.name in ("lcd", "spacers"):
            add(p.name, p)
        if p.name == "cover":
            add("cover_lcd", p)
    for p in local_cols:
        add("c_" + p.name, p)
    # 列のネジ（列の中心が原点。列と一緒に動く）
    add("c_screws", A.Part("col_screws", A.bottom_screw(A.COL_SCREW_X, -A.COL_SCREW_Y, A.SCREW_LEN),
                           (0.55, 0.55, 0.58), "ネジ"))
    for p in local_thumb:
        add("t_" + p.name, p)
    # 親指のネジとナットは 1 個分を原点に置き、置き方ごとに位置を渡す
    one = A.thumb_fix_parts([(0.0, 0.0, 0.0, 0.0)])
    add("t_screw", one[0])

    rigid = {m: A.check_rigid(local_cols, local_thumb, m) for m in ("pad", "lcd")}
    report = {}
    for pname, spec in A.POSES.items():
        _items, hits = A.check(spec, "pad", local_cols, local_thumb)
        report[pname] = hits
        print(pname, hits or "ぶつかりなし", flush=True)
    # 動く部品の置き方は、ページの中でスライダーの値から計算する。電線は、動く点の番号と一緒に渡す
    paths = A.cable_paths([0.0] * 5, (0.0, 0.0, 0.0))
    cables = []
    for k, (pts, n) in enumerate(paths):
        move = {"kind": "col", "i": k, "idx": [0, 1, 2]} if k < 5 else {"kind": "thumb", "idx": [0, 1, 2, 3]}
        cables.append({"pts": [[round(c, 3) for c in p] for p in pts], "n": n, "move": move})
    rig = {
        "col_x": A.COL_X, "col_y": [A.col_y(i) for i in range(5)], "names": A.NAMES,
        "thumb_x": A.THUMB_X, "thumb_y": A.THUMB_Y,
        "t_screws": [[x, y] for (x, y, _d, _a) in A.thumb_screw_default()],
        "col_assets": ["c_" + p.name for p in local_cols] + ["c_screws"],
        "thumb_assets": ["t_" + p.name for p in local_thumb],
        "col_up": A.COL_UP, "t_side": A.T_SIDE,
        "presets": {k: {"col": v["col"], "thumb": v["thumb"][0]} for k, v in A.POSES.items()},
        "cables": cables, "wire_pitch": A.WIRE_PITCH,
    }
    model = {"assets": assets, "colors": colors, "categories": cats, "fixed": fixed, "left": ["trackpad", "riser", "cover"],
             "right": ["lcd", "spacers", "cover_lcd"], "wire_d": A.WIRE_D, "rig": rig,
             "size": [round(A.outline().bounding_box().max.X, 1), round(A.outline().bounding_box().max.Y, 1)], "gap": 40.0}
    data = {"model": model, "report": report, "rigid": rigid, "unverified": A.UNVERIFIED,
            "dims": {"base": list(A.size())}}
    html = template.read_text().replace("__MODEL_DATA__", json.dumps(data, ensure_ascii=False))
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(html)
    print("written", out, round(len(html) / 1e6, 2), "MB")


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]))
