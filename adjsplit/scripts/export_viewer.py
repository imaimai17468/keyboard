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
    add("c_screws", A.Part("col_screws", A.union(A.bottom_screw(A.COL_SCREW_X, e * (A.KEY / 2 + A.END / 2), A.SCREW_LEN) for e in (-1, 1)),
                           (0.55, 0.55, 0.58), "ネジ"))
    for p in local_thumb:
        add("t_" + p.name, p)
    # 親指のネジとナットは 1 個分を原点に置き、置き方ごとに位置を渡す
    one = A.thumb_fix_parts([(0.0, 0.0, 0.0, 0.0)])
    add("t_screw", one[0])
    add("t_nut", one[1])

    rigid = {m: A.check_rigid(local_cols, local_thumb, m) for m in ("pad", "lcd")}
    poses, report, wires = {}, {}, {}
    for i, (pname, spec) in enumerate(A.POSES.items()):
        _items, hits = A.check(spec, "pad", local_cols, local_thumb)
        report[pname] = hits
        items = []
        for c in range(5):
            m = mat(A.COL_X[c], A.col_y(c) + spec["col"][c])
            items += [["c_" + p.name, m] for p in local_cols] + [["c_screws", m]]
        (cx, cy, ang), screws = A.thumb_pose(*spec["thumb"])
        m = mat(cx, cy, ang)
        items += [["t_" + p.name, m] for p in local_thumb]
        for (x, y, _t, a) in screws:
            items += [["t_screw", mat(x, y)], ["t_nut", mat(x, y, a)]]
        poses[pname] = items
        # 電線は通り道の折れ線だけを渡し、表示する側で管として描く
        wires[pname] = [[[round(c, 3) for c in pt] for pt in line]
                        for (path, n) in A.cable_paths(spec["col"], spec["thumb"]) for line in PT.wire_polylines(path, n)[0]]
        print(pname, hits or "ぶつかりなし", flush=True)

    model = {"assets": assets, "colors": colors, "categories": cats, "poses": poses, "fixed": fixed, "left": ["trackpad", "riser", "cover"], "right": ["lcd", "spacers", "cover_lcd"], "wires": wires, "wire_d": A.WIRE_D,
             "size": [round(A.outline().bounding_box().max.X, 1), round(A.outline().bounding_box().max.Y, 1)], "gap": 40.0}
    data = {"model": model, "report": report, "rigid": rigid, "unverified": A.UNVERIFIED,
            "dims": {"base": list(A.size())}}
    html = template.read_text().replace("__MODEL_DATA__", json.dumps(data, ensure_ascii=False))
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(html)
    print("written", out, round(len(html) / 1e6, 2), "MB")


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]))
