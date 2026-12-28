import json
import math
from pathlib import Path

import pytest
from build123d import Face, offset, Kind

from contour import contour, face_from_points, polygon_points
from layout import generate, keycap_corners
from matrix import assign
from netlist import SW_FP_D, SW_FP_W, XIAO_COPPER_HALF_Y, XIAO_L, XIAO_USB_MM, board_items, poly_gap, rect_poly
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
def test_usb_at_back_wall(shapes, side):
    """USB-C の口の先（y = 0）が空洞の奥の辺にある（壁が口のすぐ前に来る）。"""
    assert shapes[side]["cavity"].bounding_box().min.Y == pytest.approx(0.0, abs=0.01)


@pytest.mark.parametrize("side", ["left", "right"])
def test_cavity_is_straight_edged(shapes, side):
    """空洞の輪郭は直線の組み合わせ（主の長方形 ＋ 親指を囲む凸多角形）で、辺の数が少ない。"""
    edges = shapes[side]["cavity"].outer_wire().edges()
    assert len(edges) <= 14
    assert all(e.geom_type.name == "LINE" for e in edges)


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
    # 2026-12-26 に奥の壁を 1.4 mm 厚くして、片側約 0.08 mm（つないで約 0.16 mm）長くなった。使う人が約 0.1 mm として了承した
    assert bb.size.Y <= max(PARTS["ipad"]["w"], PARTS["ipad"]["h"]) / 2 + 0.08


def test_case_connects_to_thumb_without_notches(shapes):
    cavity = shapes["left"]["cavity"]
    bb = cavity.bounding_box()
    item = board_items("left", LEFT, PARTS)
    y = item["battery"][3] + C + 3.0
    for x in (bb.min.X + 42.0, bb.max.X - 3.0):
        sample = face_from_points([(x - 0.2, y), (x + 0.2, y),
                                   (x + 0.2, y + 0.4), (x - 0.2, y + 0.4)])
        assert _inside(sample, shapes["left"]["outer"])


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


@pytest.mark.parametrize("side", ["left", "right"])
def test_deck_opening_exposes_keys_and_xiao(shapes, side):
    """上面の開口: キーキャップ（＋0.5 mm）と XIAO の窓を開け、電池の上は覆う。"""
    it = board_items(side, LEFT, PARTS)
    op = shapes[side]["opening"]
    openings = op.faces()
    assert len(openings) == len(it["switches"]) + 1
    for s in it["switches"]:
        cap = face_from_points(keycap_corners(s, PARTS))
        assert _inside(cap, op)
    x = it["xiao"]
    xiao = face_from_points(rect_poly(x["x_mm"], x["y_mm"], XIAO_L, 17.8, x["rot_deg"]))
    xiao_opening = next(f for f in openings if _inside(xiao, f))
    assert min(xiao_opening.distance_to(f) for f in openings if f is not xiao_opening) >= 1.69
    bx0, by0, bx1, by1 = it["battery"]
    over = face_from_points([(bx0, by0), (bx1, by0), (bx1, by1), (bx0, by1)]) & op
    assert over is None or over.area < 1.0


@pytest.mark.parametrize("side", ["left", "right"])
def test_screws_clear_parts(shapes, side):
    """ネジは 4 本で、どれもキーの間には置かない。柱はキーの開口から離れ、基板は柱のまわりを切り欠いて部品から離れる。
    右手側は左手側の鏡写し。"""
    from build123d import Circle, Pos

    from contour import BACK_BOSS_CLEAR, BOSS_D, PART_CLEAR, screw_positions
    it = board_items(side, LEFT, PARTS)
    sc = list(shapes[side]["screws"])  # 柱があり、基板を切り欠く 4 本（奥の壁に足したネジは test_back_screws_sit_inside_the_back_wall）
    assert len(sc) == 4
    assert len([p for p in sc if p[1] < 0]) == 2
    for x, y in sc:
        boss = Pos(x, y) * Circle(BOSS_D / 2)
        over = boss & shapes[side]["opening"]
        assert over is None or over.area < 1e-3
        notch = Pos(x, y) * Circle(BOSS_D / 2 + BACK_BOSS_CLEAR - 0.01)
        over = notch & shapes[side]["pcb"]
        assert over is None or over.area < 1e-3  # 基板は切り欠いてある
        for s in it["switches"]:
            gap = poly_gap(rect_poly(x, y, 0.01, 0.01, 0.0), rect_poly(s["x_mm"], s["y_mm"], SW_FP_W, SW_FP_D, s["rot_deg"]))
            assert gap >= BOSS_D / 2 + BACK_BOSS_CLEAR + PART_CLEAR - 0.02
    if side == "right":
        iw = inner_area(PARTS, "rotated")[0]
        left = screw_positions(board_items("left", LEFT, PARTS), PARTS, shapes["left"])
        everything = screw_positions(it, PARTS, shapes[side])
        assert sorted((round(iw - x, 2), round(y, 2)) for x, y in left) == sorted((round(x, 2), round(y, 2)) for x, y in everything)


@pytest.mark.parametrize("side", ["left", "right"])
def test_back_screws_sit_inside_the_back_wall(shapes, side):
    """奥の壁に足した 2 本は、インサートの穴（φ3.2）のまわりに奥の面と空洞の両方へ HOLE_WALL 以上の肉が残り、基板に掛からない。
    横につなぐ磁石の部屋と USB の切り欠きからも離れる。"""
    from build123d import Circle, Pos

    from contour import HOLE_WALL, INSERT_HOLE_D, back_wall_t
    from gen_case import USB_HOLE, joint_layout, side_magnet_room

    it = board_items(side, LEFT, PARTS)
    shp = shapes[side]
    bs = shp["back_screws"]
    assert len(bs) == 2
    r = INSERT_HOLE_D / 2
    from gen_case import PCB_FIT_ALLOWANCE

    mags = joint_layout(PARTS, board_items("left", LEFT, PARTS))["magnets"]
    if side == "right":
        mags = [IW - m for m in mags]
    room_w = side_magnet_room(PARTS)["w"]
    for x, y in bs:
        assert y - r >= -back_wall_t(PARTS) + HOLE_WALL - 1e-6  # 奥の面までの肉
        assert y + r <= -PCB_FIT_ALLOWANCE - HOLE_WALL + 1e-6  # 広げた空洞までの肉
        hole = Pos(x, y) * Circle(r + HOLE_WALL - 0.01)
        assert (hole & shp["pcb"]) is None or (hole & shp["pcb"]).area < 1e-6
        for mx in mags:
            assert abs(x - mx) >= room_w / 2 + r + HOLE_WALL
        ux = it["xiao"]["x_mm"]
        assert abs(x - ux) >= USB_HOLE[0] / 2 + r + HOLE_WALL
        c = PARTS["case"]["joint_clear"]
        for a, b in joint_layout(PARTS, board_items("left", LEFT, PARTS))["tongues"]:  # 右手側の凹（凸 ＋ c）に掛からない
            if side == "right":
                a, b = IW - b, IW - a
            assert x + r + HOLE_WALL <= a - c + 1e-6 or x - r - HOLE_WALL >= b + c - 1e-6


@pytest.mark.parametrize("side", ["left", "right"])
def test_front_screws_sit_in_solid_wall(shapes, side):
    """手前に足した 2 本は、インサートの穴（CAD の径）のまわりにトップケースの外面と空洞の両方へ HOLE_WALL 以上の肉が残り、
    基板とキーの開口に掛からない。手前のネジの間隔は奥の辺と同じくらい（42 mm 以下）。"""
    from build123d import Circle, Kind, Pos, offset

    from contour import HOLE_WALL, INSERT_HOLE_D
    from gen_case import FDM_HOLE_COMP, PCB_FIT_ALLOWANCE, cover_outline

    shp = shapes[side]
    fs = shp["front_screws"]
    assert len(fs) == 2
    outline = cover_outline(side, PARTS, board_items(side, LEFT, PARTS))
    cavity = offset(shp["cavity"], PCB_FIT_ALLOWANCE, kind=Kind.ARC)
    for x, y in fs:
        meat = Pos(x, y) * Circle((INSERT_HOLE_D + FDM_HOLE_COMP) / 2 + HOLE_WALL - 0.01)
        assert (meat - outline).area < 1e-3
        for other in (cavity, shp["pcb"], shp["opening"]):
            over = meat & other
            assert over is None or over.area < 1e-3
    front = sorted([p for p in shp["screws"] if p[1] > 0] + list(fs))
    assert len(front) == 4
    assert max(math.dist(a, b) for a, b in zip(front, front[1:])) <= 42.0


def test_front_bulge_keeps_the_overall_size(shapes):
    """親指キーの下の辺を外へ広げても、外形の縦横は広げる前と変わらない。"""
    from gen_case import _cover_outer

    shp = shapes["left"]
    new = _cover_outer(PARTS, shp).bounding_box()
    old = _cover_outer(PARTS, {**shp, "front_screws": []}).bounding_box()
    for a, b in ((new.min.X, old.min.X), (new.max.X, old.max.X), (new.min.Y, old.min.Y), (new.max.Y, old.max.Y)):
        assert a == pytest.approx(b, abs=0.01)
