#!/usr/bin/env python3
"""sandsplit のキーキャップを、分類（keycap_profile.py）ごとに 1 つずつ 3MF に書き、スライスして確かめる。

  ../.venv/bin/python scripts/keycap_export.py            # build/keycaps/shapes/ に左手 12、右手 12 の 3MF と keycaps.json
  ../.venv/bin/python scripts/keycap_export.py --range    # 形の範囲の端（keycap_params.SCULPT_CHECK）も確かめる
  ../.venv/bin/python scripts/keycap_export.py --plate left top home bottom   # 形を 1 枚の板に並べた build/keycaps/plates/L_top-home-bottom.3mf
  ../.venv/bin/python scripts/keycap_export.py --dish-tilt left home   # 前にきれいに刷れた板に合わせ、斜めの部品だけ今の形にした
                                                                       # build/keycaps/plates/L_home_dish-tilt.gcode.3mf（螺旋。スライスし直さずに刷る）
  ../.venv/bin/python scripts/keycap_export.py --tilt-helix left home home [--rim-support]   # 斜めの部品だけを並べた螺旋の版
                                                                       # build/keycaps/plates/L_home-home_tilt-helix.gcode.3mf（スライスし直さずに刷る）
  ../.venv/bin/python scripts/keycap_export.py --upright left home [--support] [--contour]   # 天面を上にして立てた版（--contour で天面を面に沿わせる、--plain で書き換えない 3MF）
                                                                       # build/keycaps/plates/L_home_upright-sup.gcode.3mf（スライスし直さずに刷る）

3MF は Bambu Studio で開いてスライスし、そのまま刷る（G-code は書き換えない）。keycaps.json は、どのキーにどの 3MF を使うか。
検査は、サポートがキートップか外の側面に触れたら NG（keycap_print.tilt_slice）。
"""
from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import keycap_params as P  # noqa: E402
import keycap_parts as C  # noqa: E402
from keycap_print import Pose, dish_tilt_plate, tilt_helix_plate, tilt_slice  # noqa: E402
from keycap_profile import CLASSES, key_class, mirror  # noqa: E402
from layout import generate, load_params  # noqa: E402

OUT = Path(__file__).resolve().parent.parent / "build" / "keycaps"
SHAPES = OUT / "shapes"     # 形ごとの 3MF（左手 12、右手 12）と keycaps.json
PLATES = OUT / "plates"     # 試し刷りの板（並べた版、螺旋の版、立てた版）。.gcode.3mf はスライスし直さずに刷る
# OUT / "reference" には、前にきれいに刷れた板の G-code（physical_ai から写したもの）を置く


def file_name(side: str, cls: str) -> str:
    return f"{side[0].upper()}_{cls}.3mf"


def key_map() -> dict:
    """{"left": {キーの id: 3MF の名前}, "right": {...}}"""
    params = load_params()
    return {side: {k["id"]: file_name(side, key_class(k)) for k in generate(params, side)} for side in ("left", "right")}


def main(check_range=False):
    ok = True
    for side in ("left", "right"):
        for cls, kw in CLASSES.items():
            kw = kw if side == "left" else mirror(kw)
            s = C.Shape(**kw)
            k = C.sculpted(s)
            print(f"{side} {cls} [{s}] 塊 {len(k.decompose())} 個", flush=True)
            ok = len(k.decompose()) == 1 and tilt_slice(Pose(s), file_name(side, cls), SHAPES) and ok
    (SHAPES / "keycaps.json").write_text(json.dumps(key_map(), ensure_ascii=False, indent=1))
    if check_range:
        with tempfile.TemporaryDirectory() as d:
            for i, kw in enumerate(P.SCULPT_CHECK):
                s = C.Shape(**kw)
                ok = tilt_slice(Pose(s), f"range_{i:02d}.3mf", Path(d)) and ok
    print("すべて OK" if ok else "NG がある")
    return ok


def plate(side: str, classes: list[str]) -> bool:
    """形を 1 枚の板に並べた 3MF（1 層の時間が並べた数だけ延び、刷った所が冷えてから次の層が載る）。"""
    kws = [CLASSES[c] if side == "left" else mirror(CLASSES[c]) for c in classes]
    return tilt_slice([Pose(C.Shape(**kw)) for kw in kws], f"{side[0].upper()}_{'-'.join(classes)}.3mf", PLATES,
                      labels=[f"{side[0].upper()}_{c}" for c in classes])


if __name__ == "__main__":
    if "--tilt-helix" in sys.argv:
        i = sys.argv.index("--tilt-helix")
        side, classes = sys.argv[i + 1], sys.argv[i + 2:]
        s0 = side[0].upper()
        rim = "--rim-support" in sys.argv          # 下の縁にサポートを強制する
        classes = [c for c in classes if not c.startswith("--")]
        kws = [CLASSES[c] if side == "left" else mirror(CLASSES[c]) for c in classes]
        labels = [f"{s0}_{c}_{k + 1}" if classes.count(c) > 1 else f"{s0}_{c}" for k, c in enumerate(classes)]
        sys.exit(0 if tilt_helix_plate([Pose(C.Shape(**kw)) for kw in kws],
                                       f"{s0}_{'-'.join(classes)}_tilt-helix{'-rim' if rim else ''}.gcode.3mf", PLATES,
                                       labels=labels, rim_support=rim) else 1)
    if "--upright" in sys.argv:
        from keycap_print import upright_plate
        i = sys.argv.index("--upright")
        side, classes = sys.argv[i + 1], [c for c in sys.argv[i + 2:] if not c.startswith("--")]
        kws = [CLASSES[c] if side == "left" else mirror(CLASSES[c]) for c in classes]
        s0 = side[0].upper()
        labels = [f"{s0}_{c}_{k + 1}" if classes.count(c) > 1 else f"{s0}_{c}" for k, c in enumerate(classes)]
        sup = "--support" in sys.argv
        con = "--contour" in sys.argv            # 天面を面に沿わせる版（既定は沿わせない）
        plain = "--plain" in sys.argv            # G-code を書き換えない、普通にスライスする 3MF
        fine = "--fine" in sys.argv              # 設定だけで積層痕を減らす（keycap_print.UPRIGHT_FINE）
        pad = "--no-pad" not in sys.argv         # レベリングの範囲を広げる四角を置く（--no-pad で外す）
        opt = f"{'-fine' if fine else ''}{'' if pad else '-nopad'}"
        tail = f"-plain{opt}.3mf" if plain else f"{'-contour' if con else ''}{opt}.gcode.3mf"
        sys.exit(0 if upright_plate(kws, f"{s0}_{'-'.join(classes)}_upright{'-sup' if sup else ''}{tail}",
                                    PLATES, labels=labels, support=sup, contour=con, plain=plain, fine=fine, pad=pad) else 1)
    if "--dish-tilt" in sys.argv:
        i = sys.argv.index("--dish-tilt")
        side, cls = sys.argv[i + 1], sys.argv[i + 2]
        kw = CLASSES[cls] if side == "left" else mirror(CLASSES[cls])
        sys.exit(0 if dish_tilt_plate(Pose(C.Shape(**kw)), f"{side[0].upper()}_{cls}_dish-tilt.gcode.3mf", PLATES) else 1)
    if "--plate" in sys.argv:
        i = sys.argv.index("--plate")
        sys.exit(0 if plate(sys.argv[i + 1], sys.argv[i + 2:]) else 1)
    sys.exit(0 if main("--range" in sys.argv) else 1)
