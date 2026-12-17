"""キーキャップを斜めに置いた 3MF を書き、Bambu Studio の CLI でスライスして、サポートが見える所に触れないかを確かめる。
physical_ai の gadgets/keycap/export.py（コミット 7eb65c0）の Pose、support_contacts、tilt_slice、leveling_pad と、
gadgets/desk_clamp/ の printout.py・clamp.py のうち使うものを写した。"""
import re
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


# 下の縁にサポートを付けるときの設定。木の形の枝が外の側面に触れたので普通の形にし、壁との横のすき間を広げる。
# 螺旋の外壁は 1 層（0.08 mm）低い所から回り始めるので、サポートの上の面とのすき間を 2 層にして、その上を通らないようにする
RIM_SUPPORT = {"support_type": "normal(auto)", "support_object_xy_distance": "0.65", "support_top_z_distance": "0.16",
               # 1 層目でサポートを形から離し、ブリム（幅 5 mm）を張る場所を空ける。0.2 のままだと 1 個だけの板でブリムが付かなかった
               "support_object_first_layer_gap": "5.5"}
RIM_EDGE = 0.8                       # 外の側面の下の端のうち、下の縁の続きとみなす高さ（使う向き）
RIM_Z = 0.2                          # 下の縁（壁の先の下向きの面）とみなす高さ（使う向き）


def rim_paint(pose):
    """斜めの版の 3MF に書く形（pose.m を板の中心に置いたもの）の三角形のうち、下の縁（使う向きで高さ RIM_Z より下の、
    下向きの面）に当たるものを選ぶ関数。bambu3mf.write の "_paint" に {"paint_supports": rim_paint(pose)} と渡すと、
    そこにだけサポートを強制する（Bambu Studio のサポートを塗る機能）。斜めに刷ると壁の先が支えのないまま上へ伸び、
    弧を描いて曲がってキーキャップがぐらついたので、ここを支える（2026-12-17 に利用者が決めた）。"""
    def f(vv, tt):
        tt = np.asarray(tt)
        q = (np.asarray(vv) + [128.0, 128.0, 0.0] - pose.off) @ pose.R      # 使う向きの点
        n = np.cross(q[tt[:, 1]] - q[tt[:, 0]], q[tt[:, 2]] - q[tt[:, 0]])
        n /= np.linalg.norm(n, axis=1)[:, None] + 1e-12
        c = q[tt].mean(axis=1)
        rim = (n[:, 2] < -0.9) & (c[:, 2] < RIM_Z)
        # 外の側面とキートップ（外向きの面）には付けない: 中心から外へ向く面と、上を向く面
        shell = np.hypot(c[:, 0], c[:, 1]) > 6.0                          # 外の殻（軸と空洞の中の壁は含めない）
        outer = shell & ~rim & ((((n[:, 0] * c[:, 0] + n[:, 1] * c[:, 1]) > 0) & (np.abs(n[:, 2]) < 0.9))
                                | ((n[:, 2] > 0.3) & (c[:, 2] > 2.0)))
        return ["4" if r else ("8" if o else "") for r, o in zip(rim, outer)]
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


def tilt_slice(poses, name, out, labels=None):
    """斜めの版の 3MF を out/<name> に書き、Bambu Studio の CLI でスライスして確かめる。poses は 1 つの Pose か、そのリスト
    （1 枚の板に y の向きに MULTI_PITCH の間隔で並べる）。labels は並べた部品の名前（Bambu Studio の画面に出る）。キーキャップごとに、サポートが形に触れる点を数え、
    キートップか外の側面に触れたら NG（跡が見える所）。サポートとブリムがあること、刷る時間と材料の重さも出す。"""
    from tools.print import bambu3mf
    from tools.print.slice import BAMBU

    poses = poses if isinstance(poses, list) else [poses]
    n, stem = len(poses), Path(name).stem
    centers = [(128.0, 128.0 + (i - (n - 1) / 2) * P.MULTI_PITCH) for i in range(n)]
    labels = labels or ([stem] if n == 1 else [f"{stem}_{i + 1}" for i in range(n)])
    items = [(lb, _Tess(p.m), c, {}) for lb, p, c in zip(labels, poses, centers)]
    out.mkdir(parents=True, exist_ok=True)
    path = bambu3mf.write(out / name, items + [leveling_pad()], filament=FILAMENT,
                          plate_name="keycap tilt", process=dict(SMOOTH, **P.TILT_SUPPORT, **P.TILT_BRIM), print_preset=P.SMOOTH_PRINT_PRESET)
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


# ---- 前にきれいに刷れた板に合わせた版（physical_ai のコミット bce2e58 の both() と keycap_dish_tilt.gcode.3mf） ---------------
# 斜めの部品の形だけを今の形にし、ほかは前と同じにする（利用者が決めた）: 上向きの部品（前と同じ形、data/keycap_dish_ref.stl）を
# 30 mm 離して並べる、刷り方は SMOOTH ＋ 外壁を先に刷る順、サポートは斜めの部品だけ（部品ごとの設定）、ブリムは Bambu の既定、
# 外の面の外壁を部品ごとに螺旋に書き換え、上向きの部品のくぼみはノズルの高さを球面に沿わせる。G-code ごと .gcode.3mf に包む
BOTH_PITCH = 30.0
HELIX_TURNS = 2
HELIX_NOZZLE_R = 0.5
HIT_DEPTH = 0.02
HELIX_JUMP = 1.0          # 外の面の輪がこれ（mm）より大きく変わった層は螺旋にしない（helix_wall.rewrite の jump）
SEAM_CORNER = (0.0, 1.0, 1.0)  # 斜めの版で螺旋の始まり（継ぎ目）を寄せる向き。使う向きの (x, y, z)。奥（+y）で天面の側。
                               # 継ぎ目は、低い層では奥の +x 側の縦の角、高い層では天面の奥の縁に沿う。(-1, 1, 0)（奥の -x 側）に
                               # すると低い層の始まりが下の縁の先（薄い壁の先）になり、そう刷った 2 個のうち 1 個が途中で崩れた
# 上向きの部品のくぼみ（physical_ai bce2e58 の params.py と parts.py の値）
_DISH_TOP, _DISH_EDGE, _DISH_DEPTH, _DISH_HEIGHT = 13.0, 0.3, 1.0, 7.5
_DISH_D = _DISH_TOP - 2 * _DISH_EDGE
_DISH_R = (_DISH_D ** 2 / 4 + _DISH_DEPTH ** 2) / (2 * _DISH_DEPTH)
_DISH_CZ = _DISH_HEIGHT - _DISH_DEPTH + _DISH_R
DISH_REF = Path(__file__).resolve().parent.parent / "data" / "keycap_dish_ref.stl"


def _dish_surface(x, y):
    """上向きの部品の中心からの位置 (x, y) のくぼみの面の高さ。くぼみの外なら None。"""
    r2 = x * x + y * y
    if r2 >= (_DISH_D / 2) ** 2:
        return None
    return _DISH_CZ - (_DISH_R ** 2 - r2) ** 0.5


def _dish_ref():
    import trimesh
    from manifold3d import Manifold, Mesh
    t = trimesh.load(DISH_REF)
    return Manifold(Mesh(vert_properties=np.asarray(t.vertices, np.float32), tri_verts=np.asarray(t.faces, np.uint32)))


def dish_tilt_plate(pose, name, out):
    """前にきれいに刷れた板と、斜めの部品の形だけを変えた板を書く。Bambu Studio で開いても、スライスし直さずにそのまま刷る
    （スライスし直すと螺旋の書き換えが消える）。斜めの部品のサポートの検査と、書き換えた G-code でノズルが斜めの部品の
    刷った所に当たらないことを確かめる。"""
    from tools.print import bambu3mf, gcode_check, helix_wall, zcontour
    from tools.print.slice import BAMBU

    xd, xt = 128 - BOTH_PITCH / 2, 128 + BOTH_PITCH / 2
    on_dish = lambda x, y: abs(x - xd) < 12 and abs(y - 128) < 12    # noqa: E731
    on_tilt = lambda x, y: abs(x - xt) < 12 and abs(y - 128) < 12    # noqa: E731
    items = [("keycap_dish", _Tess(_dish_ref()), (xd, 128), {"enable_support": "0"}),
             (Path(name).name.split(".")[0], _Tess(pose.m), (xt, 128), P.TILT_SUPPORT), leveling_pad()]
    out.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as d:
        base = bambu3mf.write(Path(d) / "plate.3mf", items, filament=FILAMENT, plate_name="keycap dish + tilt",
                              process=dict(SMOOTH, wall_sequence="outer wall/inner wall"), print_preset=P.SMOOTH_PRINT_PRESET)
        subprocess.run([BAMBU, "--slice", "0", "--outputdir", d, "--export-3mf", "sliced.gcode.3mf", str(base)], capture_output=True)
        src = Path(d) / "sliced.gcode.3mf"
        g = next(Path(d).glob("*.gcode"), None)
        if not src.exists() or g is None:
            print(f"{name}: スライスに失敗した → NG")
            return False
        text = g.read_text()
        g1, rep_d = helix_wall.rewrite(text, HELIX_TURNS, region=on_dish)
        g2, rep_t = helix_wall.rewrite(g1, HELIX_TURNS, region=on_tilt)
        new, changed = zcontour.rewrite(g2, lambda x, y: _dish_surface(x - xd, y - 128))
        helix_wall.repack(src, out / name, new)
    hits, _, _ = gcode_check.check(new, HELIX_NOZZLE_R)
    # 0.02 mm（層の 1/4）より浅いものは数えない。今の形では空洞の天井の下で 0.005 mm ほどのものが 6 つ出た（丸めの差）
    hit_t = [h for h in hits if on_tilt(h[0], h[1]) and h[3] - h[2] > HIT_DEPTH]
    cnt, brim, n_sup = support_contacts(text, pose, (xt, 128.0), 12.0)
    tm = re.search(r"; total estimated time: ([^;\n]+)", text)
    ok = (len(rep_d) > 0 and len(rep_t) > 0 and not hit_t and cnt["キートップ"] == 0 and cnt["外の側面"] == 0
          and n_sup > 0 and brim > 0)
    print(f"{name}: 螺旋にした層 上向き {len(rep_d)}・斜め {len(rep_t)}、くぼみで面に沿わせた線 {changed:.0f} mm、"
          f"ノズルが斜めの部品の刷った所に当たる動き {len(hit_t)}、斜めの部品のサポート（触れる点 "
          + "、".join(f"{k} {v}" for k, v in cnt.items()) + f"）、ブリム {'あり' if brim else 'なし'}、"
          f"刷る時間 {tm.group(1).strip() if tm else '不明'}（書き換える前） → {'OK' if ok else 'NG'}")
    return ok


def tilt_helix_plate(poses, name, out, labels=None, rim_support=False):
    """斜めの部品だけを x の向きに BOTH_PITCH の間隔で並べ、前にきれいに刷れた板と同じ刷り方（SMOOTH ＋ 外壁を先に刷る順、
    サポートは部品ごと、ブリムは既定）でスライスし、部品ごとに外の面の外壁を螺旋に書き換えて .gcode.3mf に包む。
    上向きの部品は置かない（利用者が決めた）。並べるのは、1 層の時間を延ばして冷えてから次の層が載るようにするため。
    Bambu Studio でスライスし直さずにそのまま刷る。部品ごとにサポートの検査と、ノズルが刷った所に当たらないことを確かめる。"""
    from tools.print import bambu3mf, gcode_check, helix_wall
    from tools.print.slice import BAMBU

    n = len(poses)
    labels = labels or [f"{Path(name).name.split('.')[0]}_{i + 1}" for i in range(n)]
    xs = [128 + (i - (n - 1) / 2) * BOTH_PITCH for i in range(n)]
    regions = [(lambda x, y, c=c: abs(x - c) < 12 and abs(y - 128) < 12) for c in xs]
    def opts(p):
        o = dict(P.TILT_SUPPORT, **RIM_SUPPORT, _paint={"paint_supports": rim_paint(p)}) if rim_support else dict(P.TILT_SUPPORT)
        return o
    items = [(lb, _Tess(p.m), (c, 128), opts(p)) for lb, p, c in zip(labels, poses, xs)] + [leveling_pad()]
    out.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as d:
        base = bambu3mf.write(Path(d) / "plate.3mf", items, filament=FILAMENT, plate_name="keycap tilt helix",
                              process=dict(SMOOTH, wall_sequence="outer wall/inner wall"), print_preset=P.SMOOTH_PRINT_PRESET)
        subprocess.run([BAMBU, "--slice", "0", "--outputdir", d, "--export-3mf", "sliced.gcode.3mf", str(base)], capture_output=True)
        src = Path(d) / "sliced.gcode.3mf"
        g = next(Path(d).glob("*.gcode"), None)
        if not src.exists() or g is None:
            print(f"{name}: スライスに失敗した → NG")
            return False
        text = g.read_text()
        new, reps, skips = text, [], []
        for reg, p in zip(regions, poses):
            d3 = p.R @ np.array(SEAM_CORNER)
            sk = []
            new, rep = helix_wall.rewrite(new, HELIX_TURNS, region=reg, start_dir=d3[:2], jump=HELIX_JUMP, skipped=sk)
            reps.append(len(rep))
            skips.append(sk)
        helix_wall.repack(src, out / name, new)
    hits, _, _ = gcode_check.check(new, HELIX_NOZZLE_R)
    tm = re.search(r"; total estimated time: ([^;\n]+)", text)
    ok_all = True
    for lb, p, c, reg, nrep, sk in zip(labels, poses, xs, regions, reps, skips):
        hit = [h for h in hits if reg(h[0], h[1]) and h[3] - h[2] > HIT_DEPTH]
        cnt, brim, n_sup = support_contacts(text, p, (c, 128.0), 12.0)
        ok = (nrep > 0 and not hit and cnt["キートップ"] == 0 and cnt["外の側面"] == 0 and n_sup > 0 and brim > 0
              and (cnt["下の縁"] > 0 or not rim_support))
        ok_all = ok_all and ok
        print(f"{name} の {lb}: 螺旋にした層 {nrep}（輪が変わって残した層 {len(sk)}: z {', '.join(f'{z:.2f}' for z in sk)}）、ノズルが刷った所に当たる動き {len(hit)}、サポート（触れる点 "
              + "、".join(f"{k} {v}" for k, v in cnt.items()) + f"）、ブリム {'あり' if brim else 'なし'}、"
              f"刷る時間（板全体）{tm.group(1).strip() if tm else '不明'}（書き換える前） → {'OK' if ok else 'NG'}")
    return ok_all


# 立てて（天面を上にして）刷る版（2026-12-17 に利用者が決めた）。斜めに置くと、断面が U の字から箱に閉じる高さで外壁に線が
# 出て、成功版と同じ並べ方でも今の形では消えなかった。立てると断面はずっと四角の輪なので、外壁の螺旋が素直にかかる
UPRIGHT_SEAM = (-1.0, 1.0)     # 螺旋の始まり（継ぎ目）を寄せる角（xy）。奥の左の角
UPRIGHT_TOP_IN = 5.5           # 天面のうち、ノズルを面に沿わせる範囲（中心から x・y とも、mm）。天面 13 mm の半分から縁の丸み 1 mm を引いた所


# 立てた版で、G-code を書き換えずに設定だけで積層痕を減らすときに足す設定（--fine）
UPRIGHT_FINE = {
    "outer_wall_speed": "25",             # 外壁を遅く（40 → 25 mm/s）。線の太さと位置のむらを減らす
    "outer_wall_acceleration": "500",     # 外壁の加速度（1000 → 500 mm/s²）
    "precise_outer_wall": "1",            # 外壁と内壁の間隔を整え、外壁の線を外の面にそろえる（Bambu の「正確な壁」）
    "slow_down_layer_time": "8",          # 1 層の最短時間（4 → 8 秒）。1 個だけだと上の層が冷え切らず、天面の縁がふくらむ
    "ironing_type": "top",                # 天面のいちばん上の面にアイロンをかける（くぼみの坂の段には効かない）
}


def upright_plate(kws, name, out, labels=None, support=False, contour=False, plain=False, fine=False, pad=True):
    """天面を上にして立てたキーキャップを x の向きに BOTH_PITCH の間隔で並べ、なめらかに刷る版と同じ刷り方（SMOOTH ＋ 外壁を先に刷る順）
    でスライスし、外の面の外壁を螺旋に書き換え、天面の線のノズルの高さを天面の形（keycap_parts.Shape.h）に沿わせて .gcode.3mf に包む。
    スライスする形は天面を層の厚みの半分だけ上げておく（zcontour の前提）。Bambu Studio でスライスし直さずにそのまま刷る。
    contour: 天面を面に沿わせる。既定は沿わせない（形はそのまま、天面は普通の層の段。利用者が決めた）。成功版の上向きの部品で、
    面に沿わせたくぼみの中に段差が出て、今の形でも天面にノズルが刷った所に当たる動きが出るため。
    plain: G-code を書き換えない版。スライスする前のプロジェクトの 3MF（設定入り）をそのまま out/name に書く。Bambu Studio で
    開いて普通にスライスして刷る（螺旋も面に沿わせる書き換えもしない）。検査は CLI でスライスした G-code で行う。"""
    from tools.print import bambu3mf, gcode_check, helix_wall, zcontour
    from tools.print.slice import BAMBU

    n = len(kws)
    labels = labels or [f"{Path(name).name.split('.')[0]}_{i + 1}" for i in range(n)]
    xs = [128 + (i - (n - 1) / 2) * BOTH_PITCH for i in range(n)]
    regions = [(lambda x, y, c=c: abs(x - c) < 12 and abs(y - 128) < 12) for c in xs]
    half = P.SMOOTH_LAYER / 2 if contour else 0.0
    items = []
    for lb, kw, c in zip(labels, kws, xs):
        m = C.sculpted(C.Shape(**dict(kw, height=kw["height"] + half)), seat=0.0)
        items.append((lb, _Tess(m), (c, 128), {"enable_support": "1" if support else "0", "support_type": "tree(auto)", "support_critical_regions_only": "1"}))
    if pad:                                  # レベリングで測る範囲を広げる 1 層の四角（pad=False は外して比べる版）
        items.append(leveling_pad())
    shapes = [C.Shape(**kw) for kw in kws]

    def surface(x, y):
        for c, s in zip(xs, shapes):
            u, v = x - c, y - 128
            if abs(u) < UPRIGHT_TOP_IN and abs(v) < UPRIGHT_TOP_IN:
                return float(s.h(np.array([u]), np.array([v]))[0])
        return None

    out.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as d:
        base = bambu3mf.write(Path(d) / "plate.3mf", items, filament=FILAMENT, plate_name="keycap upright",
                              process=dict(SMOOTH, wall_sequence="outer wall/inner wall", **(UPRIGHT_FINE if fine else {})),
                              print_preset=P.SMOOTH_PRINT_PRESET)
        subprocess.run([BAMBU, "--slice", "0", "--outputdir", d, "--export-3mf", "sliced.gcode.3mf", str(base)], capture_output=True)
        src = Path(d) / "sliced.gcode.3mf"
        g = next(Path(d).glob("*.gcode"), None)
        if not src.exists() or g is None:
            print(f"{name}: スライスに失敗した → NG")
            return False
        text = g.read_text()
        new, reps, skips = text, [], []
        if plain:
            import shutil
            shutil.copy(base, out / name)
            reps, skips, changed = [1] * n, [[] for _ in range(n)], 0.0
        else:
            for reg in regions:
                sk = []
                new, rep = helix_wall.rewrite(new, HELIX_TURNS, region=reg, start_dir=UPRIGHT_SEAM, jump=HELIX_JUMP, skipped=sk)
                reps.append(len(rep))
                skips.append(sk)
            new, changed = zcontour.rewrite(new, surface) if contour else (new, 0.0)
            helix_wall.repack(src, out / name, new)
    hits, _, _ = gcode_check.check(new, HELIX_NOZZLE_R)
    tm = re.search(r"; total estimated time: ([^;\n]+)", text)
    wt = re.search(r"; total filament weight \[g\] : ([\d.]+)", text)
    ok_all = True
    for lb, reg, nrep, sk in zip(labels, regions, reps, skips):
        hit = [h for h in hits if reg(h[0], h[1]) and h[3] - h[2] > HIT_DEPTH]
        ok = nrep > 0 and not hit
        ok_all = ok_all and ok
        what = "G-code は書き換えない" if plain else \
            f"螺旋にした層 {nrep}（輪が変わって残した層 {len(sk)}: z {', '.join(f'{z:.2f}' for z in sk)}）"
        print(f"{name} の {lb}: {what}、ノズルが刷った所に当たる動き {len(hit)} → {'OK' if ok else 'NG'}")
    print(f"{name}: 天面で面に沿わせた線 {changed:.0f} mm、サポート {'あり' if support else 'なし'}、"
          f"刷る時間（板全体）{tm.group(1).strip() if tm else '不明'}（書き換える前）、{wt.group(1) if wt else '?'} g")
    return ok_all
