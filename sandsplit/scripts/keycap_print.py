"""キーキャップを斜めに置いた 3MF を書き、Bambu Studio の CLI でスライスして、サポートが見える所に触れないかを確かめる。
physical_ai の gadgets/keycap/export.py（コミット 7eb65c0）の Pose、support_contacts、tilt_slice、leveling_pad と、
gadgets/desk_clamp/ の printout.py・clamp.py のうち使うものを写した。"""
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np

import keycap_params as P
import keycap_parts as C

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

FILAMENT = "Bambu PLA Basic @BBL P2S"   # 手持ちの材料の設定（利用者が PLA に決めた）

SMOOTH = {"fuzzy_skin": "none", "wall_loops": f"{P.SMOOTH_WALL_LOOPS}", "wall_generator": P.SMOOTH_WALL_GENERATOR,
          "seam_position": P.SMOOTH_SEAM, "outer_wall_speed": f"{P.SMOOTH_OUTER_SPEED}",
          "outer_wall_acceleration": f"{P.SMOOTH_OUTER_ACCEL}", "inner_wall_speed": f"{P.SMOOTH_INNER_SPEED}",
          "reduce_crossing_wall": "1"}   # 移動で外壁の上を通らない


def mesh_arrays(m):
    me = m.to_mesh()
    return np.asarray(me.vert_properties)[:, :3], np.asarray(me.tri_verts)


class _Tess:
    """bambu3mf.write が読む tessellate() を、manifold3d の形に付ける。"""

    class _V:
        __slots__ = ("X", "Y", "Z")

        def __init__(self, p):
            self.X, self.Y, self.Z = (float(c) for c in p)

    def __init__(self, m):
        self.m = m

    def tessellate(self, *_):
        v, t = mesh_arrays(self.m)
        return [self._V(p) for p in v], [tuple(int(i) for i in r) for r in t]


def leveling_pad():
    """刷り始めのレベリングで測る範囲を広げるためだけに、キーキャップから離して置く 1 層だけの四角（3MF の部品の 1 つ）。
    範囲が部品のまわり 18 × 18 mm だけだと、キートップ側に横線の帯が出た（docs/keycap/spec-physical_ai.md の 2026-12-16 の記録）。"""
    from manifold3d import Manifold
    pad = Manifold.cube([P.TRIAL_PAD, P.TRIAL_PAD, 0.2]).translate([-P.TRIAL_PAD / 2, -P.TRIAL_PAD / 2, 0])
    return ("leveling_pad", _Tess(pad), (128 - P.PAD_OFFSET, 128), {})


def _rot_z(deg):
    a = np.radians(deg)
    return np.array([[np.cos(a), -np.sin(a), 0], [np.sin(a), np.cos(a), 0], [0, 0, 1]])


def _rot_y(deg):
    a = np.radians(deg)
    return np.array([[np.cos(a), 0, np.sin(a)], [0, 1, 0], [-np.sin(a), 0, np.cos(a)]])


class Pose:
    """形（parts.Shape）と、板の上の置き方。y のまわりに TILT_ANGLE 傾け、キートップを +x の斜め上に向ける。
    右の縁が左より高い形は、先に z のまわりに 180° 回す（高い縁が板から離れる向きになり、左が高い形と同じ置き方になる。
    回さないと外の側面にサポートが触れた）。板の上の点 p と使う向きの点 q は p = R q + off でつながる
    （板の中心 (128, 128) に置き、いちばん低い所が z = 0）。"""

    def __init__(self, shape, seat=None):
        self.shape = shape
        self.seat = P.SEAT_CHAMFER if seat is None else seat     # 下の端の面取り（keycap_parts.sculpted の seat）
        self.k = C.sculpted(shape, seat=self.seat)
        zr = 180.0 if shape.right_higher() else 0.0
        self.R = _rot_y(P.TILT_ANGLE) @ _rot_z(zr)
        mr = self.k.rotate([0, 0, zr]).rotate([0, P.TILT_ANGLE, 0])
        bb = mr.bounding_box()
        self.off = np.array([128 - (bb[0] + bb[3]) / 2, 128 - (bb[1] + bb[4]) / 2, -bb[2]])
        self.m = mr.translate([-(bb[0] + bb[3]) / 2, -(bb[1] + bb[4]) / 2, -bb[2]])   # 原点のまわりに置いた形（3MF に書く）

    def to_key(self, p):
        """板の上の点（n × 3）を使う向きの点に戻す。"""
        return (np.atleast_2d(p) - self.off) @ self.R


RIM_EDGE = 0.8                       # 外の側面の下の端のうち、下の縁の続きとみなす高さ（使う向き）
RIM_Z = 0.2                          # 下の縁（壁の先の下向きの面）とみなす高さ（使う向き）


def seam_corner_paint(pose):
    """斜めの版の 3MF に書く形の三角形のうち、継ぎ目を置く所（使う向きで奥（+y）の面と +x の側面の縦の角、
    その上は天面の奥の縁）を選ぶ関数。bambu3mf.write の "_paint" に {"paint_seam": seam_corner_paint(pose)} と渡すと、
    継ぎ目をそこに強制する（Bambu Studio の継ぎ目を塗る機能）。傾けて刷ると、継ぎ目（back）が奥の面を斜めに横切って
    線になった（2026-12-18 に利用者が刷った L_home_tilt-fine-nopad-scarf.3mf）。+x の縦の角は板に近い側（低い層）、
    天面の奥の縁は高い層にあたり、つながって 1 本になる。"""
    def f(vv, tt):
        tt = np.asarray(tt)
        q = (np.asarray(vv) + [128.0, 128.0, 0.0] - pose.off) @ pose.R      # 使う向きの点
        n = np.cross(q[tt[:, 1]] - q[tt[:, 0]], q[tt[:, 2]] - q[tt[:, 0]])
        n /= np.linalg.norm(n, axis=1)[:, None] + 1e-12
        c = q[tt].mean(axis=1)
        shell = np.hypot(c[:, 0], c[:, 1]) > 6.0                            # 外の殻（軸と空洞の中の壁は含めない）
        sx = -1.0 if pose.shape.right_higher() else 1.0                     # 180° 回した形では、板に近い縦の角が -x になる
        # 縦の角の丸み: 外向きの x と y の両方を向き、上はあまり向かない（側面は法線が (0, 0.95, 0.32) のように片方だけを向く）
        corner = shell & (sx * n[:, 0] > 0.3) & (n[:, 1] > 0.3) & (n[:, 2] < 0.5)
        # 天面の奥の縁の丸み: 奥と上の両方を向く（側面は上を 0.32 ほど、天面は奥をほとんど向かない）
        top_back = shell & (n[:, 1] > 0.3) & (n[:, 2] > 0.5) & (np.abs(n[:, 0]) < 0.5)
        return ["4" if k else "" for k in corner | top_back]
    return f


def support_contacts(text, pose, center=(128.0, 128.0), half=15.0):
    """スライスした G-code のサポートの線の点（板の上の位置）を使う向きの形の座標に戻し、形に触れる点を、
    使う向きの形の面（キートップ、外の側面、軸、そのほかの空洞の中）に分けて数える。ブリムの線の数も返す。
    板に複数並べたときは、center（置いた所の中心）のまわり（x ±20、y ±half）の線だけを数える。"""
    import trimesh
    from scipy.spatial import cKDTree

    k, s = pose.k, pose.shape
    cur, x, y, z, pts, brim = None, 0.0, 0.0, 0.0, [], 0
    for line in text.split("\n"):
        if line.startswith("; FEATURE:"):
            cur = line[10:].strip()
        code = line.split(";")[0]
        if code.startswith(("G0", "G1")):
            v = dict(re.findall(r"([XYZE])(-?[\d.]+)", code))
            x, y, z = float(v.get("X", x)), float(v.get("Y", y)), float(v.get("Z", z))
            # XY の動きがある線だけ（外壁の刷り始めの押し戻し G1 E は線の種類の印の前に書かれ、前の線の種類に数えてしまう）
            if cur and "E" in v and float(v["E"]) > 0 and ("X" in v or "Y" in v) and abs(x - center[0]) < 20 \
                    and abs(y - center[1]) < half:
                if cur.startswith("Support"):
                    pts.append((x - (center[0] - 128), y - (center[1] - 128), z))   # 板の中心に置いたときの位置に戻す
                brim += cur == "Brim"
    if not pts:
        return {"キートップ": 0, "外の側面": 0, "板に着く面": 0, "下の縁": 0, "軸": 0, "そのほか": 0}, brim, 0
    q = pose.to_key(np.array(pts))
    v, tt = mesh_arrays(k)
    km = trimesh.Trimesh(v, tt, process=False)
    sp, fi = trimesh.sample.sample_surface_even(km, 200000, seed=0)
    dist, ix = cKDTree(sp).query(q)
    near = dist < 0.6                      # 線の中心から形の面まで、サポートと形のすき間（0.2 mm）と線の幅の半分ほど
    cp, nn = sp[ix[near]], km.face_normals[fi[ix[near]]]
    r = np.hypot(cp[:, 0], cp[:, 1])
    top = (cp[:, 2] > s.h(cp[:, 0], cp[:, 1]) - s.edge_r - 0.1) & (nn[:, 2] > 0.3)   # 天面と縁の丸み
    stem = ~top & (r < P.STEM_D / 2 + P.STEM_FLARE + 0.6)
    # 下の端の辺の面取り（板に着く面。keycap_parts.sculpted の seat）。スイッチに付けると見えないので、外の側面に数えない
    a = np.radians(P.TILT_ANGLE)
    n_seat = np.array([(-1 if s.right_higher() else 1) * np.sin(a), 0.0, -np.cos(a)])
    seat = ~top & ~stem & (nn @ n_seat > 0.98) & (cp[:, 2] < pose.seat + 0.2) if pose.seat > 0 else np.zeros(len(cp), bool)
    side = ~top & ~stem & ~seat & ((nn[:, 0] * cp[:, 0] + nn[:, 1] * cp[:, 1]) > 0) & (np.abs(nn[:, 2]) < 0.9)
    # 下の縁（使う向きで高さ 0 の、下向きの面。壁の先）。スイッチに付けると見えない
    rim = ~top & ~stem & ~seat & ~side & (nn[:, 2] < -0.9) & (cp[:, 2] < RIM_Z)
    # 外の側面の下の端（高さ RIM_EDGE まで）は、下の縁との境目で、スイッチに付けるとほぼ見えない。下の縁に数える（利用者が決めた）
    edge = side & (cp[:, 2] < RIM_EDGE)
    rim, side = rim | edge, side & ~edge
    rest = ~top & ~stem & ~seat & ~side & ~rim
    return ({"キートップ": int(top.sum()), "外の側面": int(side.sum()), "板に着く面": int(seat.sum()), "下の縁": int(rim.sum()),
             "軸": int(stem.sum()), "そのほか": int(rest.sum())}, brim, len(pts))


def tilt_slice(poses, name, out, labels=None, process=None, pad=True, seam_corner=False):
    """斜めの版の 3MF を out/<name> に書き、Bambu Studio の CLI でスライスして確かめる。poses は 1 つの Pose か、そのリスト
    （1 枚の板に y の向きに MULTI_PITCH の間隔で並べる）。labels は並べた部品の名前（Bambu Studio の画面に出る）。キーキャップごとに、サポートが形に触れる点を数え、
    キートップか外の側面に触れたら NG（跡が見える所）。サポートとブリムがあること、刷る時間と材料の重さも出す。
    process: 刷り方の設定に足す上書き（立てた版の fine やスカーフ）。pad=False でレベリングの四角を置かない。
    seam_corner: 継ぎ目を奥の縦の角と天面の奥の縁に塗る（seam_corner_paint）。"""
    from tools.print import bambu3mf
    from tools.print.slice import BAMBU

    poses = poses if isinstance(poses, list) else [poses]
    n, stem = len(poses), Path(name).stem
    centers = [(128.0, 128.0 + (i - (n - 1) / 2) * P.MULTI_PITCH) for i in range(n)]
    labels = labels or ([stem] if n == 1 else [f"{stem}_{i + 1}" for i in range(n)])
    items = [(lb, _Tess(p.m), c, {"_paint": {"paint_seam": seam_corner_paint(p)}} if seam_corner else {})
             for lb, p, c in zip(labels, poses, centers)]
    out.mkdir(parents=True, exist_ok=True)
    path = bambu3mf.write(out / name, items + ([leveling_pad()] if pad else []), filament=FILAMENT, plate_name="keycap tilt",
                          process=dict(SMOOTH, **P.TILT_SUPPORT, **P.TILT_BRIM, **(process or {})), print_preset=P.SMOOTH_PRINT_PRESET)
    with tempfile.TemporaryDirectory() as d:
        subprocess.run([BAMBU, "--slice", "0", "--outputdir", d, str(path)], capture_output=True)
        g = next(Path(d).glob("*.gcode"), None)
        text = g.read_text() if g else ""
    if not text:
        print(f"{name}: スライスに失敗した → NG")
        return False
    tm = re.search(r"; total estimated time: ([^;\n]+)", text)
    wt = re.search(r"; total filament weight \[g\] : ([\d.]+)", text)
    ok_all = True
    for i, (p, c) in enumerate(zip(poses, centers)):
        cnt, brim, n_sup = support_contacts(text, p, c, P.MULTI_PITCH / 2)
        ok = cnt["キートップ"] == 0 and cnt["外の側面"] == 0 and n_sup > 0 and brim > 0
        ok_all = ok_all and ok
        label = name if n == 1 else f"{name} の {labels[i]}"
        print(f"{label}: サポート {P.TILT_SUPPORT.get('support_type')}（触れる点 " + "、".join(f"{k} {v}" for k, v in cnt.items())
              + f"）、ブリム {'あり' if brim else 'なし'}、刷る時間（板全体）{tm.group(1).strip() if tm else '不明'}、"
              + f"{wt.group(1) if wt else '?'} g → {'OK' if ok else 'NG'}")
    return ok_all


# 立てて（天面を上にして）刷る版（2026-12-17 に利用者が決めた）。斜めに置くと、断面が U の字から箱に閉じる高さで外壁に線が
# 出て、成功版と同じ並べ方でも今の形では消えなかった。G-code は書き換えない（2026-12-18 に利用者が決めた）
BOTH_PITCH = 30.0              # 並べる間隔（x の向き、mm）


# 立てた版で、G-code を書き換えずに設定だけで積層痕を減らすときに足す設定（--fine）
UPRIGHT_FINE = {
    "outer_wall_speed": "25",             # 外壁を遅く（40 → 25 mm/s）。線の太さと位置のむらを減らす
    "outer_wall_acceleration": "500",     # 外壁の加速度（1000 → 500 mm/s²）
    "precise_outer_wall": "1",            # 外壁と内壁の間隔を整え、外壁の線を外の面にそろえる（Bambu の「正確な壁」）
    "slow_down_layer_time": "8",          # 1 層の最短時間（4 → 8 秒）。1 個だけだと上の層が冷え切らず、天面の縁がふくらむ
    "ironing_type": "top",                # 天面のいちばん上の面にアイロンをかける（くぼみの坂の段には効かない）
}


# 継ぎ目をスカーフにする設定（--scarf）。外壁の刷り始めと刷り終わりを、高さを少しずつ変えながら重ねてつなぎ、継ぎ目の縦線を
# 目立ちにくくする。刷り方の設定だけでは G-code に入らず、材料の設定を上書きする設定が要る（physical_ai で確かめた）。
# 「形を見てかけるか決める」（seam_slope_conditional）は切る。角が丸いこの形では、角の判定（scarf_angle_threshold）でかからない
UPRIGHT_SCARF = {"seam_slope_type": "external", "override_filament_scarf_seam_setting": "1", "seam_slope_conditional": "0"}


def upright_plate(kws, name, out, labels=None, support=False, fine=False, pad=True, scarf=False):
    """天面を上にして立てたキーキャップを x の向きに BOTH_PITCH の間隔で並べ、なめらかに刷る版と同じ刷り方（SMOOTH ＋ 外壁を先に刷る順）
    の設定を入れた、スライスする前のプロジェクトの 3MF を out/name に書く。Bambu Studio で開いて普通にスライスして刷る。
    CLI でもスライスして、刷る時間と材料の量（スカーフのときはかかった層の数）を出す。"""
    from tools.print import bambu3mf
    from tools.print.slice import BAMBU

    n = len(kws)
    labels = labels or [f"{Path(name).name.split('.')[0]}_{i + 1}" for i in range(n)]
    xs = [128 + (i - (n - 1) / 2) * BOTH_PITCH for i in range(n)]
    items = []
    for lb, kw, c in zip(labels, kws, xs):
        m = C.sculpted(C.Shape(**kw), seat=0.0)
        items.append((lb, _Tess(m), (c, 128), {"enable_support": "1" if support else "0", "support_type": "tree(auto)", "support_critical_regions_only": "1"}))
    if pad:                                  # レベリングで測る範囲を広げる 1 層の四角（pad=False は外して比べる版）
        items.append(leveling_pad())

    out.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as d:
        base = bambu3mf.write(Path(d) / "plate.3mf", items, filament=FILAMENT, plate_name="keycap upright",
                              process=dict(SMOOTH, wall_sequence="outer wall/inner wall", **(UPRIGHT_FINE if fine else {}),
                                           **(UPRIGHT_SCARF if scarf else {})),
                              print_preset=P.SMOOTH_PRINT_PRESET)
        subprocess.run([BAMBU, "--slice", "0", "--outputdir", d, "--export-3mf", "sliced.gcode.3mf", str(base)], capture_output=True)
        g = next(Path(d).glob("*.gcode"), None)
        if g is None:
            print(f"{name}: スライスに失敗した → NG")
            return False
        text = g.read_text()
        shutil.copy(base, out / name)
    if scarf:     # スカーフがかかると、外壁の刷り始めで Z を少しずつ変える線が入る
        n_scarf = len(re.findall(r"; FEATURE: Outer wall\n(?:[^;\n]*\n){0,6}?G1 [^\n]*Z[\d.]+[^\n]*E", text))
        print(f"{name}: 外壁の刷り始めで高さを変える所 {n_scarf} 層")
    tm = re.search(r"; total estimated time: ([^;\n]+)", text)
    wt = re.search(r"; total filament weight \[g\] : ([\d.]+)", text)
    print(f"{name}: {', '.join(labels)}、サポート {'あり' if support else 'なし'}、"
          f"刷る時間（板全体）{tm.group(1).strip() if tm else '不明'}、{wt.group(1) if wt else '?'} g → OK")
    return True
