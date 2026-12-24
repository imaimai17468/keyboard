"""組み立てた完成図を Blender（Cycles）で写真に近い画像にする。

使い方（Blender を開かずに動く）:
  /Applications/Blender.app/Contents/MacOS/Blender -b -P ulpsplit/scripts/render_blender.py -- [出力.png] [サンプル数] [解像度の倍率] [overview|close|switch|side] [濁り] [room|studio] [typing|carry] [clear|black]
3D 表示と同じ build/viewer/ の STL と scene.json（打つときの配置）を読む。先に export_3d.py を動かしておく。
トップケース・ボトムプレート・キーキャップは透明 PETG を FDM で刷ったもの（すりガラスのような半透明）として描き、
側面に 0.2 mm の層の筋、天面にテクスチャー PEI の細かいでこぼこを付ける。
XIAO・スイッチ・電池は 3D 表示用の箱ではなく、ここで細かい形（基板、シールド、USB-C、端子、リード線など）を作る。
配置は typing（打つとき）が標準で、carry にすると横につないで iPad mini の画面に載せる（side の画角で厚みが分かる）。iPad mini もここで細かい形を作る。
背景は room（部屋の木の机と窓の光。反射が目立たない）が標準で、studio にすると前の黒い机と小さな照明になる。
XIAO と電池は寸法を parts.json に合わせ、色と細部はよくある見た目で描いた近似。スイッチは Kailh の 3D データ（pg1316s_step_to_stl.py で STL にする）を使う。
"""
import json
import math
import sys
from pathlib import Path

import bmesh
import bpy
from mathutils import Matrix, Vector

ROOT = Path(__file__).resolve().parent.parent
VIEWER = ROOT / "build/viewer"
argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT = Path(argv[0]) if argv else ROOT / "build/render/ulpsplit.png"
SAMPLES = int(argv[1]) if len(argv) > 1 else 256
SCALE = float(argv[2]) if len(argv) > 2 else 1.0  # 解像度の倍率（試しに小さく出すとき）
VIEW = argv[3] if len(argv) > 3 else "overview"  # close は左手の XIAO の角に寄る
HAZE = float(argv[4]) if len(argv) > 4 else 200.0  # 中の濁りの強さ。60 で弱く、800 でほぼ乳白色
ROOM = (argv[5] if len(argv) > 5 else "room") == "room"  # room: 部屋の木の机と窓の光。studio: 黒い机と小さな照明
POSE = argv[6] if len(argv) > 6 else "typing"  # typing: 打つときの配置。carry: 横につないで iPad mini の画面に載せる
FIL = argv[7] if len(argv) > 7 else "clear"  # clear: 透明 PETG。black: トップケース・ボトムプレート・キーキャップを黒 PETG にする

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene


def principled(name, color, rough=0.5, metal=0.0, trans=0.0, ior=1.5, coat=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    b.inputs["Base Color"].default_value = (*color, 1)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    b.inputs["IOR"].default_value = ior
    for key in ("Transmission Weight", "Transmission"):
        if key in b.inputs:
            b.inputs[key].default_value = trans
    for key in ("Coat Weight", "Clearcoat"):
        if key in b.inputs:
            b.inputs[key].default_value = coat
    return m


def frosted_petg(name, rough, layers=True):
    """FDM の透明 PETG。光は通すが、層の筋と表面のでこぼこで散って、すりガラスのようになる。
    物体の座標は mm（STL のまま、配置の行列で m に縮める）なので、テクスチャーの大きさは mm で考える。"""
    if FIL == "black":  # 黒 PETG は光を通さない。つやは少しあり、層の筋が光の当たり方で見える
        m = principled(name, (0.012, 0.012, 0.013), rough=rough + 0.05, ior=1.57)
        next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED").inputs["Specular IOR Level"].default_value = 0.3
    else:
        m = principled(name, (0.93, 0.97, 0.98), rough=rough, trans=1.0, ior=1.57)
    nt = m.node_tree
    b = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    tc = nt.nodes.new("ShaderNodeTexCoord")
    geo = nt.nodes.new("ShaderNodeNewGeometry")
    # 側面: Z 方向に 0.2 mm ごとの筋（Wave の帯は 1 周期 = 2π / (20 × Scale)）
    wave = nt.nodes.new("ShaderNodeTexWave")
    wave.wave_type = "BANDS"
    wave.bands_direction = "Z"
    wave.wave_profile = "SIN"
    wave.inputs["Scale"].default_value = 2 * math.pi / (20 * 0.2)
    wave.inputs["Distortion"].default_value = 0.0
    nt.links.new(tc.outputs["Object"], wave.inputs["Vector"])
    # 天面: テクスチャー PEI を写した 0.3 mm くらいの細かいでこぼこ
    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 3.0
    noise.inputs["Detail"].default_value = 4.0
    nt.links.new(tc.outputs["Object"], noise.inputs["Vector"])
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(geo.outputs["Normal"], sep.inputs["Vector"])
    nz = nt.nodes.new("ShaderNodeMath")
    nz.operation = "ABSOLUTE"
    nt.links.new(sep.outputs["Z"], nz.inputs[0])
    wall = nt.nodes.new("ShaderNodeMath")  # 横を向いた面ほど 1
    wall.operation = "LESS_THAN"
    wall.inputs[1].default_value = 0.6
    nt.links.new(nz.outputs[0], wall.inputs[0])
    top = nt.nodes.new("ShaderNodeMath")  # 上を向いた面
    top.operation = "GREATER_THAN"
    top.inputs[1].default_value = 0.9
    nt.links.new(sep.outputs["Z"], top.inputs[0])
    h1 = nt.nodes.new("ShaderNodeMath")
    h1.operation = "MULTIPLY"
    nt.links.new(wave.outputs["Color"], h1.inputs[0])
    nt.links.new(wall.outputs[0], h1.inputs[1])
    h2 = nt.nodes.new("ShaderNodeMath")
    h2.operation = "MULTIPLY"
    nt.links.new(noise.outputs["Fac"], h2.inputs[0])
    nt.links.new(top.outputs[0], h2.inputs[1])
    h = nt.nodes.new("ShaderNodeMath")
    h.operation = "ADD"
    nt.links.new(h1.outputs[0], h.inputs[0])
    nt.links.new(h2.outputs[0], h.inputs[1])
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 1.0 if layers else 0.0
    bump.inputs["Distance"].default_value = 0.00006  # 世界の座標（m）で 0.06 mm
    nt.links.new(h.outputs[0], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], b.inputs["Normal"])
    # 中の濁り: 100% 充填でも線と線の境目が光を散らすので、中身を白い霧のように散らす（HAZE は 1 m あたり）
    vol = nt.nodes.new("ShaderNodeVolumeScatter")
    vol.inputs["Color"].default_value = (0.95, 0.97, 0.98, 1)
    vol.inputs["Density"].default_value = HAZE
    out = next(n for n in nt.nodes if n.type == "OUTPUT_MATERIAL")
    if FIL != "black":
        nt.links.new(vol.outputs[0], out.inputs["Volume"])
    return m


MATS = {
    "case": frosted_petg("PETG cover", 0.45),
    "plate": frosted_petg("PETG plate", 0.5),
    "keycap": frosted_petg("PETG keycap", 0.45),
    "pcb": principled("PCB white", (0.88, 0.88, 0.85), rough=0.35, coat=0.3),
    "switch": principled("PG1316S", (0.12, 0.12, 0.13), rough=0.45),
    "xiao": principled("XIAO", (0.55, 0.56, 0.58), rough=0.25, metal=0.9),
    "battery": principled("LiPo", (0.70, 0.71, 0.72), rough=0.3, metal=0.8),
    "foot": principled("rubber", (0.06, 0.06, 0.06), rough=0.8),
    "magnet": principled("magnet", (0.7, 0.71, 0.72), rough=0.2, metal=1.0),
    "screw": principled("screw black", (0.03, 0.03, 0.03), rough=0.35, metal=0.8),
    "insert": principled("brass", (0.8, 0.6, 0.3), rough=0.3, metal=1.0),
    "xiao_pcb": principled("XIAO PCB", (0.03, 0.05, 0.14), rough=0.3, coat=0.4),
    "shield": principled("shield", (0.78, 0.79, 0.80), rough=0.22, metal=1.0),
    "gold": principled("gold", (0.95, 0.75, 0.35), rough=0.2, metal=1.0),
    "usb": principled("USB-C shell", (0.85, 0.86, 0.87), rough=0.15, metal=1.0),
    "hole": principled("dark", (0.01, 0.01, 0.01), rough=0.6),
    "chip": principled("chip", (0.04, 0.04, 0.045), rough=0.35),
    "button": principled("button", (0.9, 0.9, 0.88), rough=0.4),
    "sw_metal": principled("PG1316S metal", (0.80, 0.81, 0.82), rough=0.22, metal=1.0),
    "sw_clear": principled("PG1316S clear", (0.95, 0.97, 0.98), rough=0.08, trans=1.0, ior=1.5),
    "sw_base": principled("PG1316S base", (0.08, 0.08, 0.085), rough=0.4),
    "sw_stem": principled("PG1316S stem", (0.55, 0.56, 0.58), rough=0.35),
    "pouch": principled("LiPo pouch", (0.80, 0.81, 0.83), rough=0.28, metal=0.9),
    "kapton": principled("kapton", (0.95, 0.62, 0.12), rough=0.25, trans=0.3, coat=0.5),
    "wire_red": principled("wire red", (0.6, 0.03, 0.02), rough=0.35),
    "wire_black": principled("wire black", (0.02, 0.02, 0.02), rough=0.35),
    "solder": principled("solder", (0.75, 0.76, 0.78), rough=0.15, metal=1.0),
}


def mat_for(asset):
    for key, m in (("case_", "case"), ("plate_left", "plate"), ("plate_right", "plate"), ("keycap", "keycap"),
                   ("pcb_", "pcb"), ("switch", "switch"), ("xiao", "xiao"), ("battery", "battery"),
                   ("plate_foot", "foot"), ("plate_magnet", "magnet"), ("magnet_side", "magnet"),
                   ("screw_insert", "insert"), ("screw", "screw")):
        if asset.startswith(key):
            return MATS[m]
    return MATS["pcb"]


meshes = {}


class Part:
    """bmesh に角を丸めた箱や円柱を足していき、材質ごとに番号を振って 1 つのメッシュにする（座標は mm）。"""

    def __init__(self, name):
        self.name = name
        self.bm = bmesh.new()
        self.mats = []

    def _slot(self, key):
        if key not in self.mats:
            self.mats.append(key)
        return self.mats.index(key)

    def _tag(self, geom, key, smooth=False):
        idx = self._slot(key)
        for f in [g for g in geom if isinstance(g, bmesh.types.BMFace)]:
            f.material_index = idx
            f.smooth = smooth

    def box(self, key, cx, cy, cz, sx, sy, sz, bevel=0.0):
        """中心 (cx, cy, cz)、大きさ (sx, sy, sz) の箱。"""
        tmp = bmesh.new()
        bmesh.ops.create_cube(tmp, size=1.0)
        bmesh.ops.scale(tmp, vec=(sx, sy, sz), verts=tmp.verts)
        if bevel > 0:
            bmesh.ops.bevel(tmp, geom=list(tmp.edges), offset=min(bevel, sx / 2.1, sy / 2.1, sz / 2.1),
                            segments=3, affect="EDGES", profile=0.5)
        bmesh.ops.translate(tmp, vec=(cx, cy, cz), verts=tmp.verts)
        self._merge(tmp, key, smooth=bevel > 0)

    def cyl(self, key, cx, cy, cz, r, h, axis="Z", seg=24):
        tmp = bmesh.new()
        bmesh.ops.create_cone(tmp, cap_ends=True, segments=seg, radius1=r, radius2=r, depth=h)
        if axis == "X":
            bmesh.ops.rotate(tmp, verts=tmp.verts, matrix=Matrix.Rotation(math.pi / 2, 3, "Y"))
        elif axis == "Y":
            bmesh.ops.rotate(tmp, verts=tmp.verts, matrix=Matrix.Rotation(math.pi / 2, 3, "X"))
        bmesh.ops.translate(tmp, vec=(cx, cy, cz), verts=tmp.verts)
        self._merge(tmp, key, smooth=True)

    def tube(self, key, pts, r, seg=10):
        """点の列に沿った丸い線（リード線）。"""
        tmp = bmesh.new()
        rings = []
        for i, p in enumerate(pts):
            p = Vector(p)
            d = (Vector(pts[min(i + 1, len(pts) - 1)]) - Vector(pts[max(i - 1, 0)])).normalized()
            a = d.orthogonal().normalized()
            c = d.cross(a)
            rings.append([tmp.verts.new(p + r * (math.cos(t) * a + math.sin(t) * c))
                          for t in (2 * math.pi * k / seg for k in range(seg))])
        for r0, r1 in zip(rings, rings[1:]):
            for k in range(seg):
                tmp.faces.new((r0[k], r0[(k + 1) % seg], r1[(k + 1) % seg], r1[k]))
        tmp.faces.new(rings[0][::-1])
        tmp.faces.new(rings[-1])
        self._merge(tmp, key, smooth=True)

    def slab(self, key, center, w, h, r, t, edge=0.0, rot=None, seg=16):
        """角の半径 r の角丸長方形 w × h を厚さ t に伸ばした板。edge > 0 なら上下の縁を丸める。
        形は XY、厚さは Z（中心が 0）で作り、rot（3×3）で向きを変えてから center に置く。"""
        tmp = bmesh.new()
        r = min(r, w / 2, h / 2)
        pts = []
        for cx, cy, a0 in ((w / 2 - r, h / 2 - r, 0), (-w / 2 + r, h / 2 - r, 90),
                           (-w / 2 + r, -h / 2 + r, 180), (w / 2 - r, -h / 2 + r, 270)):
            for k in range(seg + 1):
                a = math.radians(a0 + 90 * k / seg)
                pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
        bot = [tmp.verts.new((x, y, -t / 2)) for x, y in pts]
        top = [tmp.verts.new((x, y, t / 2)) for x, y in pts]
        n = len(pts)
        tmp.faces.new(top)
        tmp.faces.new(bot[::-1])
        for k in range(n):
            tmp.faces.new((bot[k], bot[(k + 1) % n], top[(k + 1) % n], top[k]))
        bmesh.ops.remove_doubles(tmp, verts=tmp.verts, dist=1e-5)
        if edge > 0:
            rims = [e for e in tmp.edges if abs(e.verts[0].co.z - e.verts[1].co.z) < 1e-6]
            bmesh.ops.bevel(tmp, geom=rims, offset=min(edge, t / 2.05), segments=4, affect="EDGES", profile=0.5)
        if rot is not None:
            bmesh.ops.rotate(tmp, verts=tmp.verts, matrix=rot)
        bmesh.ops.translate(tmp, vec=center, verts=tmp.verts)
        self._merge(tmp, key, smooth=edge > 0 or r > 0)

    def _merge(self, tmp, key, smooth):
        me = bpy.data.meshes.new("tmp")
        tmp.to_mesh(me)
        tmp.free()
        n0 = len(self.bm.faces)
        self.bm.from_mesh(me)
        bpy.data.meshes.remove(me)
        self.bm.faces.ensure_lookup_table()
        self._tag(self.bm.faces[n0:], key, smooth)

    def mesh(self):
        me = bpy.data.meshes.new(self.name)
        self.bm.to_mesh(me)
        self.bm.free()
        for key in self.mats:
            me.materials.append(MATS[key])
        return me


def xiao_mesh():
    """XIAO nRF52840 Plus。長い辺が x、USB-C が +x。原点は基板の裏の中心（ここを主基板の上面に置く）。"""
    L, W, H = 21.0, 17.8, 4.46
    p = Part("xiao")
    p.box("xiao_pcb", 0, 0, 0.5, L, W, 1.0, bevel=0.3)
    for i in range(7):  # 縁の端子（スルーホールを半分に切った金色の半円）
        x = (i - 3) * 2.54
        for sy in (-1, 1):
            p.cyl("gold", x, sy * (W / 2 - 0.05), 0.5, 0.55, 1.04)
            p.box("gold", x, sy * (W / 2 - 0.7), 1.005, 1.1, 1.4, 0.02)
    p.box("shield", -1.5, 0, 1.0 + 1.13, 14.0, 12.0, 2.26, bevel=0.25)  # nRF52840 の金属のふた
    p.box("shield", -1.5, 0, 3.27, 13.4, 11.4, 0.02)
    # USB-C（口は +x の端から 1.53 mm 外に出る）
    ux = L / 2 + 1.53 - 7.35 / 2
    p.box("usb", ux, 0, 1.0 + 1.63, 7.35, 8.94, 3.26, bevel=1.1)
    p.box("hole", L / 2 + 1.53 - 0.2, 0, 1.0 + 1.63, 0.5, 8.0, 2.4, bevel=0.9)
    p.box("chip", ux - 0.5, 0, 2.63, 3.0, 6.6, 0.7)  # 口の奥の舌
    # リセットとブートのボタン、LED、小さな部品
    for y in (-6.2, 6.2):
        p.box("shield", 4.3, y, 1.35, 2.6, 1.6, 0.7, bevel=0.1)
        p.box("button", 4.3, y, 1.75, 1.2, 0.8, 0.2, bevel=0.05)
    p.box("button", 7.0, -6.9, 1.2, 1.0, 0.8, 0.4)
    for x, y in ((6.5, 5.0), (6.8, -5.0), (-9.2, 6.0), (-9.2, -6.0), (5.8, 7.6)):
        p.box("chip", x, y, 1.2, 1.0, 0.5, 0.4)
    return p.mesh()


PG1316S_REF = ROOT / "build/ref/pg1316s"  # Kailh の STEP（modulo.industries で配布）を部品ごとの STL にしたもの


def switch_mesh():
    """Kailh PG1316S。Kailh の 3D データがあればそれを使う（金属の板 2 枚・底板・ばね・接点と、透明な本体と軸）。
    原点は主基板の上面の中心。無いときは箱で近似する。"""
    parts = [("sw_metal", PG1316S_REF / "pg1316s_metal.stl"), ("sw_clear", PG1316S_REF / "pg1316s_clear.stl")]
    if all(f.exists() for _, f in parts):
        bm = bmesh.new()
        keys = []
        for key, f in parts:
            bpy.ops.wm.stl_import(filepath=str(f))
            ob = bpy.context.selected_objects[0]
            n0 = len(bm.faces)
            bm.from_mesh(ob.data)
            bpy.data.objects.remove(ob)
            bm.faces.ensure_lookup_table()
            for fa in bm.faces[n0:]:
                fa.material_index = len(keys)
            keys.append(key)
        me = bpy.data.meshes.new("switch")
        bm.to_mesh(me)
        bm.free()
        for key in keys:
            me.materials.append(MATS[key])
        return me
    return switch_box_mesh()


def switch_box_mesh():
    """Kailh PG1316S（13.5 × 13.0、基板から 3.4 mm）。原点は主基板の上面の中心。"""
    w, d, h = 13.5, 13.0, 3.4
    p = Part("switch")
    p.box("sw_base", 0, 0, 0.2, w, d, 0.4, bevel=0.3)  # 基板に載る薄い台
    p.box("sw_base", 0, 0, 1.2, w - 1.4, d - 1.4, 1.6, bevel=0.3)  # 箱
    p.box("sw_base", 0, 0, h - 0.42, w, d * 0.74, 0.85, bevel=0.25)  # キャップをつかむ上の板
    p.box("sw_stem", 0, 0, h - 0.6, w * 0.5, d * 0.5, 1.2, bevel=0.3)  # 動く軸
    p.box("hole", 0, 0, h + 0.005, 2.4, 0.9, 0.02)  # 軸の十字の穴
    p.box("hole", 0, 0, h + 0.005, 0.9, 2.4, 0.02)
    for sx in (-1, 1):  # 端子（脚）
        p.box("solder", sx * (w / 2 + 0.25), 3.5 * sx, 0.15, 0.9, 1.6, 0.3)
    return p.mesh()


def battery_mesh(pad_dir):
    """HXJN 302035（20 × 36 × 3 mm）。原点は電池の真ん中の下（ボトムプレートの上面に置く）。
    リード線は奥（-y）の端から出て、主基板の BT1（電池の切り欠きの外 2.5 mm、pad_dir の側）に付ける。"""
    w, l, t = 20.0, 36.0, 3.0
    p = Part("battery")
    p.box("pouch", 0, 2.2, t / 2, w, l - 4.4, t, bevel=0.9)  # アルミのパウチ
    p.box("pouch", 0, -l / 2 + 3.4, 0.6, w - 0.6, 2.4, 0.25, bevel=0.1)  # 封の耳
    p.box("kapton", 0, -l / 2 + 1.6, 1.0, w - 3.0, 3.2, 1.8, bevel=0.5)  # 保護基板を巻いたテープ
    # リード線: 赤（BAT+、BT1 の 1）と黒（GND、2）。パッドは y = 奥の端 + 2.0 と + 4.54、主基板の上面は z = 1.3
    pz = 1.3
    px = pad_dir * (w / 2 + 0.5 + 2.5)
    for key, pad_y, x0 in (("wire_red", -l / 2 + 2.0, pad_dir * 3.0), ("wire_black", -l / 2 + 4.54, pad_dir * 1.0)):
        pts = [(x0, -l / 2 + 0.2, 1.0), (x0, -l / 2 - 1.2, 1.2), (x0 + pad_dir * 3, -l / 2 - 2.0, 2.0),
               (px - pad_dir * 3, pad_y - 1.8, pz + 1.1), (px - pad_dir * 0.8, pad_y, pz + 0.8), (px, pad_y, pz + 0.2)]
        p.tube(key, pts, 0.45)
        p.cyl("solder", px, pad_y, pz + 0.25, 0.9, 0.5)
    return p.mesh()


def detailed(asset, side):
    key = f"{asset}_{side}" if asset == "battery" else asset
    if key not in meshes:
        meshes[key] = {"xiao": xiao_mesh, "switch": switch_mesh}.get(asset, lambda: battery_mesh(
            1 if side == "left" else -1))()
    return meshes[key]


def mesh(asset):
    if asset not in meshes:
        bpy.ops.wm.stl_import(filepath=str(VIEWER / f"{asset}.stl"))
        ob = bpy.context.selected_objects[0]
        ob.data.name = asset
        for p in ob.data.polygons:
            p.use_smooth = False
        meshes[asset] = ob.data
        bpy.data.objects.remove(ob)
    return meshes[asset]


data = json.loads((VIEWER / "scene.json").read_text())
S = Matrix.Scale(0.001, 4)  # mm → m
lo, hi = Vector((1e9,) * 3), Vector((-1e9,) * 3)
for side, half in data["halves"].items():
    T = Matrix(half[POSE])
    for i, p in enumerate(half["parts"]):
        a = p["asset"]
        me = detailed(a, side) if a in ("xiao", "switch", "battery") else mesh(a)
        ob = bpy.data.objects.new(f"{side}_{a}_{i}", me)
        ob.matrix_world = S @ T @ Matrix(p["m"])
        if not ob.data.materials:  # 同じ形の部品は 1 つのメッシュを共有する
            ob.data.materials.append(mat_for(p["asset"]))
        scene.collection.objects.link(ob)
        for c in ob.bound_box:
            w = ob.matrix_world @ Vector(c)
            lo = Vector(map(min, lo, w))
            hi = Vector(map(max, hi, w))

def ipad_mesh():
    """iPad mini 第 6 世代（スペースグレイ、ケースなし、画面にフィルム、画面は消えている）。中心が原点、底が z = 0。
    外形と厚さは parts.json、画面の大きさは 8.3 インチ（2266 × 1488）から出した値。
    ボタン・スピーカー・USB-C・前のカメラの位置は Apple の写真から読んだ近似。長辺が X で、縦に持つときの上が -X。"""
    ip = {k: v["value"] for k, v in json.loads((ROOT / "data/parts.json").read_text())["ipad"].items()
          if isinstance(v, dict) and "value" in v}
    W, H, R, T = max(ip["w"], ip["h"]), min(ip["w"], ip["h"]), ip["corner_r"], ip["t"]
    MATS.setdefault("ipad_alu", principled("iPad aluminium", (0.30, 0.30, 0.32), rough=0.38, metal=1.0))
    # フィルムは反射の少ない（つや消しに近い）ものとして、ガラスの面のつやを落とす
    MATS.setdefault("ipad_glass", principled("iPad glass + film", (0.004, 0.004, 0.005), rough=0.35))
    MATS.setdefault("ipad_display", principled("iPad display (off)", (0.010, 0.011, 0.013), rough=0.35))
    for k in ("ipad_glass", "ipad_display"):
        next(n for n in MATS[k].node_tree.nodes if n.type == "BSDF_PRINCIPLED").inputs["Specular IOR Level"].default_value = 0.25
    to_x = Matrix(((0, 0, 1), (1, 0, 0), (0, 1, 0)))  # 形の XY を側面の YZ に、厚さを X に向ける
    pt = Part("ipad")
    glass_t = 0.7
    pt.slab("ipad_alu", (0, 0, (T - 0.5) / 2), W, H, R, T - 0.5, edge=1.0)  # アルミの本体: 平らな側面、丸めた縁
    pt.slab("ipad_glass", (0, 0, T - glass_t / 2), W - 0.6, H - 0.6, R - 0.3, glass_t, edge=0.3)  # 前面のガラス
    dw = 210.8 * 2266 / math.hypot(2266, 1488)  # 8.3 インチの対角から、画面の幅と高さ
    dh = dw * 1488 / 2266
    pt.slab("ipad_display", (0, 0, T + 0.005), dw, dh, 9.0, 0.01)  # 消えた画面（縁より少しだけ明るい黒）
    pt.cyl("hole", -(dw / 2 + (W - dw) / 4), 0, T + 0.012, 1.1, 0.01)  # 前のカメラ（縦に持つときの上の縁）
    pt.cyl("chip", -(dw / 2 + (W - dw) / 4), 0, T + 0.01, 1.7, 0.01)
    zc = (T - 0.5) / 2
    # 縦に持つときの下（+X）: USB-C とスピーカーの穴
    pt.slab("usb", (W / 2 + 0.01, 0, zc), 8.9, 3.2, 1.6, 0.3, rot=to_x)
    pt.slab("hole", (W / 2 + 0.06, 0, zc), 8.2, 2.5, 1.25, 0.3, rot=to_x)
    for sx in (1, -1):  # スピーカーは上下の短い辺の両方、USB-C（や上のボタン）をはさんで左右に
        for side in (1, -1):
            for k in range(7):
                pt.cyl("hole", sx * (W / 2 + 0.02), side * (22 + 3.0 * k), zc, 0.55, 0.3, axis="X", seg=12)
    # 縦に持つときの上（-X）: 右の角寄りにトップボタン（Touch ID）、その隣に音量ボタン 2 つ
    pt.slab("ipad_alu", (-W / 2 - 0.25, H / 2 - 24, zc), 20.0, 2.6, 1.3, 0.7, edge=0.2, rot=to_x)
    for y in (H / 2 - 44, H / 2 - 57):
        pt.slab("ipad_alu", (-W / 2 - 0.25, y, zc), 10.0, 2.6, 1.3, 0.7, edge=0.2, rot=to_x)
    return pt.mesh()


if POSE == "carry":  # 横につないだ左右を iPad mini の画面（フィルム）に載せる
    body = bpy.data.objects.new("ipad", ipad_mesh())
    body.matrix_world = S
    scene.collection.objects.link(body)
    for c in body.bound_box:
        w = body.matrix_world @ Vector(c)
        lo = Vector(map(min, lo, w))
        hi = Vector(map(max, hi, w))

center = (lo + hi) / 2
size = hi - lo
floor_z = lo.z

def wood(name):
    """オーク色の木の天板。木目は X 方向に流れる（X に引き伸ばしたノイズに、細い筋と大きな色むらを足す）。
    机の座標は m。"""
    m = principled(name, (0.3, 0.17, 0.08), rough=0.6)
    nt = m.node_tree
    b = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    b.inputs["Specular IOR Level"].default_value = 0.3
    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping")  # X に長く伸ばす
    mp.inputs["Scale"].default_value = (0.03, 1.0, 1.0)
    nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])
    wave = nt.nodes.new("ShaderNodeTexNoise")  # 木目: X に強く引き伸ばしたノイズ。間隔が不ぞろいの筋になる
    wave.inputs["Scale"].default_value = 45.0
    wave.inputs["Detail"].default_value = 10.0
    wave.inputs["Roughness"].default_value = 0.65
    wave.inputs["Distortion"].default_value = 0.3
    nt.links.new(mp.outputs["Vector"], wave.inputs["Vector"])
    mp2 = nt.nodes.new("ShaderNodeMapping")  # 細い筋: X にさらに長く
    mp2.inputs["Scale"].default_value = (0.02, 1.0, 1.0)
    nt.links.new(tc.outputs["Object"], mp2.inputs["Vector"])
    fine = nt.nodes.new("ShaderNodeTexNoise")
    fine.inputs["Scale"].default_value = 900.0
    fine.inputs["Detail"].default_value = 2.0
    nt.links.new(mp2.outputs["Vector"], fine.inputs["Vector"])
    mix = nt.nodes.new("ShaderNodeMath")
    mix.operation = "MULTIPLY_ADD"  # 年輪 × 0.7 ＋ 細い筋 × 0.3 は下で ramp に通す
    mix.inputs[1].default_value = 0.7
    nt.links.new(wave.outputs["Fac"], mix.inputs[0])
    fine_w = nt.nodes.new("ShaderNodeMath")
    fine_w.operation = "MULTIPLY"
    fine_w.inputs[1].default_value = 0.3
    nt.links.new(fine.outputs["Fac"], fine_w.inputs[0])
    nt.links.new(fine_w.outputs[0], mix.inputs[2])
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.35  # 明るい地に、濃い筋が細く入る
    ramp.color_ramp.elements[0].color = (0.30, 0.17, 0.08, 1)
    ramp.color_ramp.elements[1].position = 0.75
    ramp.color_ramp.elements[1].color = (0.17, 0.09, 0.04, 1)
    nt.links.new(mix.outputs[0], ramp.inputs["Fac"])
    patch = nt.nodes.new("ShaderNodeTexNoise")  # 板ごとの大きな色むら（10 cm くらい）
    patch.inputs["Scale"].default_value = 4.0
    nt.links.new(mp.outputs["Vector"], patch.inputs["Vector"])
    shade = nt.nodes.new("ShaderNodeMix")
    shade.data_type = "RGBA"
    shade.blend_type = "MULTIPLY"
    shade.inputs["Factor"].default_value = 0.35
    nt.links.new(ramp.outputs["Color"], shade.inputs[6])
    nt.links.new(patch.outputs["Color"], shade.inputs[7])
    nt.links.new(shade.outputs[2], b.inputs["Base Color"])
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.04
    bump.inputs["Distance"].default_value = 0.0002
    nt.links.new(mix.outputs[0], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], b.inputs["Normal"])
    return m


bpy.ops.mesh.primitive_plane_add(size=3, location=(center.x, center.y, floor_z))
desk = bpy.context.object
if ROOM:  # 部屋の木の机
    desk.data.materials.append(wood("desk oak"))
else:  # 黒に近いマットな板（白い基板と半透明のトップケースが浮かぶように）
    dm = principled("desk", (0.035, 0.035, 0.038), rough=0.85)
    next(n for n in dm.node_tree.nodes if n.type == "BSDF_PRINCIPLED").inputs["Specular IOR Level"].default_value = 0.25
    desk.data.materials.append(dm)

world = bpy.data.worlds.new("world")
scene.world = world
world.use_nodes = True
bg = next(n for n in world.node_tree.nodes if n.type == "BACKGROUND")


def area(name, loc, power, size_m, color=(1, 1, 1), size_y=None):
    l = bpy.data.lights.new(name, "AREA")
    l.energy = power
    if size_y:
        l.shape = "RECTANGLE"
        l.size, l.size_y = size_m, size_y
    else:
        l.size = size_m
    l.color = color
    o = bpy.data.objects.new(name, l)
    o.location = loc
    d = center - Vector(loc)
    o.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
    scene.collection.objects.link(o)


if ROOM:
    # 光: 左奥の大きな窓 1 つと、部屋の壁から返るやわらかい光。光る面が大きいほど、
    # トップケースやキャップに映る光の点が広く薄くなって、反射が目立たなくなる
    bg.inputs["Color"].default_value = (0.95, 0.9, 0.82, 1)
    bg.inputs["Strength"].default_value = 0.3
    area("window", (center.x - 1.0, center.y - 0.1, floor_z + 0.8), 160, 1.6, (1.0, 0.97, 0.92), size_y=1.2)
    # 奥の壁（ぼけて写る、明るい生成り色）
    bpy.ops.mesh.primitive_plane_add(size=3, location=(center.x, center.y - 0.45, floor_z + 1.0),
                                     rotation=(math.pi / 2, 0, 0))
    wall_ob = bpy.context.object
    wall_ob.data.materials.append(principled("wall", (0.75, 0.72, 0.66), rough=0.9))
else:
    # 光: 大きな面光源 2 つ ＋ 弱い環境光
    bg.inputs["Color"].default_value = (0.85, 0.87, 0.9, 1)
    bg.inputs["Strength"].default_value = 0.05
    area("key", (center.x - 0.3, center.y + 0.3, floor_z + 0.4), 14, 0.5, (1.0, 0.96, 0.9))
    area("rim", (center.x + 0.2, center.y - 0.4, floor_z + 0.15), 10, 0.3, (0.85, 0.92, 1.0))
    area("top", (center.x, center.y, floor_z + 0.6), 3, 0.8)

# カメラ: overview は使う人の側（+Y。y が小さい方が USB-C のある奥）の斜め上から全体を、
# close は左手の XIAO の角を奥の斜め上から寄って見る（層の筋、XIAO、USB-C が見える）
cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
scene.collection.objects.link(cam)
cam.data.dof.use_dof = True
if VIEW == "switch":  # 左手のキーキャップを外して、スイッチに寄る
    for o in [o for o in scene.collection.objects if o.name.startswith("left_keycap")]:
        bpy.data.objects.remove(o)
    sws = [o for o in scene.collection.objects if o.name.startswith("left_switch")]
    mid = sum((o.matrix_world.translation for o in sws), Vector()) / len(sws)
    sws.sort(key=lambda o: (o.matrix_world.translation - mid).length)
    target = sws[0].matrix_world.translation + Vector((0.0, 0.0, 0.002))
    cam.data.lens = 85
    cam.data.dof.aperture_fstop = 11
    cam.location = target + Vector((-0.07, 0.10, 0.12))
elif VIEW == "side":  # 厚みが分かるように、手前の長い辺の斜め横から低い角度で見る
    target = center + Vector((0.0, 0.0, -size.z * 0.1))
    cam.data.lens = 85
    cam.data.dof.aperture_fstop = 16
    dist = max(size.x, size.y) * 3.1
    cam.location = center + Vector((dist * 0.42, dist * 0.87, dist * 0.2))
elif VIEW == "close":
    xi = next(o for o in scene.collection.objects if o.name.startswith("left_xiao"))
    target = xi.matrix_world.translation + Vector((0.0, 0.004, 0.0))
    cam.data.lens = 90
    cam.data.dof.aperture_fstop = 5.6
    cam.location = target + Vector((-0.09, -0.11, 0.075))
else:
    target = center
    cam.data.lens = 70
    cam.data.dof.aperture_fstop = 8
    dist = max(size.x, size.y) * 2.4
    cam.location = center + Vector((-dist * 0.18, dist * 0.8, dist * 0.5))
cam.rotation_euler = (target - cam.location).to_track_quat("-Z", "Y").to_euler()
cam.data.dof.focus_distance = (target - cam.location).length
scene.camera = cam

scene.render.engine = "CYCLES"
scene.cycles.samples = SAMPLES
scene.cycles.use_denoising = True
scene.cycles.max_bounces = 16
scene.cycles.transmission_bounces = 16
scene.cycles.transparent_max_bounces = 16
scene.cycles.volume_bounces = 4
try:
    prefs = bpy.context.preferences.addons["cycles"].preferences
    prefs.compute_device_type = "METAL"
    prefs.get_devices()
    for d in prefs.devices:
        d.use = True
    scene.cycles.device = "GPU"
except Exception as e:  # GPU が使えなければ CPU
    print("GPU not used:", e)
scene.render.resolution_x = int(1800 * SCALE)
scene.render.resolution_y = int(1100 * SCALE)
scene.view_settings.view_transform = "AgX"
try:
    scene.view_settings.look = "AgX - Medium High Contrast"
except TypeError:
    pass
OUT.parent.mkdir(parents=True, exist_ok=True)
scene.render.filepath = str(OUT)
bpy.ops.render.render(write_still=True)
print("wrote", OUT)
