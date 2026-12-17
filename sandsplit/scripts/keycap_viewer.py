#!/usr/bin/env python3
"""キーキャップを sandsplit の配列に並べた 3D ページを作る。

  ../.venv/bin/python scripts/keycap_viewer.py scripts/keycap_viewer.html docs/keycap/artifact/index.html

左手の 12 種類の形を 1 つずつ書き、右手は左右を反転して使う（右手の形は左右の縁を入れ替えた形で、ほかは左右対称なので、
反転した形と同じになる）。プレートは scripts/assembly.py の形（液晶の側）を、位置を見るために置く。
"""
from __future__ import annotations

import base64
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import assembly as A  # noqa: E402
import keycap_parts as C  # noqa: E402
import parts as PT  # noqa: E402
from keycap_profile import CLASSES, key_class  # noqa: E402
from layout import generate, load_params  # noqa: E402

ROW_OF = {"top": "上段", "home": "ホーム", "bottom": "下段", "thumb": "親指"}
FB_NAME = {"normal": "平ら", "tilted": "奥で反り上がる（手前を向く）"}


def b64(a, dtype):
    return base64.b64encode(np.ascontiguousarray(a, dtype=dtype).tobytes()).decode()


def mesh_json(v, t):
    return {"v": b64(v, np.float32), "t": b64(t, np.uint32)}


def main(template: Path, out: Path):
    meshes, classes = {}, {}
    for name, kw in CLASSES.items():
        s = C.Shape(**kw)
        m = C.sculpted(s).to_mesh()
        meshes[name] = mesh_json(np.asarray(m.vert_properties)[:, :3], np.asarray(m.tri_verts))
        fb = kw.get("fb", "normal")
        classes[name] = {"row": ROW_OF[name.split("_")[0]], "height": s.height,
                         "fb": FB_NAME.get(fb, "手前で反り上がる（奥を向く）") if isinstance(fb, str) else "手前で反り上がる（奥を向く）",
                         "rim_l": kw.get("rim_l", 0.0), "rim_r": kw.get("rim_r", 0.0)}
    params = load_params()
    plates, keys, xmax = {}, {}, 0.0
    z_cap = None
    for side in ("left", "right"):
        parts = {p[0]: p for p in A.build_half(side, "lcd")}
        plate = parts["plate"][1]
        vs, ts = plate.tessellate(0.05)
        plates[side] = mesh_json(np.array([(p.X, p.Y, p.Z) for p in vs]), np.array(ts))
        bb = plate.bounding_box()
        z_cap = bb.max.Z + PT.KEYCAP_Z          # キーキャップの下の端（プレートの上面 + 7.0、sandsplit の CAD と同じ）
        if side == "left":
            xmax = bb.max.X
        keys[side] = [{"id": k["id"], "cls": key_class(k), "x": k["x_mm"], "y": -k["y_mm"], "rot": -k["rot_deg"]}
                      for k in generate(params, side)]
    data = {"meshes": meshes, "classes": classes, "plates": plates, "keys": keys, "z_cap": z_cap, "gap": 40.0, "xmax": xmax}
    html = template.read_text().replace("__MODEL_DATA__", json.dumps(data, ensure_ascii=False))
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(html)
    print("written", out, round(len(html) / 1e6, 2), "MB")


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]))
