#!/usr/bin/env python3
"""キーキャップを斜めに立てて刷る試し片（60° と 75° を 1 個ずつ）の Bambu Studio 用 3MF を作る（P2S、0.4 mm ノズル、PETG Basic）。

台のざらつきも線の往復の跡も上面に出さないため（2027-01-02）。キーキャップの形は keycaps-40-v2 と同じ M2 で、向きだけを変える。
- 角度は、天面が台から起きる角度。天面は手前（−y）の斜め上を向くので、サポートは裏と下の端にだけ付く
- スイッチをつかむ爪は、形の前後（y）の壁にある。形の左右（x）の端を上下にして立て、爪の面を縦にする（垂れない）。上の端の壁は
  宙に出るが、スイッチの板に触れない側
- 区別の印は、スカートの下端の切り欠き（60° が 1 個、75° が 2 個）
- 継ぎ目は裏側（奥）に寄せる

usage: .venv/bin/python ulpsplit/scripts/build_tilted_keycap_3mf.py [--upright 個数 [--angle 75]] [white|black]

--upright: 真っすぐ（90°）立て、裏に板 1 枚の支えを付ける（prop）。傾きによる段が無く、側面が平らに台に付く。40 個でも詰まらないよう、移動の時間も
含めた流れを、最後まで刷れた keycaps-40-v2（2.74 mm³/s）に近い 2.5 以上にする。そのため層を 0.2 mm にし、捨てる柱を 1 本足す。
1 個の試しも同じ設定にし、上面の線の速さ（見た目に効く）を 40 個と同じ 60 mm/s にする。F・J の溝付きは、40 個のうち 2 個。
"""
import json
import math
import re
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

from build123d import Box, Plane, Polyline, Pos, Rot, export_stl, extrude, make_face

from build_3mf import BAMBU, resolve, three
from check_printed_fit import ensure
from gen_keycap_fdm import FINAL, UPRIGHT, KEYCAP_H, TOP_EDGE_C, TOP_T, make_keycap

OUT = Path(__file__).resolve().parent.parent / "build/keycaps_fdm/trial"
ANGLES = (60, 75)
COLOURS = {"white": "#FFFFFF", "black": "#000000"}
LAYER = 0.16  # 0.08 では 2 個で 52 分、40 個で約 9 時間かかり、40 個でも流れが 2.5 mm³/s に届かない。0.16 なら 31 分と約 5 時間
BASE_T, LIFT = 0.6, 0.8  # 台座の厚さと、台座からキーキャップまで
SHEET = 0.5  # 支えの板の厚さ（線の幅 0.42 mm の 1 本分）
POCKET_X = 7.02  # 上の端の壁の内側の面（mikefive の形の 101%）
BACK_X = (-3.5, 0.0, 3.5)  # 裏の板。爪（中心から 6.36 mm より外）から離す
FRONT_X = tuple(-6.6 + 2.2 * i for i in range(7))
SIDE_X, SIDE_U = 7.5, (-4.0, 3.5)  # 裏の縁を点で留める左右の板と、留める高さ（形の横の位置）。切り欠きと爪の面には触れない
TIP, TIP_GAP = 0.6, 0.25  # 裏の板が壁に付く長さ（スカートの先から）と、その奥で空けるすき間
TOWER = (12.0, 12.0)
PROP_T, PROP_W, PROP_GAP, PROP_LEG, PROP_TIE_Z = 0.84, 5.6, 0.4, 1.4, 9.0  # --upright の支え: 板の厚さ（線 2 本）、内側に入る所の半幅、キーの裏とのすき間、左右の折り返しの長さ、留める高さ
UP_LAYER, UP_TOWER, MANY_TOWER = 0.2, (14.0, 14.0), (20.0, 20.0)  # --upright の層と柱（40 個では移動が増えるので太くする）
UP_FILL = 250  # --upright の柱の中の速さ
MIN_FLOW = 2.5  # 移動の時間も含めた流れの下限
MIN_LAYER_S = 6  # 1 層にかける最短の秒数。元の 12 では減速して流れが落ちる。キーは、柱ともう 1 個を刷る間に冷える


def placer(angle):
    """形の (x, z) を、刷る向きの (Y, Z) に移す関数。左右の端が上下になり、天面は手前（−Y）の斜め上を向く。"""
    s, c = math.sin(math.radians(angle)), math.cos(math.radians(angle))
    lift = BASE_T + LIFT + 8.0 * s + KEYCAP_H * c  # いちばん低い角（下の端のスカートの先）を、台座から LIFT 上に置く
    return lambda u, w: (u * c - w * s, u * s + w * c + lift)


def pose(cap, angle):
    return Pos(0, 0, placer(angle)(0, 0)[1]) * (Rot(0, 0, 90) * (Rot(0, -angle, 0) * cap))


def _sheet(points, x, t):
    """YZ の多角形を、x を中心に厚さ t の板にする。"""
    return Pos(x, 0, 0) * extrude(make_face(Plane.YZ * Polyline(*points, close=True)), amount=t / 2, both=True)


def upright(homing=False):
    """真っすぐ立てた 1 個。左右の端の側面が台に付く。"""
    p = pose(make_keycap(homing=homing, **UPRIGHT), 90)
    b = p.bounding_box()
    return Pos(0, -b.min.Y, -b.min.Z) * p  # 天面が Y = 0、下の端が Z = 0


def prop():
    """真っすぐ立てたキーの裏に立てる、手で外す支え。

    上の端の壁は約 14 mm 宙に出る。幅 8 mm のゴム足のくぼみが支えなしで垂れて埋まったので（2026-12-30）、板 1 枚で下から受ける。
    板は裏に立ち、上だけ 45° で内側へ入る。壁との間は 1 層（0.2 mm）空け、くっつけない。左右の縁を 1 点ずつ細く留め、上まで
    刷る間に倒れるのを防ぐ。1 層を一筆で描けるよう、どの高さでも厚さ PROP_T の 1 枚にする（細い板を並べた形は、移動と引き戻しが
    増え、40 個で 3 時間 19 分、移動込みの流れが 1.64 mm³/s に落ちた）。"""
    top = 8 + 7.0 - 0.2  # 壁の下の面 15.02 を層の境 15.0 とみて、1 層空ける
    tip = KEYCAP_H - PROP_T - 0.1  # 上の端での手前の面
    back = KEYCAP_H + PROP_GAP + PROP_LEG  # 立っている所の手前の面
    bend = top - 0.4 - (back - tip)
    sheet = [(back, 0), (back, bend), (tip, top - 0.4), (tip, top), (tip + PROP_T, top), (tip + PROP_T, top - 0.4), (back + PROP_T, bend), (back + PROP_T, 0)]
    low = bend + back - KEYCAP_H - PROP_GAP  # これより上はキーの内側に入るので、爪を避けて幅を狭める
    out = _sheet(sheet, 0, 2 * PROP_W) + (_sheet([(back, 0), (back, bend), (back + PROP_T, bend), (back + PROP_T, 0)], 0, 2 * SIDE_X + PROP_T))
    assert low > bend
    z, y = PROP_TIE_Z, KEYCAP_H + PROP_GAP
    leg = [(y, 0), (y, z - PROP_GAP), (KEYCAP_H - 0.03, z), (KEYCAP_H - 0.03, z + 0.4), (y, z + 0.4), (y, bend - 1.0), (back + 0.1, bend), (back + 0.1, 0)]
    for x in (-SIDE_X, SIDE_X):
        out = out + _sheet(leg, x, PROP_T)
    return out


def lean(angle, homing=False):
    """90° と同じ作りで斜めに立てた 1 個と、その支え。(キー, 支え)

    裏は prop と同じ 1 枚の板で、上の端の壁の下に 1 層空けて入り、左右の裏の縁を 1 点ずつ留める。下の端は斜めに浮くので、
    台座と薄い板 7 枚で受ける（ここだけは付いていて、外すと側面に小さな跡が残る）。"""
    cap, at = pose(make_keycap(homing=homing, **FINAL), angle), placer(angle)
    tan = math.tan(math.radians(90 - angle))
    ya, za = at(POCKET_X, -KEYCAP_H)                            # 上の端の壁の下の面の、裏の縁
    y1, y0, back = ya - 0.1, ya - 0.1 - PROP_T, ya + PROP_GAP + PROP_LEG
    top = lambda y: za + (ya - y) * tan - 0.25                  # 壁の下の面に沿って 1 層ほど空ける
    neck = za - 0.7
    bend = neck - (back - y0)
    sheet = [(back, 0), (back, bend), (y0, neck), (y0, top(y0)), (y1, top(y1)), (y1, neck), (back + PROP_T, bend), (back + PROP_T, 0)]
    wide = [(back, 0), (back, bend), (back + PROP_T, bend), (back + PROP_T, 0)]
    out = _sheet(sheet, 0, 2 * PROP_W) + _sheet(wide, 0, 2 * SIDE_X + PROP_T)
    rim = lambda u, gap: at(u, -KEYCAP_H - gap)
    u = 1.0                                                     # 留める高さ（形の横の位置）
    leg = [(rim(-7.0, PROP_GAP)[0], 0), rim(-7.0, PROP_GAP), rim(u - PROP_GAP, PROP_GAP), rim(u, -0.03), rim(u + 0.4, -0.03), rim(u + 0.4, PROP_GAP),
           rim(u + 1.5, PROP_GAP), (back + 0.1, bend), (back + 0.1, 0)]
    for x in (-SIDE_X, SIDE_X):
        out = out + _sheet(leg, x, PROP_T)
    (ya, za), (yb, zb) = at(-8.0 + 0.03, -KEYCAP_H + 0.05), at(-8.0 + 0.03, -TOP_EDGE_C - 0.15)   # 天面のふちには触れない
    for x in FRONT_X:
        out = out + _sheet([(ya, 0), (ya, za), (yb, zb), (yb, 0)], x, SHEET)
    front = yb - 2.0
    return cap, out + Pos(0, (front + back + PROP_T) / 2, BASE_T / 2) * Box(18, back + PROP_T - front, BASE_T)


def stand(angle):
    """手で折り取る支え。台座、下の端を受ける板 7 枚、上の端の壁を裏から受ける板 3 枚（間を 1 枚の板でつなぐ）、
    裏の縁を 2 点ずつ留めて倒れるのを防ぐ左右の板 2 枚。

    自動のサポートは、台に付く所が狭くて倒れやすく、上の支えの先が爪のすぐ横に来たので使わない。"""
    at = placer(angle)
    inner = POCKET_X + 0.03  # 上の端の壁の内側の面に 0.03 mm 重ねる
    (ya, za), (yb, zb) = at(inner, -KEYCAP_H), at(inner, -KEYCAP_H + TIP)
    yc, zc = at(POCKET_X - TIP_GAP, -KEYCAP_H + TIP)
    yd, zd = at(POCKET_X - TIP_GAP, -TOP_T - 0.3)
    back = ya + 3.0
    parts = [_sheet([(yd, 0), (yd, zd), (yc, zc), (yb, zb), (ya, za), (ya + 0.8, za - 1.0), (back, 0)], x, SHEET) for x in BACK_X]
    parts.append(Pos(0, ya + 0.4, (za - 1.5) / 2) * Box(BACK_X[-1] - BACK_X[0], 0.8, za - 1.5))
    (y0, z0), (y1, z1) = at(-8.0 + 0.03, -KEYCAP_H + 0.05), at(-8.0 + 0.03, -TOP_EDGE_C - 0.15)  # 天面のふちには触れない
    parts += [_sheet([(y0, 0), (y0, z0), (y1, z1), (y1, 0)], x, SHEET) for x in FRONT_X]
    w0, w1 = -KEYCAP_H - TIP_GAP, -KEYCAP_H + 0.03
    edge = [at(-6.5, w0)]
    for u in SIDE_U:
        edge += [at(u, w0), at(u, w1), at(u + TIP, w1), at(u + TIP, w0)]
    yt, zt = edge[-1]
    parts += [_sheet([(edge[0][0], 0), *edge, (yt + 1.0, zt), (back, 0)], x, SHEET) for x in (-SIDE_X, SIDE_X)]
    front = y1 - 2.0
    parts.append(Pos(0, (front + back) / 2, BASE_T / 2) * Box(18, back - front, BASE_T))
    out = parts[0]
    for p in parts[1:]:
        out = out + p
    return out


def tower():
    """捨てる柱。2 個だけでは 1 層の樹脂が少なく、流れが（0.08 mm の層で）0.35 mm³/s まで落ちて過負荷になりうるので、流れと冷える時間を保つ。"""
    h = max((pose(make_keycap(), a).bounding_box().max.Z for a in ANGLES))
    return Pos(0, 0, h / 2) * Box(*TOWER, h)


def settings(colour, layer=LAYER, **over):
    machine = resolve("machine", "Bambu Lab P2S 0.4 nozzle")
    process = resolve("process", "0.08mm High Quality @BBL P2S")
    name = f"{layer:.2f}mm Tilted keycap @ulpsplit"
    process.update({
        "name": name, "print_settings_id": name, "layer_height": str(layer), "initial_layer_print_height": "0.2",
        "curr_bed_type": "Textured PEI Plate", "sparse_infill_density": "100%", "sparse_infill_pattern": "alignedrectilinear",
        "wall_generator": "arachne", "seam_position": "back", "brim_type": "no_brim", "reduce_crossing_wall": "1",
        "detect_narrow_internal_solid_infill": "0",
        "outer_wall_speed": three(60), "inner_wall_speed": three(80), "internal_solid_infill_speed": three(120),
        "sparse_infill_speed": three(120), "top_surface_speed": three(60), "gap_infill_speed": three(60),
        "initial_layer_speed": three(20), "initial_layer_infill_speed": three(20),
        "enable_support": "0",
        **over})
    filament = resolve("filament", "Bambu PETG Basic @BBL P2S 0.4 nozzle")
    filament.update({"name": "PETG Basic tilted keycap @ulpsplit", "filament_settings_id": ["PETG Basic tilted keycap @ulpsplit"],
                     "textured_plate_temp_initial_layer": ["80"], "textured_plate_temp": ["80"],
                     "slow_down_layer_time": [str(MIN_LAYER_S)], "filament_colour": [COLOURS[colour]]})
    return machine, process, filament


def build(out, colour, standing=0, angle=90, **over):
    """standing が 0 なら斜めの 2 個、1 以上なら、90°（または angle）で立てたその個数。"""
    if standing:
        over = {"layer": UP_LAYER, "sparse_infill_speed": three(UP_FILL), "internal_solid_infill_speed": three(200), **over}
    machine, process, filament = settings(colour, **over)
    with tempfile.TemporaryDirectory(prefix="ulpsplit-keycap-3mf-") as d:
        for name, data in (("machine", machine), ("process", process), ("filament", filament)):
            (Path(d) / f"{name}.json").write_text(json.dumps(data))
        stls = []
        for i, a in enumerate(() if standing else ANGLES):
            stls.append(f"{d}/keycap-{a}deg.stl")
            export_stl(pose(make_keycap(notches=i + 1, **FINAL), a) + stand(a), stls[-1], tolerance=0.005, angular_tolerance=0.1)
        homing = 2 if standing >= 40 else 0
        for n, name, h in ((standing - homing, f"keycap-{angle}deg", False), (homing, f"keycap-{angle}deg-homing", True)):
            if n:
                cap, support = (upright(h), prop()) if angle == 90 else lean(angle, h)
                export_stl(cap + support, f"{d}/{name}.stl", tolerance=0.005, angular_tolerance=0.1)
                stls += [f"{d}/{name}.stl"] * n
        stls.append(f"{d}/tower.stl")
        if standing:  # 柱がキーより低いと、残りの層だけ冷やすために遅くなり、上面のつやが変わる
            high = cap.bounding_box().max.Z
            export_stl(Pos(0, 0, high / 2) * Box(*(MANY_TOWER if standing >= 40 else UP_TOWER), high), stls[-1])
        else:
            export_stl(tower(), stls[-1])
        subprocess.run([BAMBU, "--debug", "1", "--outputdir", d, "--load-settings", f"{d}/machine.json;{d}/process.json",
                        "--load-filaments", f"{d}/filament.json", "--arrange", "1", "--allow-rotations=0", "--orient", "0", "--ensure-on-bed",
                        "--slice", "0", "--export-3mf", out.name, *stls], capture_output=True, timeout=100)
        result = json.loads((Path(d) / "result.json").read_text())
        if result["return_code"] != 0:
            raise SystemExit(result["error_string"])
        out.write_bytes((Path(d) / out.name).read_bytes())


def moves(g):
    """G-code の押し出しの線を (層, 種類, 物, x0, y0, x1, y1, 体積 mm³, 秒) で返す。"""
    x = y = z = 0.0
    f, feature, obj, out = 1.0, "", "", []
    for line in g[g.index("; Z_HEIGHT:"):].splitlines():
        if line.startswith("; Z_HEIGHT:"):
            z = float(line.split(":")[1])
        elif line.startswith("; FEATURE:"):
            feature = line.split(":")[1].strip()
        elif m := re.match(r"; start printing object, unique label id: (\d+)", line):
            obj = m[1]
        elif m := re.match(r"G([0123])\s(.*)", line):
            v = {k: float(n) for k, n in re.findall(r"([XYEFIJ])(-?[\d.]+)", m[2])}
            f, nx, ny, e = v.get("F", f), v.get("X", x), v.get("Y", y), v.get("E", 0)
            if e > 0 and (nx, ny) != (x, y):
                out.append((z, feature, obj, x, y, nx, ny, e * 2.405, ((nx - x) ** 2 + (ny - y) ** 2) ** 0.5 / (f / 60)))
            x, y = nx, ny
    return out


def report(out):
    z = zipfile.ZipFile(out)
    g = z.read("Metadata/plate_1.gcode").decode()
    ms = moves(g)
    layers = {}
    for m in ms:
        a = layers.setdefault(m[0], [0, 0]); a[0] += m[7]; a[1] += m[8]
    fl = [round(a / b, 2) for a, b in layers.values()]
    feats = {}
    for m in ms:
        feats[m[1]] = round(feats.get(m[1], 0) + m[7], 1)
    print(out.name, re.search(r"model printing time: ([^;]+)", g)[1], "g", re.search(r"total filament weight \[g\] : ([\d.]+)", g)[1],
          "層", len(layers), "流れ 最小/中央/最大", min(fl), sorted(fl)[len(fl) // 2], max(fl))
    time = re.search(r"model printing time: ([^;]+)", g)[1]
    secs = sum(int(n) * {"h": 3600, "m": 60, "s": 1}[u] for n, u in re.findall(r"(\d+)([hms])", time))
    flow = sum(m[7] for m in ms) / secs
    print(f"  移動の時間も含めた流れ {flow:.2f} mm3/s", "準備込み", re.search(r"total estimated time: ([^\n]+)", g)[1])
    print("  体積 mm3", feats)
    print("  警告", re.findall(r'<warning[^>]*msg="([^"]+)"', z.read("Metadata/slice_info.config").decode()))
    low = {k: round(a / b, 2) for k, (a, b) in layers.items() if a / b < 2.5}
    print("  2.5 mm3/s 未満の層", len(low), "高さ", min(low, default=None), "〜", max(low, default=None))
    seams, rates = [], set()
    for obj in sorted({m[2] for m in ms}):
        mine = [m for m in ms if m[2] == obj]
        if sum(m[7] for m in mine) > 1500:
            continue  # 捨てる柱
        seam, speeds = [], set()
        peak = max(m[0] for m in mine)
        for h in sorted({m[0] for m in mine if 3 < m[0] < peak - 2 * 0.2}):  # 最後の 1〜2 層は、平らな上面の先の面取りの角
            wall = [m for m in mine if m[0] == h and m[1] in ("Outer wall", "Overhang wall")]  # 橋渡しの所も同じ線の続き
            front = min(min(m[4], m[6]) for m in wall)
            starts = [b for a, b in zip([None] + wall, wall) if a is None or (a[5], a[6]) != (b[3], b[4])]
            mid = (min(m[3] for m in wall) + max(m[3] for m in wall)) / 2
            # F・J の溝（幅 1.2、深さ 0.4）の中の隅に来る継ぎ目は、平らな面には出ないので数えない
            seam += [m[4] - front for m in starts if not (abs(m[3] - mid) < 0.9 and m[4] - front > 0.2)]
            speeds |= {round(math.hypot(m[5] - m[3], m[6] - m[4]) / m[8]) for m in wall if max(m[4], m[6]) - front < 0.05 and abs(m[5] - m[3]) > 5}
        seams.append(min(seam)); rates |= speeds
        assert min(seam) > 0.3, "継ぎ目が上面にある"
    print(f"  キー {len(seams)} 個: 継ぎ目から上面まで最小 {min(seams):.2f} mm、上面の線の速さ {sorted(rates)} mm/s")
    return ms, flow, len({m[2] for m in ms}), rates


def main():
    args = sys.argv[1:]
    option = lambda name, default: int(args.pop(args.index(name) + 1)) if name in args else default
    standing, angle = option("--upright", 0), option("--angle", 90)
    for colour in [a for a in args if not a.startswith("--")] or COLOURS:
        kind = "upright" if angle == 90 else f"tilt{angle}"
        name = f"keycaps-{standing}-{kind}-{colour}.3mf" if standing else f"keycaps-2-tilt-{colour}.3mf"
        out = (OUT.parent if standing >= 40 else OUT) / name
        build(out, colour, standing, angle)
        _, flow, n, rates = report(out)
        if standing:
            assert rates == {60}, rates
            assert n == standing + 1 and flow >= MIN_FLOW, (n, flow)
            if angle == 90:
                ensure("upright", out)      # 刷られる形で、爪の掛かりと当たりを見る


if __name__ == "__main__":
    main()
