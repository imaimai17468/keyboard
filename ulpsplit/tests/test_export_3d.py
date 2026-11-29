import json
from pathlib import Path

import numpy as np
import pytest

from export_3d import carry_matrix, typing_matrix
from outline import inner_area
from parts import load_parts

DATA = Path(__file__).resolve().parent.parent / "data"
PARTS = load_parts(DATA / "parts.json")
IW, _ = inner_area(PARTS, "rotated")
WALL = PARTS["case"]["wall_t"]
JOINT_Y = -(WALL + 2.4)


def _apply(m, p):
    return (np.array(m) @ np.array([*p, 1.0]))[:3]


@pytest.mark.parametrize("side", ["left", "right"])
def test_carry_is_a_rotation_not_a_mirror(side):
    m = np.array(carry_matrix(side, PARTS))
    assert np.linalg.det(m[:3, :3]) == pytest.approx(1.0)


@pytest.mark.parametrize("side", ["left", "right"])
def test_carry_puts_joint_on_center_line_and_keys_face_down(side):
    from gen_case import case_height
    h = case_height(PARTS)
    m = carry_matrix(side, PARTS)
    a = _apply(m, (10.0, JOINT_Y, 0.0))
    b = _apply(m, (120.0, JOINT_Y, 0.0))
    assert a[0] == pytest.approx(0.0) and b[0] == pytest.approx(0.0)  # 奥の面が中心線 X = 0
    top = _apply(m, (60.0, 40.0, h))  # ふちの上端は iPad の画面（フィルム）に触れる
    bottom = _apply(m, (60.0, 40.0, 0.0))
    assert top[2] < bottom[2]
    assert top[2] == pytest.approx(PARTS["ipad"]["t"] + PARTS["film"]["t"])


def test_carry_halves_on_opposite_sides():
    l = _apply(carry_matrix("left", PARTS), (60.0, 40.0, 0.0))
    r = _apply(carry_matrix("right", PARTS), (60.0, 40.0, 0.0))
    assert l[0] > 0 > r[0]
    assert l[1] == pytest.approx(r[1], abs=IW)  # 同じ帯に並ぶ


def test_typing_halves_apart():
    l = _apply(typing_matrix("left", PARTS), (IW, 0.0, 0.0))
    r = _apply(typing_matrix("right", PARTS), (0.0, 0.0, 0.0))
    assert r[0] - l[0] > 30
