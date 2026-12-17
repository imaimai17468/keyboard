import json
from pathlib import Path

import pytest
from build123d import Face

from conftest import poly
from layout import generate, keycap_corners
from outline import PILLAR_D, module_window, module_window_rect, outline, screw_points, xiao_rect

PARAMS = json.loads((Path(__file__).resolve().parent.parent / "data" / "layout_params.json").read_text())
SIDES = ["left", "right"]


def rect_poly(r):
    x0, x1, y0, y1 = r
    return poly([(x0, y0), (x1, y0), (x1, y1), (x0, y1)])


def circle(x, y, d):
    from build123d import Circle, Pos
    return (Pos(x, y) * Circle(d / 2)).faces()[0]


def inter_area(a, b) -> float:
    r = a.intersect(b)
    return sum(f.area for f in r.faces()) if r else 0.0


def boundary_dist(face_outline: Face, face: Face) -> float:
    return min(face.distance_to(e) for e in face_outline.edges())


def test_module_window_fits_both():
    w, h = module_window()
    assert w >= 40.3 + 0.8 and h >= 52.36 + 0.8


@pytest.mark.parametrize("side", SIDES)
def test_window_rect_size_and_clear_of_keycaps(side):
    keys = generate(PARAMS, side)
    r = module_window_rect(keys, side)
    assert (r[1] - r[0], r[3] - r[2]) == pytest.approx(module_window())
    win = rect_poly(r)
    for k in keys:
        assert poly(keycap_corners(k)).distance_to(win) >= 0.5


@pytest.mark.parametrize("side", SIDES)
def test_keycaps_inside_outline(side):  # すべてのキーキャップが外形の内側で 2.0 mm 以上離れる
    keys = generate(PARAMS, side)
    o = poly(outline(keys, side))
    for k in keys:
        cap = poly(keycap_corners(k))
        assert inter_area(o, cap) == pytest.approx(cap.area)
        assert boundary_dist(o, cap) >= 2.0 - 1e-6


@pytest.mark.parametrize("side", SIDES)
def test_window_and_xiao_inside_outline(side):
    keys = generate(PARAMS, side)
    o = poly(outline(keys, side))
    for r in (module_window_rect(keys, side), xiao_rect(keys, side)):
        f = rect_poly(r)
        assert inter_area(o, f) == pytest.approx(f.area)


@pytest.mark.parametrize("side", SIDES)
def test_screws_not_between_keys(side):  # 柱（φ4.5）がどのキーキャップとも重ならず、外形の内側に 1.0 mm 以上残る
    keys = generate(PARAMS, side)
    o = poly(outline(keys, side))
    pts = screw_points(keys, side)
    assert len(pts) >= 6
    others = [rect_poly(module_window_rect(keys, side)), rect_poly(xiao_rect(keys, side))]
    for x, y in pts:
        c = circle(x, y, PILLAR_D)
        assert inter_area(o, c) == pytest.approx(c.area, rel=1e-3)
        assert boundary_dist(o, c) >= 1.0 - 1e-6
        for k in keys:
            assert poly(keycap_corners(k)).distance_to(c) >= 0.4
        for f in others:
            assert f.distance_to(c) >= 0.4


def test_right_outline_is_mirror():
    l = outline(generate(PARAMS, "left"), "left")
    r = outline(generate(PARAMS, "right"), "right")
    assert sorted((round(-x, 6), round(y, 6)) for x, y in l) == sorted((round(x, 6), round(y, 6)) for x, y in r)
