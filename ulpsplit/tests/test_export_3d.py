import json
from pathlib import Path

import numpy as np
import pytest

from gen_case import foot_proud
from export_3d import carry_matrix, carry_y_offset, ipad_outline, stack_matrix, typing_matrix
from outline import inner_area
from parts import load_parts

DATA = Path(__file__).resolve().parent.parent / "data"
PARTS = load_parts(DATA / "parts.json")
IW, _ = inner_area(PARTS, "rotated")
WALL = PARTS["case"]["wall_t"]
from contour import back_wall_t  # noqa: E402

JOINT_Y = -back_wall_t(PARTS)


def _apply(m, p):
    return (np.array(m) @ np.array([*p, 1.0]))[:3]


@pytest.mark.parametrize("side", ["left", "right"])
def test_carry_is_a_rotation_not_a_mirror(side):
    m = np.array(carry_matrix(side, PARTS))
    assert np.linalg.det(m[:3, :3]) == pytest.approx(1.0)


@pytest.mark.parametrize("side", ["left", "right"])
def test_carry_puts_joint_on_center_line_and_keys_face_out(side):
    m = carry_matrix(side, PARTS)
    a = _apply(m, (10.0, JOINT_Y, 0.0))
    b = _apply(m, (120.0, JOINT_Y, 0.0))
    assert a[0] == pytest.approx(0.0) and b[0] == pytest.approx(0.0)  # 奥の面が中心線 X = 0
    bottom = _apply(m, (60.0, 40.0, 0.0))
    top = _apply(m, (60.0, 40.0, 5.0))
    assert top[2] > bottom[2]  # キーは外（上）を向く
    assert bottom[2] == pytest.approx(PARTS["ipad"]["t"] + PARTS["film"]["t"] + foot_proud(PARTS))  # 底のパッドが画面に触れる


def test_carry_halves_on_opposite_sides():
    l = _apply(carry_matrix("left", PARTS), (60.0, 40.0, 0.0))
    r = _apply(carry_matrix("right", PARTS), (60.0, 40.0, 0.0))
    assert l[0] * r[0] < 0  # 中心線の両側
    assert l[1] == pytest.approx(r[1], abs=IW)  # 同じ帯に並ぶ


@pytest.fixture(scope="module")
def outlines():
    from contour import contour
    from layout import generate
    from matrix import assign
    from netlist import board_items

    params = json.loads((DATA / "layout_params.json").read_text())
    keys = assign(generate(params, PARTS, "left"))
    return {side: contour(board_items(side, keys, PARTS), PARTS, side)["outer"] for side in ("left", "right")}


def test_typing_halves_apart(outlines):
    left_x = outlines["left"].bounding_box().max.X
    right_x = outlines["right"].bounding_box().min.X
    left_edge = _apply(typing_matrix("left", outlines["left"]), (left_x, 0, 0))
    right_edge = _apply(typing_matrix("right", outlines["right"]), (right_x, 0, 0))
    assert left_edge[0] == pytest.approx(-25.0)
    assert right_edge[0] == pytest.approx(25.0)


def test_joined_case_fits_within_ipad_rounded_outline(outlines):
    from build123d import Kind, Pos, Rot, offset

    y_offset = carry_y_offset(PARTS, outlines["left"])
    # 2026-12-26 に奥の壁を 1.4 mm 厚くして、つないだ端が iPad の外形から最大 0.07 mm 出る（使う人が了承した）
    ipad_inner = offset(ipad_outline(PARTS), 0.08, kind=Kind.ARC)
    for side, face in outlines.items():
        matrix = carry_matrix(side, PARTS, y_offset)
        applied = Pos(matrix[0][3], matrix[1][3]) * Rot(0, 0, 90 if side == "left" else -90) * face
        assert (applied - ipad_inner).area < 1e-5


@pytest.mark.parametrize("side", ["left", "right"])
def test_stack_is_a_rotation_not_a_mirror(side):
    m = np.array(stack_matrix(side, PARTS))
    assert np.linalg.det(m[:3, :3]) == pytest.approx(1.0)


def test_stack_puts_bottoms_together_with_the_feet_gap():
    """左はキーが上、右はキーが下。ボトムプレートの下面どうしの間はゴム足 2 つ分。"""
    lz = _apply(stack_matrix("left", PARTS), (0, 0, 0))[2]
    rz = _apply(stack_matrix("right", PARTS), (0, 0, 0))[2]
    assert lz - rz == pytest.approx(2 * foot_proud(PARTS))
    assert _apply(stack_matrix("left", PARTS), (0, 0, 5))[2] > lz
    assert _apply(stack_matrix("right", PARTS), (0, 0, 5))[2] < rz
