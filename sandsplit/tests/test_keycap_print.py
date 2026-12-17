import numpy as np

import keycap_params as KP
from keycap_parts import Shape
from keycap_print import Pose, support_contacts


def _gcode(points):
    lines = ["; FEATURE: Support", "G1 X{:.3f} Y{:.3f} Z{:.3f}".format(*points[0])]
    lines += ["G1 X{:.3f} Y{:.3f} Z{:.3f} E0.01".format(*p) for p in points[1:]]
    return "\n".join(lines)


def _on_bed(pose, q):
    return np.atleast_2d(q) @ pose.R.T + pose.off


def test_support_next_to_the_seat_chamfer_is_not_an_outer_side_contact():
    # 面取りした面（板に着く面）の上の点は、外の側面ではなく「板に着く面」に数える
    pose = Pose(Shape(height=10.0, fb="tilted", rim_l=0.6), seat=KP.WALL)
    x = KP.BASE / 2 - KP.WALL / 2
    q = np.array([[x, y, KP.WALL / 2 - 0.05] for y in np.linspace(-4, 4, 5)])
    cnt, _brim, n = support_contacts(_gcode(_on_bed(pose, q)), pose)
    assert n == 4                                  # 1 点目は移動だけ（材料を出さない）
    assert cnt["外の側面"] == 0 and cnt["板に着く面"] >= 3


def test_support_on_a_real_outer_side_is_still_counted():
    pose = Pose(Shape(height=10.0, fb="tilted", rim_l=0.6))
    q = np.array([[-8.0, y, 3.0] for y in np.linspace(-4, 4, 5)])      # 板に着かない側の側面
    cnt, _brim, _n = support_contacts(_gcode(_on_bed(pose, q)), pose)
    assert cnt["外の側面"] >= 3


def test_brim_is_fused_to_the_keycap_on_the_first_layer(tmp_path):
    # 1 層目で、ブリムのいちばん内側の線と本体の外壁の線が、線の幅より近い（溶けてつながる）。
    # すき間 0.1 mm では本体がブリムから外れ、面取りした面だけで板に着いて剥がれた（利用者が刷った L_home）
    import re
    import subprocess

    from keycap_print import tilt_slice
    from tools.print.slice import BAMBU
    from scipy.spatial import cKDTree

    pose = Pose(Shape(height=7.5))
    assert tilt_slice(pose, "brim.3mf", tmp_path)
    out = tmp_path / "g"
    subprocess.run([BAMBU, "--slice", "0", "--outputdir", str(out), str(tmp_path / "brim.3mf")], capture_output=True)
    text = next(out.glob("*.gcode")).read_text()
    first = text[text.index("; CHANGE_LAYER"):]
    first = first[:first.index("; CHANGE_LAYER", 20)]
    cur, x, y, pts = None, 0.0, 0.0, {"Brim": [], "Outer wall": []}
    for line in first.split("\n"):
        if line.startswith("; FEATURE:"):
            cur = line[10:].strip()
        c = line.split(";")[0]
        if c.startswith(("G0", "G1")):
            v = dict(re.findall(r"([XYE])(-?[\d.]+)", c))
            nx, ny = float(v.get("X", x)), float(v.get("Y", y))
            if cur in pts and "E" in v and float(v["E"]) > 0 and abs(nx - 128) < 20:
                for f in np.linspace(0, 1, 8):
                    pts[cur].append((x + (nx - x) * f, y + (ny - y) * f))
            x, y = nx, ny
    d, _ = cKDTree(pts["Brim"]).query(pts["Outer wall"])
    assert np.median(d) <= 0.52                    # 1 層目の線の幅 0.5 mm で触れ合う。すき間 0.1 mm と象の足の補正 0.15 mm では約 0.73 mm


def test_three_keycaps_on_one_plate_are_each_checked(tmp_path, capsys):
    # 1 枚の板に同じ形を 3 つ並べ、1 個ずつサポートの検査をする。1 個だけだと 1 層が約 4 秒で冷え切らず、途中で外れた
    import json
    import zipfile

    from keycap_print import tilt_slice
    poses = [Pose(Shape(height=7.5)) for _ in range(3)]
    assert tilt_slice(poses, "three.3mf", tmp_path)
    out = capsys.readouterr().out
    assert out.count("→ OK") == 3
    z = zipfile.ZipFile(tmp_path / "three.3mf")
    assert sum(n.startswith("3D/Objects/object_") for n in z.namelist()) == 4    # キーキャップ 3 つとレベリングの四角


def test_dish_tilt_plate_matches_the_print_that_worked(tmp_path, capsys):
    # 前にきれいに刷れた板（physical_ai bce2e58 の keycap_dish_tilt.gcode.3mf）と、斜めの部品の形だけを変えた板。
    # 上向きの部品は前と同じ形、刷り方は前と同じ（外壁を先に刷る、サポートは斜めの部品だけ、ブリムは既定）、外の面の外壁を螺旋にする
    import json
    import zipfile

    from keycap_print import dish_tilt_plate
    assert dish_tilt_plate(Pose(Shape(height=7.5)), "dt.gcode.3mf", tmp_path)
    z = zipfile.ZipFile(tmp_path / "dt.gcode.3mf")
    assert "Metadata/plate_1.gcode" in z.namelist()
    cfg = json.loads(z.read("Metadata/project_settings.config"))
    assert cfg["wall_sequence"] == "outer wall/inner wall"
    assert cfg["brim_object_gap"] == "0.1" and cfg["elefant_foot_compensation"] == "0.15"
    assert "→ OK" in capsys.readouterr().out


def test_tilt_helix_plate_two_tilted_keycaps(tmp_path, capsys):
    # 斜めの部品だけを 2 つ並べ、前にきれいに刷れた板と同じ刷り方（外壁を先、ブリムは既定、部品ごとに螺旋）にする
    import json
    import zipfile

    from keycap_print import tilt_helix_plate
    poses = [Pose(Shape(height=7.5)) for _ in range(2)]
    assert tilt_helix_plate(poses, "two.gcode.3mf", tmp_path, labels=["L_home_a", "L_home_b"])
    z = zipfile.ZipFile(tmp_path / "two.gcode.3mf")
    assert "Metadata/plate_1.gcode" in z.namelist()
    cfg = json.loads(z.read("Metadata/project_settings.config"))
    assert cfg["wall_sequence"] == "outer wall/inner wall"
    assert cfg["brim_object_gap"] == "0.1" and cfg["elefant_foot_compensation"] == "0.15"
    assert capsys.readouterr().out.count("→ OK") == 2
