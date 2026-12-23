"""組み立てた完成図を Blender（Cycles）で写真に近い画像にする。

使い方（Blender を開かずに動く）:
  /Applications/Blender.app/Contents/MacOS/Blender -b -P ulpsplit/scripts/render_blender.py -- [出力.png] [サンプル数]
3D 表示と同じ build/viewer/ の STL と scene.json（打つときの配置）を読む。先に export_3d.py を動かしておく。
カバー・底板・キーキャップは透明 PETG を FDM で刷ったもの（すりガラスのような半透明）として描く。
"""
import json
import math
import sys
from pathlib import Path

import bpy
from mathutils import Matrix, Vector

ROOT = Path(__file__).resolve().parent.parent
VIEWER = ROOT / "build/viewer"
argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT = Path(argv[0]) if argv else ROOT / "build/render/ulpsplit.png"
SAMPLES = int(argv[1]) if len(argv) > 1 else 256
SCALE = float(argv[2]) if len(argv) > 2 else 1.0  # 解像度の倍率（試しに小さく出すとき）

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


def frosted_petg(name, rough):
    """FDM の透明 PETG: 光は通すが、層の筋で散ってすりガラスのようになる。"""
    # 0.2 mm の層の筋は画面の 1 画素より細いので、凹凸ではなく粗さで散らす
    m = principled(name, (0.93, 0.97, 0.98), rough=rough, trans=1.0, ior=1.57)
    return m


MATS = {
    "case": frosted_petg("PETG cover", 0.32),
    "plate": frosted_petg("PETG plate", 0.38),
    "keycap": frosted_petg("PETG keycap", 0.28),
    "pcb": principled("PCB white", (0.88, 0.88, 0.85), rough=0.35, coat=0.3),
    "switch": principled("PG1316S", (0.12, 0.12, 0.13), rough=0.45),
    "xiao": principled("XIAO", (0.55, 0.56, 0.58), rough=0.25, metal=0.9),
    "battery": principled("LiPo", (0.70, 0.71, 0.72), rough=0.3, metal=0.8),
    "foot": principled("rubber", (0.06, 0.06, 0.06), rough=0.8),
    "magnet": principled("magnet", (0.7, 0.71, 0.72), rough=0.2, metal=1.0),
    "screw": principled("screw black", (0.03, 0.03, 0.03), rough=0.35, metal=0.8),
    "insert": principled("brass", (0.8, 0.6, 0.3), rough=0.3, metal=1.0),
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
    T = Matrix(half["typing"])
    for i, p in enumerate(half["parts"]):
        ob = bpy.data.objects.new(f"{side}_{p['asset']}_{i}", mesh(p["asset"]))
        ob.matrix_world = S @ T @ Matrix(p["m"])
        if not ob.data.materials:  # 同じ形の部品は 1 つのメッシュを共有する
            ob.data.materials.append(mat_for(p["asset"]))
        scene.collection.objects.link(ob)
        for c in ob.bound_box:
            w = ob.matrix_world @ Vector(c)
            lo = Vector(map(min, lo, w))
            hi = Vector(map(max, hi, w))

center = (lo + hi) / 2
size = hi - lo
floor_z = lo.z

# 机: 黒に近いマットな板（白い基板と半透明のカバーが浮かぶように）
bpy.ops.mesh.primitive_plane_add(size=3, location=(center.x, center.y, floor_z))
desk = bpy.context.object
dm = principled("desk", (0.035, 0.035, 0.038), rough=0.85)
next(n for n in dm.node_tree.nodes if n.type == "BSDF_PRINCIPLED").inputs["Specular IOR Level"].default_value = 0.25
desk.data.materials.append(dm)

# 光: 大きな面光源 2 つ ＋ 弱い環境光
world = bpy.data.worlds.new("world")
scene.world = world
world.use_nodes = True
bg = next(n for n in world.node_tree.nodes if n.type == "BACKGROUND")
bg.inputs["Color"].default_value = (0.85, 0.87, 0.9, 1)
bg.inputs["Strength"].default_value = 0.05


def area(name, loc, power, size_m, color=(1, 1, 1)):
    l = bpy.data.lights.new(name, "AREA")
    l.energy = power
    l.size = size_m
    l.color = color
    o = bpy.data.objects.new(name, l)
    o.location = loc
    d = center - Vector(loc)
    o.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
    scene.collection.objects.link(o)


area("key", (center.x - 0.3, center.y + 0.3, floor_z + 0.4), 14, 0.5, (1.0, 0.96, 0.9))
area("rim", (center.x + 0.2, center.y - 0.4, floor_z + 0.15), 10, 0.3, (0.85, 0.92, 1.0))
area("top", (center.x, center.y, floor_z + 0.6), 3, 0.8)

# カメラ: 使う人の側（+Y。y が小さい方が USB-C のある奥）の斜め上から
cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
scene.collection.objects.link(cam)
cam.data.lens = 70
cam.data.dof.use_dof = True
cam.data.dof.aperture_fstop = 8
dist = max(size.x, size.y) * 2.4
cam.location = center + Vector((-dist * 0.18, dist * 0.8, dist * 0.5))
cam.rotation_euler = (center - cam.location).to_track_quat("-Z", "Y").to_euler()
cam.data.dof.focus_distance = (center - cam.location).length
scene.camera = cam

scene.render.engine = "CYCLES"
scene.cycles.samples = SAMPLES
scene.cycles.use_denoising = True
scene.cycles.max_bounces = 16
scene.cycles.transmission_bounces = 16
scene.cycles.transparent_max_bounces = 16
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
