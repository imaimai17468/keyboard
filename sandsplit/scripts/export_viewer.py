#!/usr/bin/env python3
"""大きさの比較の表と、3D 表示のページを作る。

  ../.venv/bin/python scripts/export_viewer.py                      → 大きさの比較の表を出す
  ../.venv/bin/python scripts/export_viewer.py scripts/viewer.html docs/artifact/index.html   → ページも作る

部品は片手ごと・種類ごとに 1 つの STL にまとめる。モジュール、枠、プレート（押さえの縁の形が違う）は、液晶とトラックパッドの両方を入れ、ページで切り替える。
Corne と Toucan の値は docs/research.md。
"""
from __future__ import annotations

import base64
import json
import sys
import tempfile
from pathlib import Path

from build123d import Compound, export_stl

sys.path.insert(0, str(Path(__file__).resolve().parent))
import assembly as A  # noqa: E402
import parts as P  # noqa: E402
from layout import generate, load_params  # noqa: E402
from outline import outline  # noqa: E402
from stackup import zlevels  # noqa: E402
from keycap_profile import HOME_H  # noqa: E402

CORNE = {"w": 116.11, "d": 94.30, "plate": 10.7}     # v4 の 3x5 プレート、v3 の MX サンドイッチ型（research.md）
TOUCAN = {"w_lcd": 142, "w_pad": 161, "d": 93, "cap": 17}

LABELS = {"bottom": "底板", "pcb": "基板", "plate": "プレート", "frame": "モジュールの枠", "switch": "スイッチ", "stem": "スイッチ", "socket": "ソケット",
          "keycap": "キーキャップ", "spacer": "スペーサー", "screw": "ネジ", "module": "モジュール", "xiao": "マイコン", "battery": "電池",
          "foot": "ゴム足"}


def size_table() -> list[dict]:
    keys = generate(load_params(), "left")
    ol = outline(keys, "left")
    xs, ys = [p[0] for p in ol], [p[1] for p in ol]
    z = zlevels(battery_t=P.BAT_T, lcd_t=P.LCD_T)
    cap = P.KEYCAP_Z + HOME_H        # ホームのキーキャップの天面の中心（scripts/keycap_profile.py）
    return [
        {"name": "sandsplit", "w_mm": round(max(xs) - min(xs), 1), "d_mm": round(max(ys) - min(ys), 1),
         "h_plate_mm": round(z["plate1"], 2), "h_cap_mm": round(z["plate1"] + cap, 2)},
        {"name": "Corne 3x5 MX", "w_mm": CORNE["w"], "d_mm": CORNE["d"], "h_plate_mm": CORNE["plate"], "h_cap_mm": round(CORNE["plate"] + cap, 2)},
        {"name": "Toucan 液晶側", "w_mm": TOUCAN["w_lcd"], "d_mm": None, "h_plate_mm": None, "h_cap_mm": TOUCAN["cap"]},
        {"name": "Toucan パッド側", "w_mm": TOUCAN["w_pad"], "d_mm": TOUCAN["d"], "h_plate_mm": None, "h_cap_mm": TOUCAN["cap"]},
    ]


def stl_b64(shapes) -> str:
    with tempfile.NamedTemporaryFile(suffix=".stl") as f:
        export_stl(Compound(shapes), f.name, tolerance=0.08, angular_tolerance=0.5)
        return base64.b64encode(Path(f.name).read_bytes()).decode()


def main(template: Path, out: Path):
    assets, colors, cats = {}, {}, {}
    clear = set()                    # 透明の PETG の部品（ページで半透明にする）
    report = {}
    xmax = 0.0
    for side in ("left", "right"):
        for module in ("lcd", "pad"):
            parts = A.build_half(side, module)
            report[f"{side}:{module}"] = A.collisions(parts)
            print(side, module, report[f"{side}:{module}"] or "ぶつかりなし", flush=True)
            groups: dict[str, list] = {}
            for name, shape, color, cat in parts:
                key = f"{side}:{cat}_{module}" if cat in ("plate", "frame", "module") else f"{side}:{cat}"
                if module == "pad" and cat not in ("plate", "frame", "module"):
                    continue
                groups.setdefault(key, []).append(shape)
                colors[key], cats[key] = color, LABELS[cat]
                if cat in A.CLEAR:
                    clear.add(key)
            for key, shapes in groups.items():
                if key != f"{side}:keycap":       # キーキャップは下の keycaps で、形の種類ごとに 1 つ渡して並べる
                    assets[key] = stl_b64(shapes)
            if side == "left":
                xmax = max(xmax, max(s.bounding_box().max.X for _n, s, _c, _k in parts))
    # キーキャップ: 左手の 12 種類の形（右手はページで左右反転する）と、キーごとの位置（scripts/keycap_place.py と同じ置き方）
    import numpy as np
    import keycap_parts as KC
    from keycap_profile import CLASSES, key_class
    enc = lambda a, t: base64.b64encode(np.ascontiguousarray(a, dtype=t).tobytes()).decode()  # noqa: E731
    kc_mesh = {}
    for cls, kw in CLASSES.items():
        me = KC.sculpted(KC.Shape(**kw)).to_mesh()
        kc_mesh[cls] = {"v": enc(np.asarray(me.vert_properties)[:, :3], np.float32), "t": enc(np.asarray(me.tri_verts), np.uint32)}
    kc_inst = {side: [{"cls": key_class(k), "x": k["x_mm"], "y": -k["y_mm"], "rot": -k["rot_deg"]} for k in generate(load_params(), side)]
               for side in ("left", "right")}
    kc_z = zlevels(battery_t=P.BAT_T, lcd_t=P.LCD_T)["plate1"] + P.KEYCAP_Z
    colors["keycap"] = A.COLORS["keycap"]
    thick = A.collisions(A.build_half("left", "lcd", lcd_t=5.0))
    data = {"assets": assets, "colors": colors, "categories": cats, "report": report, "thick_lcd": thick, "clear": sorted(clear), "keycap_clear": "keycap" in A.CLEAR,
            "sizes": size_table(), "keycaps": {"mesh": kc_mesh, "inst": kc_inst, "z": kc_z}, "gap": 40.0, "xmax": xmax, "order": list(dict.fromkeys(LABELS.values())),
            "unverified": [
                "スイッチ: TTC Frozen Silent V2（遊舎工房 https://shop.yushakobo.jp/products/10483 、35 個 3,465 円、1 個 149 円。片手 18 個 × 2 = 36 個）。Cherry MX 互換、3 ピン、サイレントリニア、39 gf、押し込み 3.5 mm。ハウジングの寸法は店に無いので Cherry MX と同じとして描いた。軸の色も店に無い",
                "液晶（タッチ版）の厚さ: 資料に無い。仮に 4.6 mm（タッチ無し版の液晶と基板）。5.0 mm まで収まる",
                "液晶の消費電流: タッチ版は資料に無い。タッチ無し版の最大 40 mA で電池を見積もった",
                "ホットスワップソケットの厚さ 1.8 mm と外形: 一般的な値",
                "電池: 遊舎工房にも秋月にも無いので例外。仮に 403040（4.0 × 30 × 40 mm）",
                "XIAO の部品と USB-C の高さ: 一般的な値",
                "TPS43 の裏の部品の位置: 仮の値。TPS43 は生産終了とドライバの資料にある",
            ]}
    html = template.read_text().replace("__MODEL_DATA__", json.dumps(data, ensure_ascii=False))
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(html)
    print("written", out, round(len(html) / 1e6, 2), "MB")


if __name__ == "__main__":
    if len(sys.argv) == 3:
        main(Path(sys.argv[1]), Path(sys.argv[2]))
    else:
        for r in size_table():
            print(r)
