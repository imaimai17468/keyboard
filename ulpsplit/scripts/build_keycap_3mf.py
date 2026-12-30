#!/usr/bin/env python3
"""キーキャップの STL を、透明 PETG の印刷設定が入った Bambu Studio の 3MF にする（P2S、0.4 mm ノズル）。

形だけの 3MF を開くと、Bambu Studio で最後に選んだ設定（PLA、0.2 mm など）で刷られてしまうため（2026-12-30）。
設定: 積層 0.1 mm（1 層目 0.2 mm）、充填 100% で線の向きを全層そろえる、壁 60・中 100 mm/s、Bambu PETG Translucent（245 °C、1 層目 250 °C）。

usage: .venv/bin/python ulpsplit/scripts/build_keycap_3mf.py OUT.3mf STL...
"""
import json
import re
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

from build_3mf import BAMBU, resolve, three

LAYER, FIRST_LAYER, FIRST_SPEED = 0.1, 0.2, 20
# 全部 25 mm/s では樹脂の流れが平均 0.88 mm³/s しかなく、40 個版の 26%（刷り始めて約 50 分）で押し出しモーターが過負荷で止まり、
# フィラメントが太く膨らんでアンロードもできなくなった（2026-12-30）。同じプリンターで扉もふたも閉めて 2 時間刷れたトップケースは
# 3.2 mm³/s。扉とふたを閉めたまま刷れるよう（使う人の条件）、寸法に効く壁は 60、ほかは 100 mm/s に上げる
WALL_SPEED, FILL_SPEED = 60, 100


def main() -> None:
    out, stls = Path(sys.argv[1]).resolve(), [str(Path(s).resolve()) for s in sys.argv[2:]]
    machine = resolve("machine", "Bambu Lab P2S 0.4 nozzle")
    process = resolve("process", "0.08mm High Quality @BBL P2S")
    process.update({
        "name": "0.10mm Clear keycap @ulpsplit", "print_settings_id": "0.10mm Clear keycap @ulpsplit",
        "layer_height": str(LAYER), "initial_layer_print_height": str(FIRST_LAYER), "curr_bed_type": "Textured PEI Plate",
        "sparse_infill_density": "100%", "sparse_infill_pattern": "alignedrectilinear", "enable_support": "0",
        # 40 個を一度に刷ったら、はじめの方でまとめて剥がれ、樹脂がノズルに詰まった（2026-12-30）。刷り終えた物の上を
        # ノズルが横切ると端を引っかけるので避け、台の 1 層目を 80 °C にし、12 個ずつに分けて刷る
        "reduce_crossing_wall": "1",
        **{k: three(WALL_SPEED) for k in ("outer_wall_speed", "inner_wall_speed")},
        **{k: three(FILL_SPEED) for k in ("sparse_infill_speed", "internal_solid_infill_speed", "top_surface_speed", "gap_infill_speed")},
        "initial_layer_speed": three(FIRST_SPEED), "initial_layer_infill_speed": three(FIRST_SPEED),
    })
    filament = resolve("filament", "Bambu PETG Translucent @BBL P2S 0.4 nozzle")
    filament.update({"name": "Clear PETG keycap @ulpsplit", "filament_settings_id": ["Clear PETG keycap @ulpsplit"],
                     "textured_plate_temp_initial_layer": ["80"], "textured_plate_temp": ["70"], "filament_colour": ["#DDE6EA"]})
    with tempfile.TemporaryDirectory(prefix="ulpsplit-keycap-3mf-") as d:
        for name, data in (("machine", machine), ("process", process), ("filament", filament)):
            (Path(d) / f"{name}.json").write_text(json.dumps(data))
        subprocess.run([BAMBU, "--debug", "1", "--outputdir", d, "--load-settings", f"{d}/machine.json;{d}/process.json",
                        "--load-filaments", f"{d}/filament.json", "--arrange", "1", "--orient", "0", "--ensure-on-bed",
                        "--slice", "0", "--export-3mf", out.name, *stls], capture_output=True, timeout=55)
        result = json.loads((Path(d) / "result.json").read_text())
        if result["return_code"] != 0:
            raise SystemExit(result["error_string"])
        out.write_bytes((Path(d) / out.name).read_bytes())
    # 入れた設定が、書き出した 3MF と切った G-code に残っているか確かめる
    z = zipfile.ZipFile(out)
    s = json.loads(z.read("Metadata/project_settings.config"))
    g = z.read("Metadata/plate_1.gcode").decode()
    assert s["filament_type"][0] == "PETG" and float(s["layer_height"]) == LAYER, (s["filament_type"], s["layer_height"])
    zs = sorted({float(v) for v in re.findall(r"^; Z_HEIGHT: ([\d.]+)", g, re.M)})
    assert zs[0] == FIRST_LAYER and all(abs(b - a - LAYER) < 1e-6 for a, b in zip(zs, zs[1:])), zs
    n = len(set(re.findall(r"start printing object, unique label id: (\d+)", g)))
    assert n == (len(stls) if len(stls) > 1 else 0), n  # 1 つだけのときは番号が付かない
    t = re.search(r"model printing time: ([^;]+)", g)[1]
    print(f"{out.name}: {len(stls)} ファイル、{s['filament_type'][0]}、ノズル {s['nozzle_temperature_initial_layer'][0]}/{s['nozzle_temperature'][0]} °C、"
          f"積層 {LAYER} mm、{s['curr_bed_type']}、{t}")


if __name__ == "__main__":
    main()
