#!/usr/bin/env python3
"""キーキャップの STL を、透明 PETG の印刷設定が入った Bambu Studio の 3MF にする（P2S、0.4 mm ノズル）。

形だけの 3MF を開くと、Bambu Studio で最後に選んだ設定（PLA、0.2 mm など）で刷られてしまうため（2026-12-30）。
設定: 積層 0.1 mm（1 層目 0.2 mm）、充填 100% で線の向きを全層そろえる、壁 60・中 100 mm/s、Bambu PETG Translucent（245 °C、1 層目 250 °C）。

usage: .venv/bin/python ulpsplit/scripts/build_keycap_3mf.py [--cool] [--case [--even | --basic white|black] | --m2 | --thick] OUT.3mf STL...
"""
import json
import re
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

from build_3mf import BAMBU, _min_z, resolve, three

LAYER, FIRST_LAYER, FIRST_SPEED = 0.1, 0.2, 20
# 全部 25 mm/s では樹脂の流れが平均 0.88 mm³/s しかなく、40 個版の 26%（刷り始めて約 50 分）で押し出しモーターが過負荷で止まり、
# フィラメントが太く膨らんでアンロードもできなくなった（2026-12-30）。同じプリンターで扉もふたも閉めて 2 時間刷れたトップケースは
# 3.2 mm³/s。扉とふたを閉めたまま刷れるよう（使う人の条件）、寸法に効く壁は 60、ほかは 100 mm/s に上げる
WALL_SPEED, FILL_SPEED = 60, 100
BED, BED_FIRST = 70, 80
SEQUENCE, BRIM = "by layer", 0
# --cool: 扉とふたを閉めたまま、本体の通気を冷却モード（外の空気を通す）にする。P2S の開始 G-code は、フィラメントの
# 軟化温度（temperature_vitrification）が 50 °C 以下なら冷却モード、それより高いと加熱モードを選ぶので、PETG の 55 を 50 と書く
COOL = "--cool" in sys.argv
if COOL:
    sys.argv.remove("--cool")
# --m2: 透明度がいちばん良かった M2 の試し片と同じ設定（全部 25 mm/s、台 70 °C）。1 個ずつ最後まで刷ってから次へ移り、
# 何個並べても 1 個の刷られ方（次の層が載るまでの時間）を M2 に近づける。長く続けると詰まったので、少しずつ刷る（2026-12-30）
if "--m2" in sys.argv:
    sys.argv.remove("--m2")
    WALL_SPEED = FILL_SPEED = 25
    # 台 70 °C・1 層目 25 mm/s（M2 と同じ）で隅に置いた 1 個目が、台に付かずノズルに付いた（2026-12-31）。
    # 1 層目を 15 mm/s、台を最後まで 80 °C にし、台の中央に PITCH おきに寄せる
    FIRST_SPEED, BED_FIRST, BED, SEQUENCE, BRIM = 15, 80, 80, "by object", 4
# --thick: 60〜100 mm/s では M2（25 mm/s）より透明度が落ちたので（2026-12-30）、線はゆっくり、層を厚くして樹脂の流れを保つ試し。
# 1 層目を 0.3 mm にすると、面取りの上の端（0.3）と天板の裏（0.7）が層の境に乗り、天板は 3 層になる。
# 台は、2 層目から下げたときに角が浮いたので、最後まで 80 °C
# 天板の裏（0.7）から爪の面（1.8）までは 1.1 mm で、0.2 mm の層だけでは爪が 1.9 から始まり、上下の余裕が 0.1 mm 増えて
# かちゃかちゃ鳴った M5 と同じになる。天板のすぐ後（0.7〜0.8）の 1 層だけ 0.1 mm にして、爪の面を 1.8 の境に乗せる
RANGES = []  # (下の高さ, 上の高さ, 層の厚さ)
if "--thick" in sys.argv:
    sys.argv.remove("--thick")
    LAYER, FIRST_LAYER, WALL_SPEED, FILL_SPEED, BED = 0.2, 0.3, 45, 45, 80
    RANGES = [(0.7, 0.8, 0.1)]
# --case: トップケースと同じ透明の設定（build_3mf.py。扉とふたを閉めて約 2 時間、詰まらずに刷れた）。使う人が、透明度は
# トップケース並みでよいとした（2026-12-31）。天板の裏（0.7）と爪の面（1.8）を層の境に乗せるため、1 層目 0.2 の上を 0.25 × 2、
# その上を 0.22 ずつにする。初めは 0.6〜0.8 の 2 層だけ 0.1 mm にしたが、40 個版がその層に入って約 2 分（51%）で押し出しモーターの
# 過負荷で止まった。薄いうえに天板の裏は「上の面」の 40 mm/s で刷られ、樹脂の流れが 4.3 から 1.5 mm³/s に落ちていた。薄い層をなくし、
# 天板の裏も 60 mm/s にする（2026-12-31、使う人が了承）。
# 剥がれないよう、台は最後まで 80 °C、1 層目は 20 mm/s にする。ふち（ブリム）は、取るのが手間なので使う人の希望で付けない
CASE_PROCESS, CASE_FILAMENT = {}, {}
if "--case" in sys.argv:
    sys.argv.remove("--case")
    LAYER, FIRST_LAYER, BED, RANGES = 0.2, 0.2, 80, [(0.2, 0.7, 0.25), (0.7, 2.25, 0.22)]
    CASE_PROCESS = {"outer_wall_speed": three(40), "inner_wall_speed": three(60), "sparse_infill_speed": three(60),
                    "internal_solid_infill_speed": three(60), "top_surface_speed": three(60), "gap_infill_speed": three(40)}
    CASE_FILAMENT = {"nozzle_temperature": three(250), "nozzle_temperature_initial_layer": three(250), "fan_min_speed": ["10"],
                     "fan_max_speed": ["20"], "filament_flow_ratio": three(1.0), "filament_retraction_length": three(0.5),
                     "filament_retraction_minimum_travel": three(2)}

# --even: --case と一緒に使い、トップケースと同じく全部 0.2 mm の層にする（2026-12-31、使う人の希望）。形は同じでも、天板の裏は
# 0.7 ではなく 0.8 で刷られ、爪の面（1.8）までのすき間が M2 の 1.1 から 1.0 mm に狭くなる。
# 2 個を刷ってはめると、押しても戻らなかったので使わない（2026-12-31）
EVEN = "--even" in sys.argv
if EVEN:
    sys.argv.remove("--even")
    assert CASE_PROCESS, "--even は --case と一緒に使う"
    RANGES = []

# --basic white|black: 透明ではなく、不透明な Bambu PETG Basic で刷る（2027-01-03、使う人が平置きの白と黒を試すと決めた）。--case と一緒に
# 使う。層と速さは同じ。透明度のための弱いファン・流量比 1.0 は要らないので、ファン・流量比・温度は PETG Basic の元の設定のままにする
BASIC = None
if "--basic" in sys.argv:
    i = sys.argv.index("--basic")
    BASIC = {"white": "#FFFFFF", "black": "#000000"}[sys.argv[i + 1]]
    del sys.argv[i:i + 2]
    assert CASE_PROCESS, "--basic は --case と一緒に使う"
    CASE_FILAMENT = {}

PITCH = 32.0  # 1 個ずつ刷るときの間隔。自動の並べ方は背の高い物も避けられる 88 mm で、台の隅まで広がる


def center_objects(path: Path) -> None:
    """並べただけの 3MF の物を、台の中央に PITCH おきに寄せる（3 列）。キーは高さ 2.25 mm で、ノズルの出（nozzle_height 4.2 mm）
    より低いので、刷り終えた物の上をヘッドが通っても当たらない。"""
    with zipfile.ZipFile(path) as z:
        files = {n: z.read(n) for n in z.namelist()}
    s = json.loads(files["Metadata/project_settings.config"])
    assert float(s["nozzle_height"]) > 2.25 + 1.0, s["nozzle_height"]
    model = files["3D/3dmodel.model"].decode()
    items = re.findall(r'<item objectid="(\d+)"', model)
    rows = -(-len(items) // 3)
    for i, oid in enumerate(items):
        x, y = 128 + (i % 3 - 1) * PITCH, 128 + (i // 3 - (rows - 1) / 2) * PITCH
        # 形の中心が部品の移動でずれているので、その分を引く
        body = re.search(r'<object id="' + oid + r'".*?<component [^>]*transform="([^"]+)"', model, re.S)[1].split()
        model = re.sub(r'(<item objectid="' + oid + r'"[^>]*transform=")([^"]+)(")',
                       lambda m: f"{m[1]}1 0 0 0 1 0 0 0 1 {x - float(body[9]):.4f} {y - float(body[10]):.4f} {m[2].split()[11]}{m[3]}", model)
    files["3D/3dmodel.model"] = model.encode()
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        for n, data in files.items():
            z.writestr(n, data)


def add_ranges(path: Path) -> None:
    """並べただけの 3MF のすべての物に、RANGES の高さごとの層の厚さ（Bambu Studio の「高さ範囲」）を書き込む。"""
    with zipfile.ZipFile(path) as z:
        files = {n: z.read(n) for n in z.namelist()}
    model = files["3D/3dmodel.model"].decode()
    oids = re.findall(r'<item objectid="(\d+)"', model)
    for oid in oids:  # 形の下の端が台より下にあると範囲が捨てられるので、その分だけ置く高さを上げる
        lift = -_min_z(model, files, oid)
        model = re.sub(r'(<item objectid="' + oid + r'"[^>]*transform="(?:[-\d.e]+ ){11})0(")',
                       lambda m: f"{m[1]}{lift:.6f}{m[2]}", model)
    files["3D/3dmodel.model"] = model.encode()
    files["Metadata/layer_config_ranges.xml"] = ('<?xml version="1.0" encoding="utf-8"?>\n<objects>\n' + "".join(
        f'<object id="{i}">\n' + "".join(
            f'<range min_z="{lo}" max_z="{hi}">\n<option opt_key="extruder">0</option>\n'
            f'<option opt_key="layer_height">{h}</option>\n</range>\n' for lo, hi, h in RANGES) + "</object>\n"
        for i in range(1, len(oids) + 1)) + "</objects>\n").encode()
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        for n, data in files.items():
            z.writestr(n, data)


def main() -> None:
    out, stls = Path(sys.argv[1]).resolve(), [str(Path(s).resolve()) for s in sys.argv[2:]]
    machine = resolve("machine", "Bambu Lab P2S 0.4 nozzle")
    process = resolve("process", "0.08mm High Quality @BBL P2S")
    process.update({
        "name": f"{LAYER:.2f}mm Clear keycap @ulpsplit", "print_settings_id": f"{LAYER:.2f}mm Clear keycap @ulpsplit",
        "layer_height": str(LAYER), "initial_layer_print_height": str(FIRST_LAYER), "curr_bed_type": "Textured PEI Plate",
        "sparse_infill_density": "100%", "sparse_infill_pattern": "alignedrectilinear", "enable_support": "0",
        # 40 個を一度に刷ったら、はじめの方でまとめて剥がれ、樹脂がノズルに詰まった（2026-12-30）。刷り終えた物の上を
        # ノズルが横切ると端を引っかけるので避け、台の 1 層目を 80 °C にし、12 個ずつに分けて刷る
        "reduce_crossing_wall": "1", "print_sequence": SEQUENCE,
        # F・J の溝のある層だけ、狭い所と見なされて中の線が四角い渦になり、白っぽくなった（2026-12-31）。ほかのキーと同じ斜めの線にする
        "detect_narrow_internal_solid_infill": "0",
        # まわりに 1 層だけの薄いふちを付け、剥がれるのを防ぐ。刷ったあとに手で取る
        **({"brim_type": "outer_only", "brim_width": str(BRIM), "brim_object_gap": "0.1"} if BRIM else {"brim_type": "no_brim"}),
        **{k: three(WALL_SPEED) for k in ("outer_wall_speed", "inner_wall_speed")},
        **{k: three(FILL_SPEED) for k in ("sparse_infill_speed", "internal_solid_infill_speed", "top_surface_speed", "gap_infill_speed")},
        "initial_layer_speed": three(FIRST_SPEED), "initial_layer_infill_speed": three(FIRST_SPEED),
        **CASE_PROCESS,
    })
    filament = resolve("filament", f"Bambu PETG {'Basic' if BASIC else 'Translucent'} @BBL P2S 0.4 nozzle")
    label = "PETG Basic keycap @ulpsplit" if BASIC else "Clear PETG keycap @ulpsplit"
    filament.update({"name": label, "filament_settings_id": [label],
                     "textured_plate_temp_initial_layer": [str(BED_FIRST)], "textured_plate_temp": [str(BED)], "filament_colour": [BASIC or "#DDE6EA"]})
    filament.update(CASE_FILAMENT)
    if COOL:
        filament["temperature_vitrification"] = ["50"]
    with tempfile.TemporaryDirectory(prefix="ulpsplit-keycap-3mf-") as d:
        for name, data in (("machine", machine), ("process", process), ("filament", filament)):
            (Path(d) / f"{name}.json").write_text(json.dumps(data))
        def run(*args):
            subprocess.run([BAMBU, "--debug", "1", "--outputdir", d, "--load-settings", f"{d}/machine.json;{d}/process.json",
                            "--load-filaments", f"{d}/filament.json", *args], capture_output=True, timeout=55)
            result = json.loads((Path(d) / "result.json").read_text())
            if result["return_code"] != 0:
                raise SystemExit(result["error_string"])

        arrange = ["--arrange", "1", "--orient", "0", "--ensure-on-bed"]
        if RANGES or SEQUENCE == "by object":
            run(*arrange, "--export-3mf", "raw.3mf", *stls)
            if SEQUENCE == "by object":
                center_objects(Path(d) / "raw.3mf")
            if RANGES:
                add_ranges(Path(d) / "raw.3mf")
            run("--slice", "0", "--export-3mf", out.name, f"{d}/raw.3mf")
        else:
            run(*arrange, "--slice", "0", "--export-3mf", out.name, *stls)
        out.write_bytes((Path(d) / out.name).read_bytes())
    # 入れた設定が、書き出した 3MF と切った G-code に残っているか確かめる
    z = zipfile.ZipFile(out)
    s = json.loads(z.read("Metadata/project_settings.config"))
    g = z.read("Metadata/plate_1.gcode").decode()
    assert s["filament_type"][0] == "PETG" and float(s["layer_height"]) == LAYER, (s["filament_type"], s["layer_height"])
    zs = sorted({float(v) for v in re.findall(r"^; Z_HEIGHT: ([\d.]+)", g, re.M)})
    steps = {round(b, 3): round(b - a, 3) for a, b in zip(zs, zs[1:])}
    want = {round(lo + h * (k + 1), 3): h for lo, hi, h in RANGES for k in range(int((hi - lo) / h + 1e-6))}
    assert zs[0] == FIRST_LAYER and all(abs(h - want.get(z_, LAYER)) < 0.002 for z_, h in steps.items()) and set(want) <= set(steps), zs
    assert {0.8 if EVEN else 0.7, 1.8} <= {round(v, 3) for v in zs}, zs  # 天板の裏と爪の面（M2 のはまり具合）が層の境にある
    start = g[:g.index("; Z_HEIGHT:")]
    assert re.findall(r"^\s*M145 P(\d)", start, re.M)[-1:] == ["0" if COOL else "1"], "通気のモード"
    if SEQUENCE == "by object" and len(stls) > 1:  # 1 個を刷り終えてから次へ移る（高さが下がるのは物が替わるときだけ）
        seq = [float(v) for v in re.findall(r"^; Z_HEIGHT: ([\d.]+)", g, re.M)]
        assert sum(b < a for a, b in zip(seq, seq[1:])) == len(stls) - 1, "1 個ずつの順になっていない"
    assert ("; FEATURE: Brim" in g) == bool(BRIM), "ふちの有無"
    n = len(set(re.findall(r"start printing object, unique label id: (\d+)", g)))
    assert n == (len(stls) if len(stls) > 1 else 0), n  # 1 つだけのときは番号が付かない
    t = re.search(r"model printing time: ([^;]+)", g)[1]
    print(f"{out.name}: {len(stls)} ファイル、{s['filament_type'][0]}、ノズル {s['nozzle_temperature_initial_layer'][0]}/{s['nozzle_temperature'][0]} °C、"
          f"層の高さ {zs}、{s['curr_bed_type']}、{t}")


if __name__ == "__main__":
    main()
