#!/usr/bin/env python3
"""3D 表示のページを作る。部品は 1 回だけ STL にし、置き方（pose）ごとに位置（4×4 の行列）を渡す。

  .venv/bin/python adjsplit/scripts/export_viewer.py adjsplit/scripts/viewer.html adjsplit/docs/artifact/index.html

ぶつかりの結果は assembly.check_pose で、置き方ごとに測ったものを載せる。
"""
from __future__ import annotations

import base64
import json
import math
import sys
import tempfile
from pathlib import Path

from build123d import Pos, export_stl

sys.path.insert(0, str(Path(__file__).resolve().parent))
import assembly as A  # noqa: E402


def stl_b64(shape) -> str:
    with tempfile.NamedTemporaryFile(suffix=".stl") as f:
        export_stl(shape, f.name, tolerance=0.05, angular_tolerance=0.3)
        return base64.b64encode(Path(f.name).read_bytes()).decode()


def mat(x=0.0, y=0.0, ang=0.0):
    a = math.radians(ang)
    c, s = math.cos(a), math.sin(a)
    return [c, -s, 0, x, s, c, 0, y, 0, 0, 1, 0, 0, 0, 0, 1]


def main(template: Path, out: Path):
    assets, colors, cats = {}, {}, {}

    def add(name, shape, color, cat):
        assets[name] = stl_b64(shape)
        colors[name] = color
        cats[name] = cat

    # 動かない部品（底板の側）。左右で同じ。モジュールは左にトラックパッド、右に液晶
    for p in A.base_unit("pad").parts:
        add(p.name, p.shape, p.color, p.category)
    lcd = [p for p in A.base_unit("lcd").parts if p.name == "lcd"][0]
    add("lcd", lcd.shape, lcd.color, lcd.category)
    # 列（どの列も同じ形。中心が原点）
    sw = caps = None
    for r in (-1, 0, 1):
        s, c = Pos(0, r * A.P, 0) * A.mx_switch(), Pos(0, r * A.P, 0) * A.keycap()
        sw = s if sw is None else sw + s
        caps = c if caps is None else caps + c
    add("col_sled", A.column_sled(), (0.62, 0.70, 0.80), "列・親指の台")
    add("col_pcb", A.column_pcb(), (0.15, 0.45, 0.30), "基板")
    add("col_switches", sw, (0.30, 0.30, 0.32), "スイッチ")
    add("col_caps", caps, (0.95, 0.95, 0.93), "キーキャップ")
    add("col_conn", A.column_connector() + A.column_plug(), (0.95, 0.95, 0.90), "ケーブル")
    # 親指（中心が原点）
    sw = caps = None
    for k in range(A.T_KEYS):
        s, c = Pos((k - 1) * A.P, 0, 0) * A.mx_switch(), Pos((k - 1) * A.P, 0, 0) * A.keycap()
        sw = s if sw is None else sw + s
        caps = c if caps is None else caps + c
    add("thumb_sled", A.thumb_sled(), (0.62, 0.70, 0.80), "列・親指の台")
    add("thumb_pcb", A.thumb_pcb(), (0.15, 0.45, 0.30), "基板")
    add("thumb_switches", sw, (0.30, 0.30, 0.32), "スイッチ")
    add("thumb_caps", caps, (0.95, 0.95, 0.93), "キーキャップ")
    add("thumb_conn", A.thumb_connector() + A.thumb_plug(), (0.95, 0.95, 0.90), "ケーブル")
    # 親指のネジとナット（1 個分）
    _u, fix, _s = A.thumb_unit(0, 0, 0)
    one = Pos(-(A.THUMB_X + A.T_SLOT_X), -A.THUMB_Y, 0)   # 右のネジを原点へ
    add("t_screw", one * fix.parts[0].shape & A.box(-5, 5, -5, 5, -1, 20), (0.85, 0.40, 0.20), "ネジ")
    add("t_nut", one * fix.parts[1].shape & A.box(-5, 5, -5, 5, -1, 20), (0.70, 0.70, 0.72), "ネジ")

    poses, report = {}, {}
    for i, (pname, spec) in enumerate(A.POSES.items()):
        _units, hits = A.check_pose(pname, spec, "pad")
        report[pname] = hits
        items = []
        for c in range(5):
            m = mat(A.COL_X[c], A.col_y(c) + spec["col"][c])
            for part in ("col_sled", "col_pcb", "col_switches", "col_caps", "col_conn"):
                items.append([part, m])
        (cx, cy, ang), screws = A.thumb_pose(*spec["thumb"])
        m = mat(cx, cy, ang)
        for part in ("thumb_sled", "thumb_pcb", "thumb_switches", "thumb_caps", "thumb_conn"):
            items.append([part, m])
        for (x, y, _t) in screws:
            items.append(["t_screw", mat(x, y)])
            items.append(["t_nut", mat(x, y)])
        cab = A.cables(spec["col"], spec["thumb"]).parts[0]
        name = f"cables_{i}"
        add(name, cab.shape, cab.color, cab.category)
        items.append([name, None])
        poses[pname] = items
        print(pname, hits or "ぶつかりなし", flush=True)

    model = {"assets": assets, "colors": colors, "categories": cats, "poses": poses,
             "fixed": [p.name for p in A.base_unit("pad").parts if p.name != "trackpad"],
             "size": [A.BASE_W, A.BASE_H], "gap": 40.0}
    data = {"model": model, "report": report, "unverified": A.UNVERIFIED,
            "dims": {"base": [A.BASE_W, round(A.BASE_H, 1)]}}
    html = template.read_text().replace("__MODEL_DATA__", json.dumps(data, ensure_ascii=False))
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(html)
    print("written", out, round(len(html) / 1e6, 2), "MB")


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]))
