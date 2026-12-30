"""透明 PETG で刷るトップケース・ボトムプレート・角の試し片の Bambu Studio 用 3MF を作る（P2S、0.4 mm ノズル）。

出力は ulpsplit/build/case/ulpsplit-{coupon,coupon-cover,cover-left,cover-right,plate-left,plate-right,covers,plates}-clear.3mf。
トップケースは天面を台に付ける向きに X 軸まわりで 180° 回して置く。
透明度を上げる設定（2026-12-20）:
  - 中を 100% の充填にし、線の向きを全層そろえる（alignedrectilinear）。すき間と向きの違う線の境目が光を散らすため
  - 速度を落とし（外壁 40 mm/s、ほか 60 mm/s 以下）、ノズルを 250 °C、ファンを最大 20% にして、線どうしをよく溶け合わせる
  - 糸引きを減らすため、引き戻しを 0.5 mm にし（2026-12-20 に 0.8、12-25 に詰まったので 0.5）、壁をまたぐ移動を避ける
  - 流量比を 1.0（元の 0.95 から上げる）にして、線の間のすき間を埋める
元の設定は Bambu Studio の「0.20mm Standard @BBL P2S」と「Bambu PETG Translucent @BBL P2S 0.4 nozzle」。
ボトムプレート（2026-12-24）: 重ねる磁石をボトムプレートに埋め込むので、FINE_FROM からゴム足のくぼみの天井の下（1.3 mm）までの
1 層だけ 0.1 mm にして、そこから上の端（1.9 mm）までは 0.2 mm で刷る。磁石の部屋の上の端（1.7 mm）も 0.2 mm の層の境に乗り、
ふた（1.7〜1.9 mm）は 0.2 mm の層 1 枚になる（2026-12-26）。下の本体は 0.2 mm のままにして時間を延ばさない）、
部屋の上の端で印刷を止める（Bambu Studio の「一時停止」を 3MF に入れる）。止まったら磁石を入れ（左は N、右は S を下）、再開する。
トップケース（2026-12-24）: 横につなぐ磁石も奥の壁の中に埋め込むので、部屋の上の端（台から side_magnet_pause_z）で止める。
磁石を立てて入れ（左は N、右は S を奥の面の外に向ける）、再開する。角の試し片の 3MF は、ボトムプレートとトップケースで 2 回止まる。
"""
import json
import math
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


# ゴム足のくぼみの天井（幅 8.3 mm）は支えなしでは垂れ、くぼみがほぼ埋まった（2026-12-30、実物）。くぼみの中にだけ
# サポートを付ける。自動のサポートは閉じた磁石の部屋にも入り、磁石を入れられなくなるので、手動にして、くぼみの形の
# 「サポートを付ける範囲」（support_enforcer）を 3MF に書き込む
FOOT_SUPPORT = {
    "enable_support": "1", "support_type": "normal(manual)", "support_style": "default",
    "support_top_z_distance": "0.2",  # PETG どうしなので、外せるよう 0.2 mm 空ける
    "support_object_xy_distance": "0.35", "support_interface_top_layers": "2", "support_interface_spacing": "0.2",
}


def _mesh(files, path, sub):
    part = re.search(r'<object id="' + sub + r'"[^>]*>(.*?)</object>', files[path.lstrip("/")].decode(), re.S).group(1)
    v = [tuple(map(float, m)) for m in re.findall(r'<vertex x="([^"]+)" y="([^"]+)" z="([^"]+)"', part)]
    t = [tuple(map(int, m)) for m in re.findall(r'<triangle v1="(\d+)" v2="(\d+)" v3="(\d+)"', part)]
    return v, t


def recesses(v, t, ceil_z):
    """形から、ゴム足のくぼみの天井（下の端から ceil_z にある水平な面）の円の (x, y, 半径) を読む。"""
    low = min(p[2] for p in v)
    flat = [f for f in t if all(abs(v[i][2] - low - ceil_z) < 1e-3 for i in f)]
    groups = []
    for f in flat:
        pts = {tuple(round(c, 3) for c in v[i][:2]) for i in f}
        hit = [g for g in groups if g & pts]
        groups = [g for g in groups if not g & pts] + [pts.union(*hit)]
    out = []
    for g in groups:
        xs, ys = [p[0] for p in g], [p[1] for p in g]
        out.append(((min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2, (max(xs) - min(xs)) / 2))
    return out


def add_foot_supports(path, ceil_z):
    """3MF のボトムプレートのくぼみごとに、サポートを付ける範囲（円柱）を書き込む。"""
    with zipfile.ZipFile(path) as z:
        items = [(it, z.read(it)) for it in z.infolist()]
    files = {it.filename: d for it, d in items}
    model, conf = files["3D/3dmodel.model"].decode(), files["Metadata/model_settings.config"].decode()
    new_id = 1000
    for oid, name in re.findall(r'<object id="(\d+)">\s*<metadata key="name" value="([^"]*)"', conf):
        if not name.startswith("plate_"):
            continue
        comp = re.search(r'<object id="' + oid + r'"[^>]*>.*?(<component p:path="([^"]+)" objectid="(\d+)"[^>]*transform="([^"]+)"[^>]*/>)', model, re.S)
        v, t = _mesh(files, comp.group(2), comp.group(3))
        low, n = min(p[2] for p in v), 48
        d = comp.group(4).split()  # 形と同じ移動を掛ける
        matrix = f"1 0 0 {d[9]} 0 1 0 {d[10]} 0 0 1 {d[11]} 0 0 0 1"
        comps = parts = meshes = ""
        for x, y, r in recesses(v, t, ceil_z):
            new_id += 1
            ring = [(x + r * math.cos(2 * math.pi * k / n), y + r * math.sin(2 * math.pi * k / n)) for k in range(n)]
            vs = [(a, b, h) for h in (low, low + ceil_z + 0.05) for a, b in ring] + [(x, y, low), (x, y, low + ceil_z + 0.05)]
            ts = []
            for k in range(n):
                j = (k + 1) % n
                ts += [(k, j, n + j), (k, n + j, n + k), (2 * n, j, k), (2 * n + 1, n + k, n + j)]
            meshes += (f'<object id="{new_id}" type="model"><mesh><vertices>'
                       + "".join(f'<vertex x="{a:.5f}" y="{b:.5f}" z="{c:.5f}"/>' for a, b, c in vs) + "</vertices><triangles>"
                       + "".join(f'<triangle v1="{a}" v2="{b}" v3="{c}"/>' for a, b, c in ts) + "</triangles></mesh></object>\n")
            comps += f'<component p:path="{comp.group(2)}" objectid="{new_id}" transform="{comp.group(4)}"/>\n'
            parts += (f'<part id="{new_id}" subtype="support_enforcer">\n<metadata key="name" value="foot support"/>\n'
                      f'<metadata key="matrix" value="{matrix}"/>\n'
                      f'<mesh_stat face_count="{len(ts)}" edges_fixed="0" degenerate_facets="0" facets_removed="0" '
                      'facets_reversed="0" backwards_edges="0"/>\n</part>\n')
        model = model.replace(comp.group(1), comp.group(1) + "\n" + comps)
        key = comp.group(2).lstrip("/")
        files[key] = files[key].decode().replace("</resources>", meshes + "</resources>").encode()
        at = conf.index("</object>", conf.index(f'<object id="{oid}">'))
        conf = conf[:at] + parts + conf[at:]
    files["3D/3dmodel.model"], files["Metadata/model_settings.config"] = model.encode(), conf.encode()
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        for name, d in files.items():
            z.writestr(name, d)


def check_foot_supports(path, ceil_z):
    """切った G-code のサポートが、どのくぼみにもあり、くぼみの外（磁石の部屋など）と天井の高さより上には無いことを確かめる。
    くぼみの数と、サポートの上の端を返す。"""
    with zipfile.ZipFile(path) as z:
        files = {n: z.read(n) for n in z.namelist()}
    model, conf = files["3D/3dmodel.model"].decode(), files["Metadata/model_settings.config"].decode()
    holes = []
    for oid, name in re.findall(r'<object id="(\d+)">\s*<metadata key="name" value="([^"]*)"', conf):
        if not name.startswith("plate_"):
            continue
        comp = re.search(r'<object id="' + oid + r'"[^>]*>.*?<component p:path="([^"]+)" objectid="(\d+)"[^>]*transform="([^"]+)"', model, re.S)
        m = [float(c) for c in re.search(r'<item objectid="' + oid + r'"[^>]*transform="([^"]+)"', model).group(1).split()]
        c = [float(q) for q in comp.group(3).split()]
        for x, y, r in recesses(*_mesh(files, comp.group(1), comp.group(2)), ceil_z):
            x, y = x + c[9], y + c[10]
            holes.append((x * m[0] + y * m[3] + m[9], x * m[1] + y * m[4] + m[10], r))
    assert holes, f"{path.name}: くぼみが見つからない"
    z = x = y = 0.0
    feature, tops = "", [0.0] * len(holes)
    for line in files["Metadata/plate_1.gcode"].decode().splitlines():
        if line.startswith("; Z_HEIGHT:"):
            z = float(line.split(":")[1])
        elif line.startswith("; FEATURE:"):
            feature = line.split(":")[1].strip()
        elif re.match(r"G[123] ", line):
            q = dict(re.findall(r"([XYE])(-?[\d.]+)", line.split(";")[0]))
            x, y = float(q.get("X", x)), float(q.get("Y", y))
            if feature.startswith("Support") and float(q.get("E", 0)) > 0 and ("X" in q or "Y" in q):
                near = [k for k, (a, b, r) in enumerate(holes) if math.hypot(x - a, y - b) < r]
                assert near, f"{path.name}: くぼみの外にサポート ({x}, {y}, {z})"
                assert z < ceil_z, f"{path.name}: 天井より上にサポート {z}"
                tops[near[0]] = max(tops[near[0]], z)
    assert min(tops) >= ceil_z - 0.35, f"{path.name}: サポートの上の端 {tops}（天井 {ceil_z}）"
    return len(holes), sorted(set(tops))


PAUSE_XML = """<?xml version="1.0" encoding="utf-8"?>
<custom_gcodes_per_layer>
<plate>
<plate_info id="1"/>
{layers}<mode value="SingleExtruder"/>
</plate>
</custom_gcodes_per_layer>
"""


FINE_FROM = 1.2  # これより上を 0.1 mm の層にする（0.2 mm の層の境）
# 範囲の上の端はボトムプレートの上の端（基板の裏の高さ）にそろえる。物より高い範囲は Bambu Studio が捨てる。
# くぼみの天井の下（1.3）から部屋の上の端（1.7）までは境が要らないので 0.2 mm に戻し、柱の範囲の層を減らす。
# 柱・輪の小さな島を移るたびに引き戻すので、層が多いと同じフィラメントがノズルの中を何度も行き来する（2026-12-25）
# 磁石の上のふた（部屋の上の端から上の端まで）は 0.2 mm の層 1 枚で刷る。0.1 mm × 2 層では、1 層目が厚さ 0.1 mm の細いブリッジに
# なり、磁石の上面との間も 0.1 mm しかなく、線が磁石の上に載らない所があった（2026-12-26。ノズルは焼き入れ鋼で磁石が付く）
CAP_LAYER = 0.2


def coarse_from(ceil_z, room_top, fine_to):
    """0.1 mm の層をやめて CAP_LAYER の層に戻す高さ。くぼみの天井の下（ceil_z）より上で、部屋の上の端（room_top）と
    上の端（fine_to）がどちらも CAP_LAYER の層の境に乗る、いちばん低い 0.1 mm の層の境。磁石が 2 mm になって
    部屋の上の端が 2.2 になり、1.3 から 0.2 ずつでは乗らないので、0.1 mm の層を 1.4 まで延ばす（2026-12-27）"""
    for k in range(int(round(CAP_LAYER / 0.1))):
        s = round(ceil_z + 0.1 * k, 3)
        if all(abs((z - s) / CAP_LAYER - round((z - s) / CAP_LAYER)) < 1e-6 and z >= s for z in (room_top, fine_to)):
            return s
    raise AssertionError(f"{room_top} と {fine_to} を同時に {CAP_LAYER} mm の層の境に乗せられない")


def fine_ranges(ceil_z, room_top, fine_to):
    """ボトムプレートの層の厚さの範囲 [(下, 上, 厚さ)]。FINE_FROM から coarse_from までは 0.1 mm（くぼみの天井の下 ceil_z も
    境に乗る）、そこから上は CAP_LAYER の層で、部屋の上の端（room_top）と上の端（fine_to）がその境に乗る。"""
    s = coarse_from(ceil_z, room_top, fine_to)
    return [(FINE_FROM, s, 0.1), (s, fine_to, CAP_LAYER)]


def _min_z(model: str, files: dict, oid: str) -> float:
    """3dmodel.model の物 oid の形のいちばん低い点（部品の移動を含み、置く位置は含まない）。"""
    body = re.search(r'<object id="' + oid + r'"[^>]*>(.*?)</object>', model, re.S).group(1)
    low = float("inf")
    for path, sub, tf in re.findall(r'<component p:path="([^"]+)" objectid="(\d+)"[^>]*transform="([^"]+)"', body):
        mesh = files[path.lstrip("/")].decode()
        part = re.search(r'<object id="' + sub + r'"[^>]*>(.*?)</object>', mesh, re.S).group(1)
        zs = [float(v) for v in re.findall(r'<vertex [^>]*z="([-\d.e]+)"', part)]
        low = min(low, min(zs) + float(tf.split()[11]))
    return low


# 止める間、ノズルは 250 °C のままで PETG が垂れる（2026-12-24、試し片で垂れた樹脂がノズルのまわりに固まった）。
# 止める前に（樹脂は Bambu Studio が層の終わりに引き戻し済み）ノズルを PARK_LIFT 上げ、どの 3MF の印刷物
# （台の上で y 225 mm まで）からも離れた奥の PARK_XY へ動かしてから止める。再開すると、Bambu Studio の次の層の
# 移動が、印刷物の上 0.4 mm の高さで次の刷り始めへ戻し、引き戻した分を押し出してから刷る
PARK_LIFT = 10.0
PARK_XY = (128.0, 250.0)
# 250 °C のまま止めると、箱の中で熱がノズルの上の冷える所まで上がり、引き戻した PETG が柔らかく膨らんで、再開した直後に
# 詰まった（2026-12-25、ボトムプレート 2 枚で磁石 12 個を入れる間）。止める前に PAUSE_NOZZLE_C へ下げ（垂れも止まる）、
# 再開したらその場で NOZZLE_C まで温め直し、温まるのを待ってから次の層へ進む
NOZZLE_C = 250
PAUSE_NOZZLE_C = 160
PAUSE_GCODE = (f"; PARK_FOR_PAUSE\nG91\nG1 Z{PARK_LIFT:g} F900\nG90\nG1 X{PARK_XY[0]:g} Y{PARK_XY[1]:g} F12000\n"
               f"M104 S{PAUSE_NOZZLE_C}\nM400\nM400 U1\nM109 S{NOZZLE_C}\n; PARK_END")
# 自前の G-code の層（type 4）は、中身を extra に書く（gcode に書くと Bambu Studio が読み捨てる）
PAUSE_LAYER = ('<layer top_z="{z}" type="4" extruder="1" color="" extra="'
               + PAUSE_GCODE.replace("\n", "&#10;") + '" gcode="custom"/>\n')


def cover_fine_to(fine_to):
    """ボトムプレートと一緒に刷るトップケースの 0.1 mm の範囲の上の端。ボトムプレートの上の端の上の、0.2 mm の層の境。"""
    return round(math.ceil(fine_to / 0.2 - 1e-9) * 0.2, 3)


def add_pause(src, dst, zs, fine=None):
    """3MF に「この高さの層の前で一時停止」（Metadata/custom_gcode_per_layer.xml）と、
    物ごとの高さの範囲の層の厚さ（Metadata/layer_config_ranges.xml、Bambu Studio の「高さ範囲」）を書き込む。"""
    with zipfile.ZipFile(src) as zin:
        items = [(item, zin.read(item)) for item in zin.infolist()]  # 名前ではなく項目で読む（同じ名前が残っていることがある）
    settings = next((d.decode() for it, d in items if it.filename == "Metadata/model_settings.config"), "")
    objs = re.findall(r'<object id="(\d+)">\s*<metadata key="name" value="([^"]*)"', settings)
    plate_ids = [oid for oid, name in objs if name.startswith("plate_")]  # ボトムプレートだけ
    cover_ids = [oid for oid, name in objs if name.startswith("case_")]
    # layer_config_ranges.xml の object id は、id の値が小さい順に数えた番号（1 から）。model_settings.config に
    # 並ぶ順とは違うことがある（2026-12-24、ボトムプレートとトップケースを並べた試し片で、範囲が入れ替わって掛かった）
    order = sorted(objs, key=lambda o: int(o[0]))
    plate_nums = [str(k + 1) for k, (oid, name) in enumerate(order) if name.startswith("plate_")]
    # 同じ台の物は層の高さを共有する。トップケースを一緒に刷るときは、トップケースにも 0.2 mm の境（cover_to）まで 0.1 mm の範囲を
    # 掛け、ボトムプレートの 0.1 mm の層のあとでトップケースの層が 0.2 mm の境からずれないようにする（部屋の上下の端を層の境に保つ）
    cover_nums = [str(k + 1) for k, (oid, name) in enumerate(order) if name.startswith("case_")]
    fine_to = fine[-1][1] if fine else None
    cover_to = cover_fine_to(fine_to) if fine_to else None
    skip = {"Metadata/custom_gcode_per_layer.xml", "Metadata/layer_config_ranges.xml"}
    with zipfile.ZipFile(dst, "w", zipfile.ZIP_DEFLATED) as zout:
        for item, data in items:
            if fine_to and item.filename == "3D/3dmodel.model":
                # 1 個だけのときは置く高さが 0 のままで、形の下の端が台より下にあると、高さの範囲が物の外に出て捨てられる。
                # ボトムプレートの形のいちばん低い点を読み、その分だけ置く高さを上げて台に載せる
                for oid in plate_ids + cover_ids:
                    lift = -_min_z(data.decode(), dict((it.filename, d) for it, d in items), oid)
                    if lift > 1e-6:
                        data = re.sub(rb'(<item objectid="' + oid.encode() + rb'"[^>]*transform="(?:[-\d.e]+ ){11})0(")',
                                      lambda m: m.group(1) + f"{lift:.6f}".encode() + m.group(2), data)
            if item.filename not in skip:
                zout.writestr(item, data)
        zout.writestr("Metadata/custom_gcode_per_layer.xml",
                      PAUSE_XML.format(layers="".join(PAUSE_LAYER.format(z=z) for z in sorted(zs))))
        if fine_to:
            def obj(i, rs):
                return (f'<object id="{i}">\n' + "".join(
                    f'<range min_z="{lo:g}" max_z="{hi:g}">\n<option opt_key="extruder">0</option>\n'
                    f'<option opt_key="layer_height">{h:g}</option>\n</range>\n' for lo, hi, h in rs) + '</object>\n')
            cover_rs = fine + [(fine_to, cover_to, 0.1)]  # トップケースは 0.2 mm の境まで（ボトムプレートの上の端から 0.1 mm で戻す）
            ranges = "".join(obj(i, fine) for i in plate_nums) + "".join(obj(i, cover_rs) for i in cover_nums)
            zout.writestr("Metadata/layer_config_ranges.xml",
                          f'<?xml version="1.0" encoding="utf-8"?>\n<objects>\n{ranges}</objects>\n')


def check_pause(path, zs, plate_z=None, steps=None, cover_room=None, fine_to=None, ceil_z=1.3, coarse_z=1.3):
    """切った G-code に一時停止（M400 U1）が zs の数だけあり、それぞれ部屋の上の端の次の層（zs）を刷る前に止まるか
    確かめる。ボトムプレートがあれば（plate_z、その止まる層）、0.1 mm の層がボトムプレートだけに掛かり、層の境がそろうかも確かめる。
    止まるまでの分（刷り始めから）を返す。"""
    g = zipfile.ZipFile(path).read("Metadata/plate_1.gcode").decode()
    pos = [m.start() for m in re.finditer(r"^M400 U1", g, re.M)]
    assert len(pos) == len(zs), f"{path.name}: 一時停止が {len(pos)} 回"
    for at, z in zip(pos, sorted(zs)):
        before = re.findall(r"^; Z_HEIGHT: ([\d.]+)", g[:at], re.M)
        assert before and abs(float(before[-1]) - z) < 1e-6, f"{path.name}: 止まった所の層 {before[-1:]}"  # この層を刷る前に止まる
        # 前の層の上の端が部屋の上の端（ボトムプレートは CAP_LAYER、トップケースは COVER_LAYER 下）
        assert abs(float(before[-2]) - (z - steps[z])) < 1e-6, f"{path.name}: {z} の前の層 {before[-2]}"
        park = g.rfind("; PARK_FOR_PAUSE", 0, at)
        assert park > g.rfind("; Z_HEIGHT:", 0, at) and g[park:at].count("\nG1 ") == 2, f"{path.name}: 止める前にノズルを逃がしていない"
        assert f"\nM104 S{PAUSE_NOZZLE_C}\n" in g[park:at], f"{path.name}: 止める前にノズルの温度を下げていない"
        assert g[at:g.find("; PARK_END", at)].strip().splitlines()[1:] == [f"M109 S{NOZZLE_C}"], \
            f"{path.name}: 再開したあとに温め直していない"
    if plate_z is not None:
        z3 = zipfile.ZipFile(path)
        objs = [n for _, n in sorted(re.findall(r'<object id="(\d+)">\s*<metadata key="name" value="([^"]*)"',
                                                z3.read("Metadata/model_settings.config").decode()), key=lambda o: int(o[0]))]
        xml = z3.read("Metadata/layer_config_ranges.xml").decode()
        got = {objs[int(k) - 1]: max(round(float(t), 3) for t in re.findall(r'max_z="([\d.]+)"', body))
               for k, body in re.findall(r'<object id="(\d+)">(.*?)</object>', xml, re.S)}
        want = {n: (fine_to if n.startswith("plate_") else cover_fine_to(fine_to)) for n in objs}  # ボトムプレートは上の端まで
        assert got == want, f"{path.name}: 0.1 mm の範囲 {got}（{want} のはず）"
        every = [round(float(v), 3) for v in re.findall(r"^; Z_HEIGHT: ([\d.]+)", g, re.M)]
        need = {1.2, ceil_z, round(plate_z - CAP_LAYER, 3), plate_z}  # 本体の上の端、くぼみの天井の下、部屋の上の端、ふた
        cap = {z for z in every if round(plate_z - CAP_LAYER, 3) < z < plate_z}  # 2.4 - 0.2 は 2.1999… になるので丸める
        assert not cap, f"{path.name}: 磁石のふたが 1 層でない（間の層 {sorted(cap)}）"
        upper = sorted({z for z in every if coarse_z - 1e-6 <= z <= fine_to + 1e-6})
        steps = {round(b - a, 3) for a, b in zip(upper, upper[1:])}
        assert steps == {CAP_LAYER} and upper[-1] == fine_to, f"{path.name}: {coarse_z} mm から上の層 {upper}（{CAP_LAYER} mm ずつのはず）"
        assert need <= set(every), f"{path.name}: 層の境 {sorted(need - set(every))} が無い"
    if cover_room:  # トップケースの磁石の部屋の下と上の端が層の境にある
        every = {round(float(v), 3) for v in re.findall(r"^; Z_HEIGHT: ([\d.]+)", g, re.M)}
        assert set(cover_room) <= every, f"{path.name}: 部屋の端 {cover_room} が層の境に無い"
    m = re.search(r"model printing time: (?:(\d+)h )?(\d+)m", g)
    total = float(m.group(1) or 0) * 60 + float(m.group(2))
    out = []
    for at in pos:
        left = re.findall(r"^M73 P\d+ R(\d+)", g[:at], re.M)
        out.append(round(total - float(left[-1])) if left else None)
    return out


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
        "nozzle_temperature": three(NOZZLE_C), "nozzle_temperature_initial_layer": three(NOZZLE_C),  # 255 では糸を引いた（2026-12-20）
        "fan_min_speed": ["10"], "fan_max_speed": ["20"], "filament_flow_ratio": three(1.0),
        # 元の 0.3 mm では糸を引いた（2026-12-20）ので 0.8 にしたが、ボトムプレートの柱・輪の小さな島を移るたびに 0.8 mm 戻すと、
        # 同じフィラメントがノズルの中を長く行き来し、再開した直後に詰まった一因になった（2026-12-25）。間の 0.5 にする
        "filament_retraction_length": three(0.5),
        # 2 mm より短い移動では引き戻さない（2026-12-30）。ボトムプレートの柱・輪の層だけで約 7,200 回引き戻し、同じ所を歯車が
        # 何度もこすって削れるおそれがあったので、約 4,200 回に減らした
        "filament_retraction_minimum_travel": three(2),
        "filament_colour": ["#DDE6EA"],
    })
    for name, d in (("machine", machine), ("process", process), ("filament", filament)):
        json.dump(d, open(tmp / f"{name}.json", "w"))
    json.dump({**process, **FOOT_SUPPORT}, open(tmp / "process-foot.json", "w"))
    from gen_case import COVER_LAYER, FOOT_CEIL_T, side_magnet_pause_z, side_magnet_room, stack_magnet_pause_z, zlevels
    from parts import load_parts
    parts = load_parts(CASE.parent.parent / "data/parts.json")
    # どちらも、部屋の上の端まで刷り終えて、次の層を刷る前に止める
    plate_pause = round(stack_magnet_pause_z(parts) + CAP_LAYER, 3)  # ボトムプレート（ふたは CAP_LAYER の層 1 枚）
    cover_pause = round(side_magnet_pause_z(parts) + COVER_LAYER, 3)  # トップケース（天面を台に付けて刷る）
    top_z = zlevels(parts)["pcb_z0"]  # ボトムプレートの上の端
    ceil_z = round(top_z - FOOT_CEIL_T, 3)  # ゴム足のくぼみの天井の下
    fine = fine_ranges(ceil_z, round(stack_magnet_pause_z(parts), 3), round(top_z, 3))
    for s in ("case_left_coupon", "case_left", "case_right"):
        flip_x180(CASE / f"{s}.stl", tmp / f"{s}_flipped.stl")
    jobs = {
        "coupon": [tmp / "case_left_coupon_flipped.stl", CASE / "plate_left_coupon.stl"],
        "coupon-cover": [tmp / "case_left_coupon_flipped.stl"],  # トップケースの角だけ（2026-12-20）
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

    for job in sys.argv[1:] or jobs:  # 名前（plates など）を渡すと、それだけ作る
        models = jobs[job]
        name = f"ulpsplit-{job}-clear.3mf"
        plate = any("plate_" in m.name for m in models)
        cover = any("case_" in m.name for m in models)
        zs = [plate_pause] * plate + [cover_pause] * cover
        settings = ["--load-settings", f"{tmp}/machine.json;{tmp}/{'process-foot' if plate else 'process'}.json"]
        # 並べただけの 3MF に一時停止（とボトムプレートの 0.1 mm の層）を書き込み、それを読み直して切る
        raw = f"raw-{name}"
        run([*settings, "--arrange", "1", "--orient", "0", "--ensure-on-bed", "--export-3mf", raw, *map(str, models)])
        add_pause(CASE / raw, tmp / raw, zs, fine=fine if plate else None)
        (CASE / raw).unlink()
        if plate:
            add_foot_supports(tmp / raw, ceil_z)
        print(name, run([*settings, "--slice", "0", "--export-3mf", name, str(tmp / raw)]))
        ats = check_pause(CASE / name, zs, plate_z=plate_pause if plate else None,
                          steps={plate_pause: CAP_LAYER, cover_pause: COVER_LAYER},
                          cover_room=side_magnet_room(parts)["print_z"] if cover else None, fine_to=round(top_z, 3),
                          ceil_z=ceil_z, coarse_z=fine[1][0])
        if plate:
            print("  くぼみ {} か所にサポート、上の端 {}".format(*check_foot_supports(CASE / name, ceil_z)))
        for z, at in zip(sorted(zs), ats):
            what = "ボトムプレートの磁石（下に向けて置く）" if z == plate_pause else "トップケースの磁石（立てて入れる）"
            print(f"  {z - (CAP_LAYER if z == plate_pause else COVER_LAYER):.1f} mm まで刷って止まる → {what}: 刷り始めから約 {at} 分"
                  "（台の加熱などの準備の時間は含まない）")
    for left in ("result.json", "plate_1.gcode"):  # CLI が出力先に残す途中のファイル
        (CASE / left).unlink(missing_ok=True)
    shutil.rmtree(tmp)


if __name__ == "__main__":
    main()
