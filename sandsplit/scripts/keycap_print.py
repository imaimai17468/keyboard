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

    def __init__(self, shape):
        self.shape = shape
        self.k = C.sculpted(shape)
        zr = 180.0 if shape.right_higher() else 0.0
        self.R = _rot_y(P.TILT_ANGLE) @ _rot_z(zr)
        mr = self.k.rotate([0, 0, zr]).rotate([0, P.TILT_ANGLE, 0])
        bb = mr.bounding_box()
        self.off = np.array([128 - (bb[0] + bb[3]) / 2, 128 - (bb[1] + bb[4]) / 2, -bb[2]])
        self.m = mr.translate([-(bb[0] + bb[3]) / 2, -(bb[1] + bb[4]) / 2, -bb[2]])   # 原点のまわりに置いた形（3MF に書く）

    def to_key(self, p):
        """板の上の点（n × 3）を使う向きの点に戻す。"""
        return (np.atleast_2d(p) - self.off) @ self.R


def support_contacts(text, pose):
    """スライスした G-code のサポートの線の点（板の上の位置）を使う向きの形の座標に戻し、形に触れる点を、
    使う向きの形の面（キートップ、外の側面、軸、そのほかの空洞の中）に分けて数える。ブリムの線の数も返す。"""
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
            if cur and "E" in v and float(v["E"]) > 0 and ("X" in v or "Y" in v) and abs(x - 128) < 20:
                if cur.startswith("Support"):
                    pts.append((x, y, z))
                brim += cur == "Brim"
    if not pts:
        return {"キートップ": 0, "外の側面": 0, "板に着く面": 0, "軸": 0, "そのほか": 0}, brim, 0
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
    seat = ~top & ~stem & (nn @ n_seat > 0.98) & (cp[:, 2] < P.SEAT_CHAMFER + 0.2)
    side = ~top & ~stem & ~seat & ((nn[:, 0] * cp[:, 0] + nn[:, 1] * cp[:, 1]) > 0) & (np.abs(nn[:, 2]) < 0.9)
    rest = ~top & ~stem & ~seat & ~side
    return ({"キートップ": int(top.sum()), "外の側面": int(side.sum()), "板に着く面": int(seat.sum()), "軸": int(stem.sum()),
             "そのほか": int(rest.sum())}, brim, len(pts))


def tilt_slice(pose, name, out):
    """斜めの版の 3MF を out/<name> に書き、Bambu Studio の CLI でスライスして確かめる。サポートが形に触れる点を数え、
    キートップか外の側面に触れたら NG（跡が見える所）。サポートとブリムがあること、刷る時間と材料の重さも出す。"""
    from tools.print import bambu3mf
    from tools.print.slice import BAMBU

    out.mkdir(parents=True, exist_ok=True)
    path = bambu3mf.write(out / name, [(Path(name).stem, _Tess(pose.m), (128, 128), {}), leveling_pad()], filament=FILAMENT,
                          plate_name="keycap tilt", process=dict(SMOOTH, **P.TILT_SUPPORT, **P.TILT_BRIM), print_preset=P.SMOOTH_PRINT_PRESET)
    with tempfile.TemporaryDirectory() as d:
        subprocess.run([BAMBU, "--slice", "0", "--outputdir", d, str(path)], capture_output=True)
        g = next(Path(d).glob("*.gcode"), None)
        text = g.read_text() if g else ""
    if not text:
        print(f"{name}: スライスに失敗した → NG")
        return False
    cnt, brim, n_sup = support_contacts(text, pose)
    tm = re.search(r"; total estimated time: ([^;\n]+)", text)
    wt = re.search(r"; total filament weight \[g\] : ([\d.]+)", text)
    ok = cnt["キートップ"] == 0 and cnt["外の側面"] == 0 and n_sup > 0 and brim > 0
    print(f"{name}: サポート {P.TILT_SUPPORT.get('support_type')}（触れる点 " + "、".join(f"{k} {v}" for k, v in cnt.items())
          + f"）、ブリム {'あり' if brim else 'なし'}、刷る時間 {tm.group(1).strip() if tm else '不明'}、{wt.group(1) if wt else '?'} g"
          + f" → {'OK' if ok else 'NG'}")
    return ok
