#!/usr/bin/env python3
"""試し片の STL を、印刷設定の入った Bambu Studio の 3MF にする（P2S、0.4 mm ノズル、透明 PETG）。

設定は ulpsplit のトップケース（約 2 時間を詰まらずに刷れた）と同じ。サポートもふちも付けない。

usage: .venv/bin/python tentcase/scripts/build_3mf.py
"""
import json
import re
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT.parent / "ulpsplit/scripts"))
from build_3mf import BAMBU, resolve, three  # noqa: E402
from trial import NAME  # noqa: E402


def main():
    out = ROOT / f"build/{NAME}.3mf"
    machine = resolve("machine", "Bambu Lab P2S 0.4 nozzle")
    process = resolve("process", "0.20mm Standard @BBL P2S")
    process.update({
        "name": "0.20mm Tent trial", "print_settings_id": "0.20mm Tent trial", "curr_bed_type": "Textured PEI Plate",
        "sparse_infill_density": "100%", "sparse_infill_pattern": "alignedrectilinear",
        "outer_wall_speed": three(40), "inner_wall_speed": three(60), "sparse_infill_speed": three(60),
        "internal_solid_infill_speed": three(60), "top_surface_speed": three(40), "gap_infill_speed": three(40),
        "initial_layer_speed": three(30), "initial_layer_infill_speed": three(40),
        "enable_support": "0", "brim_type": "no_brim", "reduce_crossing_wall": "1",
    })
    filament = resolve("filament", "Bambu PETG Translucent @BBL P2S 0.4 nozzle")
    filament.update({
        "name": "Clear PETG tent trial", "filament_settings_id": ["Clear PETG tent trial"],
        "nozzle_temperature": three(250), "nozzle_temperature_initial_layer": three(250),
        "fan_min_speed": ["10"], "fan_max_speed": ["20"], "filament_flow_ratio": three(1.0),
        "filament_retraction_length": three(0.5), "filament_retraction_minimum_travel": three(2), "filament_colour": ["#DDE6EA"],
    })
    with tempfile.TemporaryDirectory(prefix="tentcase-3mf-") as d:
        for name, data in (("machine", machine), ("process", process), ("filament", filament)):
            (Path(d) / f"{name}.json").write_text(json.dumps(data))
        subprocess.run([BAMBU, "--debug", "1", "--outputdir", d, "--load-settings", f"{d}/machine.json;{d}/process.json",
                        "--load-filaments", f"{d}/filament.json", "--arrange", "1", "--orient", "0", "--ensure-on-bed",
                        "--slice", "0", "--export-3mf", out.name, str(ROOT / f"build/{NAME}.stl")], capture_output=True, timeout=100)
        result = json.loads((Path(d) / "result.json").read_text())
        if result["return_code"] != 0:
            raise SystemExit(result["error_string"])
        out.write_bytes((Path(d) / out.name).read_bytes())
    check(out)


def check(out):
    """切った G-code で、層の境・サポートの有無・層ごとの樹脂の流れを見る。"""
    z = zipfile.ZipFile(out)
    s = json.loads(z.read("Metadata/project_settings.config"))
    g = z.read("Metadata/plate_1.gcode").decode()
    assert s["filament_type"][0] == "PETG" and s["enable_support"] == "0" and "; FEATURE: Support" not in g and "; FEATURE: Brim" not in g
    zs = sorted({round(float(v), 3) for v in re.findall(r"^; Z_HEIGHT: ([\d.]+)", g, re.M)})
    assert {2.0, 4.2, 5.2, 6.2, 9.6, 11.6} <= set(zs), zs      # 底、溝の底、歯の先、横棒の下、天井の下の面、上の端
    flows, x, y, f, vol, t = {}, 0.0, 0.0, 1.0, 0.0, 0.0
    layer = None
    for line in g[g.index("; Z_HEIGHT:"):].splitlines():
        if line.startswith("; Z_HEIGHT:"):
            layer = float(line.split(":")[1]); flows.setdefault(layer, [0.0, 0.0]); continue
        m = re.match(r"G([0123])\s(.*)", line)
        if not m:
            continue
        v = dict(re.findall(r"([XYEFIJ])(-?[\d.]+)", m[2]))
        f = float(v.get("F", f)); nx, ny = float(v.get("X", x)), float(v.get("Y", y)); e = float(v.get("E", 0))
        if e > 0 and (nx, ny) != (x, y):
            flows[layer][0] += e * 2.405; flows[layer][1] += ((nx - x) ** 2 + (ny - y) ** 2) ** 0.5 / (f / 60)
        x, y = nx, ny
    low = {k: round(a / b, 1) for k, (a, b) in flows.items() if b}
    print("流れ mm3/s:", low)
    print("警告:", re.findall(r'<warning[^>]*msg="([^"]+)"', z.read("Metadata/slice_info.config").decode()))
    print(out.name, re.search(r"model printing time: ([^;]+)", g)[1], re.search(r"total filament weight \[g\] : ([\d.]+)", g)[1], "g")


if __name__ == "__main__":
    main()
