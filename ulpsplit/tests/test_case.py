import json
from pathlib import Path

import pytest
from build123d import Axis, Box, Pos, Rot

from contour import contour
from gen_case import (FLOOR_T, JOINT_CLEAR, LEDGE_TOP, MAGNET_X, POST_D, TONGUE, USB_HOLE, case_height, make_case,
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


def test_outer_size_within_ipad_half(cases):
    for side, c in cases.items():
        bb = c.bounding_box()
        assert bb.size.X <= min(PARTS["ipad"]["w"], PARTS["ipad"]["h"]) + 0.01
        limit_y = max(PARTS["ipad"]["w"], PARTS["ipad"]["h"]) / 2 + (TONGUE[2] if side == "left" else 0.0)
        assert bb.size.Y <= limit_y + 0.01
        assert bb.size.Z == pytest.approx(case_height(PARTS), abs=0.01)
        pcb_top = LEDGE_TOP + 0.1 + PARTS["pcb"]["t"]
        assert case_height(PARTS) == pytest.approx(pcb_top + 2.0)  # 壁は基板の上 2 mm まで（キーキャップは壁より上に出る）


def test_case_is_lighter_than_rectangle(cases):
    """キーの形に沿わせ、底を肉抜きして、長方形のトレイ（約 20 cm³）より軽い。"""
    for c in cases.values():
        assert c.volume < 13_000


def test_single_solid(cases):
    for c in cases.values():
        assert len(c.solids()) == 1


def _pcb_slab(side, z0, h):
    from build123d import extrude, Plane
    face = contour(board_items(side, LEFT, PARTS), PARTS, side)["pcb"]
    return Pos(0, 0, z0) * extrude(face, h)


@pytest.mark.parametrize("side", ["left", "right"])
def test_pcb_fits_without_collision(cases, side):
    assert (cases[side] & _pcb_slab(side, LEDGE_TOP + 0.01, PARTS["pcb"]["t"])).volume < 1e-6


@pytest.mark.parametrize("side", ["left", "right"])
def test_pcb_rests_on_supports(cases, side):
    assert (cases[side] & _pcb_slab(side, LEDGE_TOP - 0.05, 0.05)).volume > 1.0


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
    from build123d import Kind, extrude, offset
    face = contour(board_items(side, LEFT, PARTS), PARTS, side)["pcb"]
    ring = face - offset(face, -0.4, kind=Kind.ARC)
    band = Pos(0, 0, LEDGE_TOP - 0.05) * extrude(ring, 0.05)
    assert (cases[side] & band).volume > 0.5 * band.volume


@pytest.mark.parametrize("side", ["left", "right"])
def test_floor_has_windows_and_posts_stand_on_ribs(cases, side):
    from gen_case import floor_windows
    items = board_items(side, LEFT, PARTS)
    w = floor_windows(items, PARTS, side)
    assert w is not None and w.area > 1500  # 底の肉抜き（mm²）
    for x, y in post_positions(items, PARTS):
        # 柱の真下は窓ではない
        from build123d import Rectangle
        under = (Pos(x, y) * Rectangle(POST_D, POST_D)) & w
        assert under is None or under.area < 1e-3


def test_physical_case_is_right_handed(cases):
    """書き出すケースは実物の向き（Z が上、y は奥が正）。配列の座標（y は手前が正）のままだと鏡像になる。
    左手側: 上から見て、USB-C の穴は右（+x）、合わせ目の凸は奥（+y）、親指のキーは手前（−y）。"""
    from gen_case import physical
    p = physical(cases["left"])
    bb = p.bounding_box()
    assert bb.max.Y == pytest.approx(WALL + 2.4 + TONGUE[2], abs=0.01)  # 奥の面 ＋ 凸
    assert bb.min.Y < -80  # 手前（親指の側）
    # USB-C の穴は右の壁: 右の壁の XIAO の高さの所を通る棒が、ケースに当たらない
    items = board_items("left", LEFT, PARTS)
    z = FLOOR_T + PARTS["pcb"]["underside_clear"] + PARTS["pcb"]["t"] + PARTS["xiao"]["h_total"] - 1.6
    rod = Pos(IW + WALL / 2, -items["xiao"]["y_mm"], z) * Box(WALL + 2, 1.0, 1.0)
    assert (p & rod).volume < 1e-6
