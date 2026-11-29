import json
from pathlib import Path

import pytest
from build123d import Face, offset, Kind

from contour import contour, face_from_points, polygon_points
from layout import generate, keycap_corners
from matrix import assign
from netlist import SW_FP_D, SW_FP_W, XIAO_COPPER_HALF_Y, XIAO_L, XIAO_USB_MM, board_items, rect_poly
from outline import inner_area
from parts import load_parts

DATA = Path(__file__).resolve().parent.parent / "data"
PARTS = load_parts(DATA / "parts.json")
LEFT = assign(generate(json.loads((DATA / "layout_params.json").read_text()), PARTS, "left"))
IW, ID = inner_area(PARTS, "rotated")
C = PARTS["case"]["joint_clear"]


@pytest.fixture(scope="module")
def shapes():
    return {s: contour(board_items(s, LEFT, PARTS), PARTS, s) for s in ("left", "right")}


def _inside(inner: Face, outer: Face, tol=1e-3) -> bool:
    return (inner - outer).area < tol


@pytest.mark.parametrize("side", ["left", "right"])
def test_keycaps_inside_cavity_with_clearance(shapes, side):
    it = board_items(side, LEFT, PARTS)
    for s in it["switches"]:
        cap = offset(face_from_points(keycap_corners(s, PARTS)), C - 0.01, kind=Kind.ARC)
        assert _inside(cap, shapes[side]["cavity"])


@pytest.mark.parametrize("side", ["left", "right"])
def test_switch_copper_inside_pcb(shapes, side):
    it = board_items(side, LEFT, PARTS)
    for s in it["switches"]:
        fp = offset(face_from_points(rect_poly(s["x_mm"], s["y_mm"], SW_FP_W, SW_FP_D, s["rot_deg"])), 0.49,
                    kind=Kind.ARC)
        assert _inside(fp, shapes[side]["pcb"])


@pytest.mark.parametrize("side", ["left", "right"])
def test_battery_in_cavity_not_under_pcb(shapes, side):
    bx0, by0, bx1, by1 = board_items(side, LEFT, PARTS)["battery"]
    batt = face_from_points([(bx0, by0), (bx1, by0), (bx1, by1), (bx0, by1)])
    assert _inside(batt, shapes[side]["cavity"])
    over = batt & shapes[side]["pcb"]
    assert over is None or over.area < 1e-3


@pytest.mark.parametrize("side", ["left", "right"])
def test_usb_wall_at_receptacle(shapes, side):
    """USB-C の口の先（x = iw、右手側は 0）が、空洞の外の端にある（壁が口のすぐ前に来る）。"""
    bb = shapes[side]["cavity"].bounding_box()
    if side == "left":
        assert bb.max.X == pytest.approx(IW, abs=0.01)
    else:
        assert bb.min.X == pytest.approx(0.0, abs=0.01)


@pytest.mark.parametrize("side", ["left", "right"])
def test_back_edge_straight(shapes, side):
    bb = shapes[side]["cavity"].bounding_box()
    assert bb.min.Y == pytest.approx(0.0, abs=0.01)
    back = [p for p in polygon_points(shapes[side]["cavity"], 0.5) if p[1] < 0.05]
    xs = sorted(x for x, _ in back)
    assert xs[-1] - xs[0] > 0.9 * (bb.max.X - bb.min.X)  # 奥の辺は全幅でまっすぐ


def test_follows_keys_and_saves_area(shapes):
    rect = (IW + 2 * PARTS["case"]["wall_t"]) * (ID + 2 * PARTS["case"]["wall_t"] + 2.4)
    assert shapes["left"]["outer"].area < 0.85 * rect


def test_fits_inside_ipad_half(shapes):
    bb = shapes["left"]["outer"].bounding_box()
    assert bb.size.X <= min(PARTS["ipad"]["w"], PARTS["ipad"]["h"]) + 1e-6
    assert bb.size.Y <= max(PARTS["ipad"]["w"], PARTS["ipad"]["h"]) / 2 + 1e-6


def _hull_area(pts):
    pts = sorted(set(pts))
    cross = lambda o, a, b: (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])  # noqa: E731
    lo, hi = [], []
    for p in pts:
        while len(lo) >= 2 and cross(lo[-2], lo[-1], p) <= 0:
            lo.pop()
        lo.append(p)
    for p in reversed(pts):
        while len(hi) >= 2 and cross(hi[-2], hi[-1], p) <= 0:
            hi.pop()
        hi.append(p)
    h = lo[:-1] + hi[:-1]
    return abs(sum(h[i][0] * h[i - 1][1] - h[i - 1][0] * h[i][1] for i in range(len(h)))) / 2


def test_outline_is_smooth_without_deep_notch(shapes):
    """XIAO の横（親指と電池の間）に深い切れ込みを残さない: 外形の面積が凸包の 90 % 以上。"""
    outer = shapes["left"]["outer"]
    assert outer.area >= 0.90 * _hull_area(polygon_points(outer, 1.0))
