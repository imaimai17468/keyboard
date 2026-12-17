"""tools/print/helix_wall.py の、継ぎ目を角に寄せる start_dir と、輪が急に変わる層を残す jump。"""
import re
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from tools.print import helix_wall  # noqa: E402


def _gcode(shapes):
    """層ごとに、(x0, y0, x1, y1) の四角を (x1, y1) の角から反時計回りに刷る外壁だけの G-code。"""
    out = ["; outer_wall_line_width = 0.42\n; z_hop = 0.4\n; travel_speed = 500\nM83\nG90\n"]
    for k, (x0, y0, x1, y1) in enumerate(shapes):
        z = 0.2 + 0.1 * k
        pts = [(x1, y1), (x0, y1), (x0, y0), (x1, y0), (x1, y1)]
        lines = [f"\n; Z_HEIGHT: {z:.2f}", f"G1 Z{z + 0.4:.2f}", f"G1 X{pts[0][0]} Y{pts[0][1]}", f"G1 Z{z:.2f}",
                 "G1 E.8 F1800", "; FEATURE: Outer wall"]
        lines += [f"G1 X{x} Y{y} E0.5" for x, y in pts[1:]]
        lines += ["; FEATURE: Inner wall", "G1 X0 Y0"]
        out.append("; CHANGE_LAYER" + "\n".join(lines) + "\n")
    return "".join(out)


def _starts(text):
    return [(float(m.group(1)), float(m.group(2))) for m in re.finditer(r"G1 X([-\d.]+) Y([-\d.]+) ; helix start", text)]


def test_start_dir_moves_the_start_to_the_corner():
    text, rep = helix_wall.rewrite(_gcode([(-5, -5, 5, 5)] * 5), 2, start_dir=(-1.0, 1.0), jump=1.0)
    assert len(rep) == 4
    assert all(abs(x + 5) < 0.1 and abs(y - 5) < 0.1 for x, y in _starts(text))


def test_layer_whose_loop_jumps_is_left_as_sliced():
    shapes = [(-5, -5, 5, 5)] * 3 + [(-5, -5, 5, 1)] + [(-5, -5, 5, 5)] * 3
    with pytest.raises(SystemExit):
        helix_wall.rewrite(_gcode(shapes), 2)                     # 前からの動き（jump なし）は、角が動いて止まる
    skipped = []
    text, rep = helix_wall.rewrite(_gcode(shapes), 2, start_dir=(-1.0, -1.0), jump=1.0, skipped=skipped)
    assert skipped == [pytest.approx(0.5), pytest.approx(0.6)]   # 変わった層と、元に戻った層
    assert len(rep) == 4
    layer = text.split("; CHANGE_LAYER")[4]
    assert "helix start" not in layer and "G1 X-5 Y1 E0.5" in layer   # スライサーの外壁のまま


def test_travel_to_the_start_is_lifted_and_pushes_filament_back_only_at_the_start():
    """始まりの角へは、ノズルを持ち上げて動き、角で下ろしてから、スライサーが継ぎ目で押し戻していた材料を押し出す。
    持ち上げずに動くと、前の層の上面との隙間が層の高さしかなく、材料を出せる状態のノズルが前の層の外壁の上をなぞる。"""
    text, _ = helix_wall.rewrite(_gcode([(-5, -5, 5, 5)] * 5), 2, start_dir=(-1.0, 1.0), jump=1.0)
    layer = text.split("; CHANGE_LAYER")[3].split("\n")       # z 0.40 の層（螺旋は z 0.30 から上がる）
    i = next(k for k, ln in enumerate(layer) if "helix start" in ln)
    assert layer[i - 1].startswith("G1 Z0.800")                      # この層の高さ + z_hop まで上げる
    assert layer[i + 1].startswith("G1 Z0.300")                      # 角で、前の層の高さまで下ろす
    assert layer[i + 2].startswith("G1 E0.8")                        # 押し戻していた材料は、下ろしてから押し出す
    assert sum(ln.startswith("G1 E.8") or ln.startswith("G1 E0.8") for ln in layer) == 1
