"""透明 PETG で刷るカバー・底板・角の試し片の Bambu Studio 用 3MF を作る（P2S、0.4 mm ノズル）。

出力は ulpsplit/build/case/ulpsplit-{coupon,coupon-cover,cover-left,cover-right,plate-left,plate-right,covers,plates}-clear.3mf。
カバーは天面を台に付ける向きに X 軸まわりで 180° 回して置く。
透明度を上げる設定（2026-12-20）:
  - 中を 100% の充填にし、線の向きを全層そろえる（alignedrectilinear）。すき間と向きの違う線の境目が光を散らすため
  - 速度を落とし（外壁 40 mm/s、ほか 60 mm/s 以下）、ノズルを 250 °C、ファンを最大 20% にして、線どうしをよく溶け合わせる
  - 糸引きを減らすため、引き戻しを 0.8 mm にし、壁をまたぐ移動を避ける（2026-12-20）
  - 流量比を 1.0（元の 0.95 から上げる）にして、線の間のすき間を埋める
元の設定は Bambu Studio の「0.20mm Standard @BBL P2S」と「Bambu PETG Translucent @BBL P2S 0.4 nozzle」。
底板（2026-12-24）: 重ねる磁石を底板に埋め込むので、層を 0.1 mm にして（磁石の部屋の上の端 1.7 mm とふた 0.2 mm を層の境にそろえる）、
部屋の上の端で印刷を止める（Bambu Studio の「一時停止」を 3MF に入れる）。止まったら磁石を入れ（左は N、右は S を下）、再開する。
"""
import json
import re
import shutil
import sys
import zipfile
import struct
import subprocess
import tempfile
from glob import glob
from pathlib import Path

BAMBU = "/Applications/BambuStudio.app/Contents/MacOS/BambuStudio"
SYSTEM = Path.home() / "Library/Application Support/BambuStudio/system/BBL"
CASE = Path(__file__).resolve().parent.parent / "build/case"
sys.path.insert(0, str(Path(__file__).resolve().parent))

_index = {}
for kind in ("machine", "process", "filament"):
    for f in glob(f"{SYSTEM}/{kind}/**/*.json", recursive=True):
        try:
            d = json.load(open(f))
        except (json.JSONDecodeError, UnicodeDecodeError):
            continue
        if "name" in d:
            _index[(kind, d["name"])] = d


def resolve(kind, name):
    """継承（inherits と include）をたどって 1 つの設定にまとめる。CLI は継承を解決しないため。"""
    d = _index[(kind, name)]
    out = {}
    if "inherits" in d:
        out.update(resolve(kind, d["inherits"]))
    for inc in d.get("include", []):
        out.update(resolve(kind, inc))
    out.update({k: v for k, v in d.items() if k not in ("inherits", "include")})
    out["from"] = "system"
    return out


def three(v):
    return [str(v)] * 3  # 押し出し機の種類ごとの 3 つの値


def flip_x180(src, dst):
    data = Path(src).read_bytes()
    n = struct.unpack("<I", data[80:84])[0]
    out = bytearray(data[:84])
    for i in range(n):
        o = 84 + i * 50
        v = list(struct.unpack("<12f", data[o:o + 48]))  # 法線と 3 頂点
        for j in range(0, 12, 3):
            v[j + 1], v[j + 2] = -v[j + 1], -v[j + 2]
        out += struct.pack("<12f", *v) + data[o + 48:o + 50]
    Path(dst).write_bytes(out)


PAUSE_XML = """<?xml version="1.0" encoding="utf-8"?>
<custom_gcodes_per_layer>
<plate>
<plate_info id="1"/>
<layer top_z="{z}" type="1" extruder="1" color="" extra="" gcode="M400 U1"/>
<mode value="SingleExtruder"/>
</plate>
</custom_gcodes_per_layer>
"""


def add_pause(src, dst, z):
    """3MF に「この高さの層の前で一時停止」を書き込む（Bambu Studio の Metadata/custom_gcode_per_layer.xml）。"""
    with zipfile.ZipFile(src) as zin, zipfile.ZipFile(dst, "w", zipfile.ZIP_DEFLATED) as zout:
        for item in zin.infolist():
            if item.filename != "Metadata/custom_gcode_per_layer.xml":
                zout.writestr(item, zin.read(item.filename))
        zout.writestr("Metadata/custom_gcode_per_layer.xml", PAUSE_XML.format(z=z))


def check_pause(path, z):
    """切った G-code に一時停止（M400 U1）が 1 回だけあり、部屋の上の端の次の層を刷る前に止まるか確かめる。"""
    g = zipfile.ZipFile(path).read("Metadata/plate_1.gcode").decode()
    pos = [m.start() for m in re.finditer(r"^M400 U1", g, re.M)]
    assert len(pos) == 1, f"{path.name}: 一時停止が {len(pos)} 回"
    zs = re.findall(r"^; Z_HEIGHT: ([\d.]+)", g[:pos[0]], re.M)
    assert zs and abs(float(zs[-1]) - z) < 1e-6, f"{path.name}: 止まった所の層 {zs[-1:]}"  # この層を刷る前に止まる


def main():
    tmp = Path(tempfile.mkdtemp(prefix="ulpsplit-3mf-"))
    machine = resolve("machine", "Bambu Lab P2S 0.4 nozzle")
    process = resolve("process", "0.20mm Standard @BBL P2S")
    process.update({
        "name": "0.20mm Clear PETG @ulpsplit", "print_settings_id": "0.20mm Clear PETG @ulpsplit",
        # テクスチャーの台。2026-12-22 にスムーズ PEI でも刷ったが、少し透けるものの質感が安っぽいと使う人が判断し、
        # テクスチャーの台に戻した（天面は台のでこぼこが写ってすりガラスのようになる）
        "curr_bed_type": "Textured PEI Plate",
        "sparse_infill_density": "100%", "sparse_infill_pattern": "alignedrectilinear",
        "top_surface_pattern": "monotonicline", "bottom_surface_pattern": "monotonicline",
        "outer_wall_speed": three(40), "inner_wall_speed": three(60), "sparse_infill_speed": three(60),
        "internal_solid_infill_speed": three(60), "top_surface_speed": three(40), "gap_infill_speed": three(40),
        "initial_layer_speed": three(30), "initial_layer_infill_speed": three(40),
        "enable_support": "0",
        "reduce_crossing_wall": "1",  # 壁をまたぐ移動を避け、縁のまわりの糸引きを減らす（2026-12-20、試し片で USB-C の横に糸が出た）
    })
    filament = resolve("filament", "Bambu PETG Translucent @BBL P2S 0.4 nozzle")
    filament.update({
        "name": "Clear PETG @ulpsplit", "filament_settings_id": ["Clear PETG @ulpsplit"],
        "nozzle_temperature": three(250), "nozzle_temperature_initial_layer": three(250),  # 255 では糸を引いた（2026-12-20）
        "fan_min_speed": ["10"], "fan_max_speed": ["20"], "filament_flow_ratio": three(1.0),
        "filament_retraction_length": three(0.8),  # 元の 0.3 mm では糸を引いた（2026-12-20）
        "filament_colour": ["#DDE6EA"],
    })
    fine = dict(process, layer_height="0.1", name="0.10mm Clear PETG plate @ulpsplit",
                print_settings_id="0.10mm Clear PETG plate @ulpsplit")
    for name, d in (("machine", machine), ("process", process), ("process_fine", fine), ("filament", filament)):
        json.dump(d, open(tmp / f"{name}.json", "w"))
    from gen_case import stack_magnet_pause_z
    from parts import load_parts
    pause_z = stack_magnet_pause_z(load_parts(CASE.parent.parent / "data/parts.json"))
    layer_after_pause = round(pause_z + 0.1, 3)  # この層を刷る前に止める（部屋の上の端までの層は刷り終わっている）
    for s in ("case_left_coupon", "case_left", "case_right"):
        flip_x180(CASE / f"{s}.stl", tmp / f"{s}_flipped.stl")
    jobs = {
        "coupon": [tmp / "case_left_coupon_flipped.stl", CASE / "plate_left_coupon.stl"],
        "coupon-cover": [tmp / "case_left_coupon_flipped.stl"],  # カバーの角だけ（2026-12-20）
        **{f"cover-{side}": [tmp / f"case_{side}_flipped.stl"] for side in ("left", "right")},
        **{f"plate-{side}": [CASE / f"plate_{side}.stl"] for side in ("left", "right")},
        "covers": [tmp / f"case_{side}_flipped.stl" for side in ("left", "right")],  # 左右を 1 枚の台で（2026-12-22）
        "plates": [CASE / f"plate_{side}.stl" for side in ("left", "right")],
    }  # 片方ずつ刷れるよう、左右を別のファイルにもする
    def run(args):
        subprocess.run([BAMBU, "--debug", "1", "--outputdir", str(CASE), "--load-filaments", f"{tmp}/filament.json",
                        *args], capture_output=True)
        result = json.load(open(CASE / "result.json"))
        if result["return_code"] != 0:
            raise SystemExit(f"{args[-1]}: {result['error_string']}")
        return result["error_string"]

    for job, models in jobs.items():
        name = f"ulpsplit-{job}-clear.3mf"
        plate = any("plate_" in m.name for m in models)
        proc = "process_fine" if plate else "process"
        settings = ["--load-settings", f"{tmp}/machine.json;{tmp}/{proc}.json"]
        if not plate:
            print(name, run([*settings, "--arrange", "1", "--orient", "0", "--slice", "0", "--export-3mf", name,
                             *map(str, models)]))
            continue
        # 底板: 並べただけの 3MF に一時停止を書き込み、それを読み直して切る
        raw = f"raw-{name}"
        run([*settings, "--arrange", "1", "--orient", "0", "--export-3mf", raw, *map(str, models)])
        add_pause(CASE / raw, tmp / raw, layer_after_pause)
        (CASE / raw).unlink()
        print(name, run([*settings, "--slice", "0", "--export-3mf", name, str(tmp / raw)]),
              f"（{pause_z:.1f} mm まで刷って止まる）")
        check_pause(CASE / name, layer_after_pause)
    for left in ("result.json", "plate_1.gcode"):  # CLI が出力先に残す途中のファイル
        (CASE / left).unlink(missing_ok=True)
    shutil.rmtree(tmp)


if __name__ == "__main__":
    main()
