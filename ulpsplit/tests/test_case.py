import json
from pathlib import Path

import pytest
from build123d import Axis, Box, Pos, Rot

from gen_case import (FLOOR_T, JOINT_CLEAR, LEDGE_TOP, MAGNET_X, TONGUE, USB_HOLE, case_height, make_case,
                      post_positions)
from layout import generate
from matrix import assign
from netlist import SW_FP_D, SW_FP_W, board_items, poly_gap, rect_poly
from outline import inner_area
from parts import load_parts

DATA = Path(__file__).resolve().parent.parent / "data"
PARTS = load_parts(DATA / "parts.json")
LEFT = assign(generate(json.loads((DATA / "layout_params.json").read_text()), PARTS, "left"))
IW, ID = inner_area(PARTS, "rotated")
WALL = PARTS["case"]["wall_t"]


@pytest.fixture(scope="module")
def cases():
    return {s: make_case(s, PARTS, board_items(s, LEFT, PARTS)) for s in ("left", "right")}


def test_outer_size_matches_ipad_half(cases):
    for side, c in cases.items():
        bb = c.bounding_box()
        assert bb.size.X == pytest.approx(min(PARTS["ipad"]["w"], PARTS["ipad"]["h"]), abs=0.01)
        expect_y = max(PARTS["ipad"]["w"], PARTS["ipad"]["h"]) / 2 + (TONGUE[2] if side == "left" else 0.0)
        assert bb.size.Y == pytest.approx(expect_y, abs=0.01)
        assert bb.size.Z == pytest.approx(case_height(PARTS), abs=0.01)


def test_single_solid(cases):
    for c in cases.values():
        assert len(c.solids()) == 1


def _pcb_slab(items, z0, h):
    o = items["outline"]
    slab = Pos((o["x0"] + o["x1"]) / 2, (o["y0"] + o["y1"]) / 2, z0 + h / 2) * Box(o["x1"] - o["x0"], o["y1"] - o["y0"], h)
    nx0, ny0, nx1, ny1 = o["notch"]
    return slab - Pos((nx0 + nx1) / 2, (ny0 + ny1) / 2, z0 + h / 2) * Box(nx1 - nx0, ny1 - ny0, h + 1)


@pytest.mark.parametrize("side", ["left", "right"])
def test_pcb_fits_without_collision(cases, side):
    items = board_items(side, LEFT, PARTS)
    # 角の丸みを除いた内側の長方形で確かめる（丸い角は基板の外形も同じだけ丸い）
    r = items["outline"]["r_front"]
    o = items["outline"]
    slab = _pcb_slab(items, LEDGE_TOP + 0.01, PARTS["pcb"]["t"])
    slab = slab - Pos((o["x0"] + o["x1"]) / 2, o["y1"] - r / 2, 0) * Box(o["x1"] - o["x0"], r, 100)
    assert (cases[side] & slab).volume < 1e-6


@pytest.mark.parametrize("side", ["left", "right"])
def test_pcb_rests_on_supports(cases, side):
    items = board_items(side, LEFT, PARTS)
    assert (cases[side] & _pcb_slab(items, LEDGE_TOP - 0.05, 0.05)).volume > 1.0


def test_posts_clear_switch_pads():
    items = board_items("left", LEFT, PARTS)
    posts = post_positions(items, PARTS)
    assert len(posts) >= 6
    for x, y in posts:
        post = rect_poly(x, y, 2.0, 2.0, 0.0)
        for s in items["switches"]:
            assert poly_gap(post, rect_poly(s["x_mm"], s["y_mm"], SW_FP_W, SW_FP_D, s["rot_deg"])) >= 0.8
        bx0, by0, bx1, by1 = items["battery"]
        assert not (bx0 - 1 < x < bx1 + 1 and by0 - 1 < y < by1 + 1)


@pytest.mark.parametrize("side", ["left", "right"])
def test_usb_hole_passes_plug_overmold(cases, side):
    items = board_items(side, LEFT, PARTS)
    w, h = USB_HOLE
    assert w >= 13.0 and h >= 7.0  # AGENTS.md: USB-C の穴は 13 × 7 mm 以上
    x = items["xiao"]
    xw = IW + WALL / 2 if side == "left" else -WALL / 2
    z = FLOOR_T + PARTS["pcb"]["underside_clear"] + PARTS["pcb"]["t"] + PARTS["xiao"]["h_total"] - 1.6
    plug = Pos(xw, x["y_mm"], z) * Box(WALL + 2.0, 12.35, 6.5)  # USB-C プラグの根元の最大寸法
    assert (cases[side] & plug).volume < 1e-6


def test_tongue_fits_groove_when_joined(cases):
    """持ち歩くとき: 右を縦の軸で 180° 回して奥の辺どうしを合わせると、重ならずに凸が凹に入る。"""
    joint_y = -(WALL + 2.0 + JOINT_CLEAR)
    right = Pos(IW / 2, joint_y, 0) * (Rot(0, 0, 180) * (Pos(-IW / 2, -joint_y, 0) * cases["right"]))
    assert (cases["left"] & right).volume < 1e-6
    bl, br = cases["left"].bounding_box(), right.bounding_box()
    assert bl.min.X == pytest.approx(br.min.X, abs=0.01) and bl.max.X == pytest.approx(br.max.X, abs=0.01)


def test_magnets_between_tongues():
    for x in MAGNET_X:
        for x0, x1 in ((TONGUE[0], TONGUE[1]), (IW - TONGUE[1], IW - TONGUE[0])):
            assert not (x0 - 4 < x < x1 + 4)


@pytest.mark.parametrize("side", ["left", "right"])
def test_pcb_edge_rests_on_ledge(cases, side):
    """基板の縁（幅 0.4 mm の帯）の下に段がある。柱だけで支えていない。"""
    items = board_items(side, LEFT, PARTS)
    o = items["outline"]
    band = 0.4
    outer = Pos((o["x0"] + o["x1"]) / 2, (o["y0"] + o["y1"]) / 2, LEDGE_TOP - 0.025) * Box(o["x1"] - o["x0"], o["y1"] - o["y0"], 0.05)
    inner = Pos((o["x0"] + o["x1"]) / 2, (o["y0"] + o["y1"]) / 2, LEDGE_TOP - 0.025) * Box(o["x1"] - o["x0"] - 2 * band, o["y1"] - o["y0"] - 2 * band, 1)
    ring = outer - inner
    perimeter = 2 * ((o["x1"] - o["x0"]) + (o["y1"] - o["y0"]))
    assert (cases[side] & ring).volume > 0.5 * perimeter * band * 0.05
