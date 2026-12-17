"""行・列・親指ごとに天面の形を変えられるキーキャップ（manifold3d）。physical_ai の gadgets/keycap/parts.py（コミット 7eb65c0）の
Shape と sculpted を写した。数字は keycap_params.py。"""
import numpy as np
from manifold3d import Manifold

import keycap_params as P

SEG = 96


# 手前から奥への曲線の例（Karasawa の 4 つの形を参考に、私が決めた数字）。手前の縁、手前と中心の間、中心、中心と奥の間、
# 奥の縁の高さを、中心から測った mm で並べる
FB = {
    "normal": (0.0, 0.0, 0.0, 0.0, 0.0),      # 平ら
    "tilted": (-0.2, -0.15, 0.0, 0.35, 1.0),  # 奥で反り上がる
    "thumb": (-0.8, -0.4, 0.0, 0.4, 0.8),     # 手前が低く、まっすぐ上がる
    "crest": (-1.2, -0.45, 0.0, 0.3, 0.1),    # 奥の手前で一番高くなり、奥の縁で下がる
}


class Shape:
    """行ごとに変える数字。天面の高さは、手前から奥への曲線と左右の曲線を足した 1 つの面で、天面と側面の境目は丸める。
    height: 下の端から天面の中心まで。fb: 手前から奥への曲線（FB の名前か、5 つの高さ）。
    rim_l / rim_r: 左 / 右の縁を上げる高さ（mm）。縁から幅の rim_w の割合の所から上がり始める。両方上げると 1 つのキーの中の
    くぼみに、片方だけなら隣のキー（反対側だけ上げたもの）と合わせて 1 つのくぼみになる。edge_r: 天面と側面の境目の丸みの半径。"""

    def __init__(self, height=P.HEIGHT, fb="normal", rim_l=0.0, rim_r=0.0, rim_w=0.65, edge_r=1.0):
        from scipy.interpolate import CubicSpline
        self.height, self.rim_l, self.rim_r, self.rim_w, self.edge_r = height, rim_l, rim_r, rim_w, edge_r
        self.fb_name = fb if isinstance(fb, str) else "custom"
        self.fb = FB[fb] if isinstance(fb, str) else tuple(fb)
        self._fb = CubicSpline([-1, -0.5, 0, 0.5, 1], self.fb, bc_type="natural")

    def h(self, x, y):
        """天面の中心からの位置 (x, y) の天面の高さ（丸める前）。"""
        hw = P.TOP / 2
        u, v = np.asarray(x) / hw, np.clip(np.asarray(y) / hw, -1.4, 1.4)
        u0 = 1 - self.rim_w
        w = lambda q: np.clip((q - u0) / (1 - u0), 0, None) ** 2   # noqa: E731
        return self.height + self._fb(v) + self.rim_l * w(-u) + self.rim_r * w(u)

    def right_higher(self):
        return self.rim_r > self.rim_l

    def __repr__(self):
        return (f"高さ {self.height:.1f} mm、手前から奥 {self.fb_name} {self.fb}、縁 左 {self.rim_l:.1f} 右 {self.rim_r:.1f} mm")


# 角の丸い四角の輪の点の数（辺ごと、角ごと）。どの輪も同じ並びにして、輪どうしを三角形でつなぐ
_SIDE_N, _ARC_N = 24, 10


def _ring(w, rc):
    """一辺 w、角の丸み rc の四角の輪の点と、内向きの法線（n × 2）。反時計回りで、どの w、rc でも同じ並び。"""
    a = w / 2 - rc
    pts, nrm = [], []
    for k, (cx, cy, ang0) in enumerate([(a, a, 0), (-a, a, 90), (-a, -a, 180), (a, -a, 270)]):
        th = np.radians(ang0 + 90 * np.arange(_ARC_N) / _ARC_N)          # 角の円弧
        for c, s in zip(np.cos(th), np.sin(th)):
            pts.append((cx + rc * c, cy + rc * s)); nrm.append((-c, -s))
        e0 = np.array([cx + rc * np.cos(np.radians(ang0 + 90)), cy + rc * np.sin(np.radians(ang0 + 90))])
        nx, ny = [(-a, a), (-a, -a), (a, -a), (a, a)][k]
        n_out = np.array([np.cos(np.radians(ang0 + 90)), np.sin(np.radians(ang0 + 90))])
        e1 = np.array([nx, ny]) + rc * n_out
        for f in np.arange(_SIDE_N) / _SIDE_N:                            # 次の角までの辺
            pts.append(tuple(e0 + (e1 - e0) * f)); nrm.append(tuple(-n_out))
    return np.array(pts), np.array(nrm)


def _shell(s, base_w, base_z, wall, top_drop, edge_r, z_scale_h):
    """側面（下の端から上へ細る）、天面の縁の丸み、天面（s.h から top_drop 下げた面）で閉じた形を、三角形から作る。
    wall: 外形から内へ入れる幅（外形は 0）。z_scale_h: 側面の細り方を決める高さ（外形が天面の中心の高さで TOP になる）。"""
    def outline(z):
        w = P.BASE - (P.BASE - P.TOP) * z / z_scale_h - 2 * wall
        rc = max(P.CORNER_BASE + (P.CORNER_TOP - P.CORNER_BASE) * z / z_scale_h - wall * 0.5, 0.3)
        return _ring(w, rc)
    hz = lambda q: s.h(q[:, 0], q[:, 1]) - top_drop                       # noqa: E731
    # 縁の丸みは、斜めの側面（垂直から alpha 内へ傾く）に接する円弧にする。垂直な壁に接する 1/4 円にしていたときは、
    # 丸みの始まりで側面が折れ、その上がまっすぐ延ばした線より外へふくらんだ（利用者が形を見て気づいた。2026-12-17）
    alpha = np.arctan((P.BASE - P.TOP) / 2 / z_scale_h)
    ca, sa = np.cos(alpha), np.sin(alpha)
    p0, _ = outline(base_z)
    ze = np.full(len(p0), s.height - top_drop - edge_r)
    for _ in range(6):                                                    # 天面の縁の高さ（丸みの始まり）を、外形と合うまで求める
        pe = np.array([outline(z)[0][i] for i, z in enumerate(ze)])
        ne = np.array([outline(z)[1][i] for i, z in enumerate(ze)])
        q_top = pe + ne * edge_r * ca                                     # 丸みの終わり（天面に水平に入る所）
        ze = hz(q_top) - edge_r * (1 - sa)
    ne = np.array([outline(z)[1][i] for i, z in enumerate(ze)])
    q_top = pe + ne * edge_r * ca
    h_top = hz(q_top)
    rings = [np.c_[p0, np.full(len(p0), base_z)]]
    for t in (0.33, 0.66):
        pz = base_z + (ze - base_z) * t
        rings.append(np.c_[[outline(z)[0][i] for i, z in enumerate(pz)], pz])
    rings.append(np.c_[pe, ze])
    if edge_r > 0:                                                        # 縁の丸み（側面に接する向きから、天面で水平になるまでの円弧）
        for ph in np.linspace(alpha, np.pi / 2, 10)[1:]:
            q = pe + ne * edge_r * (ca - np.cos(ph))
            rings.append(np.c_[q, h_top - edge_r * (1 - np.sin(ph))])
    q0 = rings[-1][:, :2]
    for f in np.linspace(0.92, 0.06, 14):                                 # 天面（中心へ縮めた輪）
        q = q0 * f
        rings.append(np.c_[q, hz(q)])
    n = len(p0)
    verts = np.vstack(rings + [[[0, 0, hz(np.zeros((1, 2)))[0]]], [[0, 0, base_z]]])
    top_c, bot_c = len(verts) - 2, len(verts) - 1
    tris = []
    for r in range(len(rings) - 1):
        a0, b0 = r * n, (r + 1) * n
        for i in range(n):
            j = (i + 1) % n
            tris += [(a0 + i, a0 + j, b0 + j), (a0 + i, b0 + j, b0 + i)]
    last = (len(rings) - 1) * n
    tris += [(last + i, last + (i + 1) % n, top_c) for i in range(n)]
    tris += [((i + 1) % n, i, bot_c) for i in range(n)]
    from manifold3d import Mesh
    m = Manifold(Mesh(vert_properties=verts.astype(np.float32), tri_verts=np.array(tris, dtype=np.uint32)))
    return m if m.volume() > 0 else Manifold(Mesh(vert_properties=verts.astype(np.float32), tri_verts=np.array(tris, dtype=np.uint32)[:, ::-1]))


class _Ceiling:
    """天板の裏の面を作るための形。天面の高さ s.h から、中心からの距離（x・y の大きい方）に比例して下げる（四角すいの山。
    keycap_params.CEIL_DROP、CEIL_HALF）。_shell に top_drop = TOP_T と一緒に渡す。"""

    def __init__(self, s):
        self.s, self.height, self.edge_r = s, s.height, s.edge_r

    def h(self, x, y):
        g = np.clip(np.maximum(np.abs(np.asarray(x, float)), np.abs(np.asarray(y, float))) / P.CEIL_HALF, 0, 1)
        return self.s.h(x, y) - P.CEIL_DROP * g


def sculpted(s=None, stem_d=P.STEM_D, stem_gap=P.STEM_GAP, seat=P.SEAT_CHAMFER):
    """使う向きの、行ごとに天面の形を変えられるキーキャップ（斜めに刷る版）。天面は s.h の面で、側面との境目を s.edge_r で
    丸める。天板の裏は天面を TOP_T 下げた面。側面の壁は外形から WALL 内に入れる。"""
    s = s or Shape()
    outer = _shell(s, P.BASE, 0.0, 0.0, 0.0, s.edge_r, s.height)
    m = outer - _shell(_Ceiling(s), P.BASE, -0.01, P.WALL, P.TOP_T, P.INNER_EDGE_R, s.height)
    # 軸と付け根の 45° の広がり。広がりの下の端は、軸のまわりの天板の裏のいちばん低い所から STEM_FLARE 下にする
    r = stem_d / 2
    th = np.linspace(0, 2 * np.pi, 48, endpoint=False)
    ring = np.c_[np.cos(th), np.sin(th)] * (r + P.STEM_FLARE)
    z_low = float(np.min(s.h(ring[:, 0], ring[:, 1]))) - P.TOP_T         # 十字の溝を通す高さ（山にする前の天板の裏）
    z0 = float(np.min(_Ceiling(s).h(ring[:, 0], ring[:, 1]))) - P.TOP_T - P.STEM_FLARE   # 広がりは山にした天板の裏から
    top = float(np.max(s.h(ring[:, 0], ring[:, 1]))) + 1
    stem = Manifold.cylinder(top - stem_gap, r, r, SEG).translate([0, 0, stem_gap])
    stem += Manifold.cylinder(top - z0, r, r + top - z0, SEG).translate([0, 0, z0])
    m += stem ^ outer
    for a, b in (P.CROSS, P.CROSS[::-1]):
        m -= Manifold.cube([a, b, z_low - stem_gap + 0.1]).translate([-a / 2, -b / 2, stem_gap - 0.1])
    if seat > 0:
        # 下の端の 4 辺を、傾ける角度 TILT_ANGLE で面取りする。斜めに刷るとき、そのうちの 1 辺が板と平行な面になって板に着く
        # （右の縁が高い形は 180° 回して置くので -x の辺、ほかは +x の辺）。4 辺ともそろえて、左右・前後で形を同じにする
        d = (P.BASE / 2 - seat) * np.cos(np.radians(P.TILT_ANGLE))
        cut = Manifold.cube([200, 200, 200], True).translate([100 + d, 0, 0]).rotate([0, P.TILT_ANGLE, 0])
        for zr in (0, 90, 180, 270):
            m -= cut.rotate([0, 0, zr])
    return Manifold.compose([p for p in m.decompose() if p.volume() > 1e-3])
