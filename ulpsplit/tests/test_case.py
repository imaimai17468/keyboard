import json
import math
from pathlib import Path

import pytest
from build123d import Box, Circle, Cylinder, Kind, Pos, Rot, extrude, offset

from contour import contour, screw_positions
from gen_case import IPAD_WINDOW_W, PLATE_HOLE_D, TONGUE, USB_H, USB_HOLE, cover_outline, foot_positions, ipad_windows, joint_layout, \
    make_case, make_plate, zlevels
from layout import generate, keycap_corners
from matrix import assign
from netlist import XIAO_L, board_items, poly_gap, rect_poly
from outline import inner_area
from parts import load_parts

DATA = Path(__file__).resolve().parent.parent / "data"
PARTS = load_parts(DATA / "parts.json")
LEFT = assign(generate(json.loads((DATA / "layout_params.json").read_text()), PARTS, "left"))
IW, ID = inner_area(PARTS, "rotated")
WALL = PARTS["case"]["wall_t"]
Z = zlevels(PARTS)


@pytest.fixture(scope="module")
def shells():
    return {s: make_case(s, PARTS, board_items(s, LEFT, PARTS)) for s in ("left", "right")}


@pytest.fixture(scope="module")
def plates():
    return {s: make_plate(s, PARTS, board_items(s, LEFT, PARTS)) for s in ("left", "right")}


def _shp(side):
    return contour(board_items(side, LEFT, PARTS), PARTS, side)


def test_zlevels_stack_up():
    assert Z["plate_t"] == pytest.approx(0.8)
    assert Z["pcb_top"] == pytest.approx(0.8 + 0.5 + 0.8)
    assert Z["deck_bot"] >= 0.8 + PARTS["battery"]["t"] + 0.3 - 1e-9  # 電池の上にふくらみの分
    assert Z["deck_top"] == pytest.approx(Z["deck_bot"] + 1.0)


def test_single_solids(shells, plates):
    for c in list(shells.values()) + list(plates.values()):
        assert len(c.solids()) == 1


def test_size_within_ipad_half(shells):
    for side, c in shells.items():
        bb = c.bounding_box()
        assert bb.size.X <= min(PARTS["ipad"]["w"], PARTS["ipad"]["h"]) + 0.01
        limit_y = max(PARTS["ipad"]["w"], PARTS["ipad"]["h"]) / 2 + (TONGUE[2] if side == "left" else 0.0)
        assert bb.size.Y <= limit_y + 0.01
        assert bb.max.Z == pytest.approx(Z["deck_top"])
        assert bb.min.Z == pytest.approx(Z["plate_t"])  # カバーは底板の上に載り、下へは回り込まない


@pytest.mark.parametrize("side", ["left", "right"])
def test_pcb_fits_and_lip_holds_its_edge(shells, side):
    face = _shp(side)["pcb"]
    max_pcb = offset(face, 0.59, kind=Kind.ARC)
    pcb = Pos(0, 0, Z["pcb_top"] - PARTS["pcb"]["t"]) * extrude(max_pcb, PARTS["pcb"]["t"])
    assert (shells[side] & pcb).volume < 1e-3
    # 基板の縁のすぐ上（0.05 mm）に、縁の出っ張りがある
    ring = face - offset(face, -0.4, kind=Kind.ARC)
    band = Pos(0, 0, Z["pcb_top"]) * extrude(ring, 0.05)
    assert (shells[side] & band).volume > 0.3 * band.volume


@pytest.mark.parametrize("side", ["left", "right"])
def test_battery_and_xiao_clear(shells, side):
    it = board_items(side, LEFT, PARTS)
    bx0, by0, bx1, by1 = it["battery"]
    bat = Pos((bx0 + bx1) / 2, (by0 + by1) / 2, Z["plate_t"] + PARTS["battery"]["t"] / 2) * Box(bx1 - bx0, by1 - by0, PARTS["battery"]["t"])
    assert (shells[side] & bat).volume < 1e-3
    x = it["xiao"]
    xiao = Pos(x["x_mm"], x["y_mm"], Z["pcb_top"] + PARTS["xiao"]["h_total"] / 2) * Box(17.8, XIAO_L, PARTS["xiao"]["h_total"])
    assert (shells[side] & xiao).volume < 1e-3


@pytest.mark.parametrize("side", ["left", "right"])
def test_keycaps_move_freely(shells, side):
    """キーキャップのスカートが全ストローク下がっても、上面カバーに当たらない。"""
    from contour import face_from_points

    k, switch = PARTS["keycap"], PARTS["ulp"]
    # 16.15 mm の最大寸法に、カバーと基板の相対ずれ・開口の縮み 0.4 mm/辺を加える。
    width = k["w"] + k["size_tolerance"] + 0.8
    depth = k["d"] + k["size_tolerance"] + 0.8
    pressed_bottom = (Z["pcb_top"] + switch["height_above_pcb"] + k["top_above_switch"]
                      - k["height"] - switch["travel"] - switch["travel_tolerance"])
    it = board_items(side, LEFT, PARTS)
    for s in it["switches"]:
        corners = rect_poly(s["x_mm"], s["y_mm"], width, depth, s["rot_deg"])
        cap = Pos(0, 0, pressed_bottom) * extrude(face_from_points(corners), 10)
        assert (shells[side] & cap).volume < 1e-3
        body_corners = rect_poly(s["x_mm"], s["y_mm"], switch["body_w"] + 0.1,
                                 switch["body_d"] + 0.05, s["rot_deg"])
        body = Pos(0, 0, Z["pcb_top"]) * extrude(face_from_points(body_corners), switch["height_above_pcb"])
        assert (shells[side] & body).volume < 1e-3


@pytest.mark.parametrize("side", ["left", "right"])
def test_usb_plug_reaches_receptacle(shells, plates, side):
    """ケーブルの根元が、底板を取り付けた状態でコネクタの入口まで通る。"""
    x = board_items(side, LEFT, PARTS)["xiao"]
    zc = Z["pcb_top"] + PARTS["xiao"]["h_total"] - USB_H / 2
    # 樹脂の造形誤差 0.2 mm と XIAO のはんだ付けずれ 0.3 mm を見込む。
    allowance = 0.5
    # フットプリント上の入口と Seeed の寸法から見積もった入口のうち、奥にある方を使う。
    connector_y = max(0.0, x["y_mm"] - XIAO_L / 2 + PARTS["xiao"]["usb_inset"]) + allowance
    outside = -10.0
    plug = Pos(x["x_mm"], (outside + connector_y) / 2, zc) * Box(
        12.35 + 2 * allowance, connector_y - outside, 6.5 + 2 * allowance,
    )
    assert USB_HOLE[0] >= 13.0
    assert (shells[side] & plug).volume < 1e-3
    assert (plates[side] & plug).volume < 1e-3


@pytest.mark.parametrize("side", ["left", "right"])
def test_plate_covers_the_underside_except_at_screw_holes(plates, side):
    it = board_items(side, LEFT, PARTS)
    p = plates[side]
    screws = screw_positions(it, PARTS, _shp(side))
    for sx, sy in screws:
        rod = Pos(sx, sy, 0.4) * Box(1.4, 1.4, 2.0)  # 角までの半径 0.99 mm（穴は φ2.2）
        assert (p & rod).volume < 1e-6  # 穴が開いている
    outer_area = cover_outline(side, PARTS, it).area
    hole_area = len(screws) * math.pi * (PLATE_HOLE_D / 2) ** 2
    from gen_case import foot_windows
    window_area = ipad_windows(side, PARTS, it).area + foot_windows(side, PARTS, it).area
    from gen_case import CSK_D, CSK_DEPTH
    r0, r1, h = CSK_D / 2, PLATE_HOLE_D / 2, CSK_DEPTH
    csk = math.pi * h / 3 * (r0 * r0 + r0 * r1 + r1 * r1) - math.pi * r1 * r1 * h
    assert p.volume == pytest.approx((outer_area - hole_area - window_area) * Z["plate_t"] - len(screws) * csk, abs=1e-2)
    bx0, by0, bx1, by1 = it["battery"]
    under = Pos((bx0 + bx1) / 2, (by0 + by1) / 2, 0.4) * Box(bx1 - bx0 - 1, by1 - by0 - 1, 0.6)
    assert (p & under).volume == pytest.approx(under.volume, rel=1e-3)  # 電池の下は塞ぐ


@pytest.mark.parametrize("side", ["left", "right"])
def test_plate_follows_the_cover_outline(shells, plates, side):
    """裏から見て、カバーの外周まで底板が届く（合わせ目の凸を除く）。"""
    c, p = shells[side].bounding_box(), plates[side].bounding_box()
    assert p.min.X == pytest.approx(c.min.X, abs=0.01)
    assert p.max.X == pytest.approx(c.max.X, abs=0.01)
    assert p.max.Y == pytest.approx(c.max.Y, abs=0.01)


@pytest.mark.parametrize("side", ["left", "right"])
def test_rubber_feet_sit_in_plate_windows_backed_by_the_pcb(plates, side):
    """ゴム足は底板の丸い窓に入り、基板の裏の空いている所で受ける。底板の裏から少しだけ出る。
    鉄片の窓・ネジの皿穴・電池の下には掛からず、足が囲む範囲に底板の重心が入る。"""
    import numpy as np

    from gen_case import FOOT_PAD_GAP, FOOT_PCB_EDGE, FOOT_WINDOW_D, RUBBER_T, _hull_points, foot_proud
    from netlist import switch_locator_holes

    assert 0.1 <= foot_proud(PARTS) <= 0.3
    it = board_items(side, LEFT, PARTS)
    feet = foot_positions(side, PARTS, it)
    assert len(feet) >= 5
    pcb = _shp(side)["pcb"]
    win = ipad_windows(side, PARTS, it)
    bx0, by0, bx1, by1 = it["battery"]
    for fx, fy in feet:
        hole = Pos(fx, fy) * Circle(FOOT_WINDOW_D / 2)
        rod = Pos(fx, fy, Z["plate_t"] / 2) * Cylinder(FOOT_WINDOW_D / 2 - 0.05, Z["plate_t"] - 0.02)
        assert (plates[side] & rod).volume < 1e-6  # 底板に窓がある
        assert (hole - offset(pcb, -(FOOT_PCB_EDGE - 0.01), kind=Kind.ARC)).area < 1e-3  # 上は基板が受ける
        assert (hole & win).area < 1e-6
        assert not (bx0 - 4 < fx < bx1 + 4 and by0 - 4 < fy < by1 + 4)
        for sx, sy in screw_positions(it, PARTS, _shp(side)):
            assert math.hypot(fx - sx, fy - sy) > FOOT_WINDOW_D / 2 + 3.0
        for s in it["switches"]:
            for pad in switch_locator_holes(s):
                gap = poly_gap(rect_poly(fx, fy, 0.01, 0.01, 0.0), pad)
                assert gap >= FOOT_WINDOW_D / 2 + FOOT_PAD_GAP - 0.02
    hull = _hull_points(np.array(feet))
    c = plates[side].center()
    n = len(hull)
    signs = [(hull[(k + 1) % n][0] - hull[k][0]) * (c.Y - hull[k][1]) - (hull[(k + 1) % n][1] - hull[k][1]) * (c.X - hull[k][0])
             for k in range(n)]
    assert all(v > 0 for v in signs) or all(v < 0 for v in signs)


@pytest.mark.parametrize("side", ["left", "right"])
def test_screw_heads_sink_into_the_plate(plates, side):
    """底板より下には何も出さない。皿ねじの頭（φ3.0、90°）を裏の面から 0.05 mm 引っ込めても底板に当たらない。
    JLCPCB の皿穴の決まり（残りの厚さ 0.2 mm より多く）も守る。"""
    from build123d import Cone
    from gen_case import CSK_DEPTH, SCREW_HEAD_D

    assert Z["plate_t"] - CSK_DEPTH > 0.2
    it = board_items(side, LEFT, PARTS)
    for sx, sy in screw_positions(it, PARTS, _shp(side)):
        cone_h = (SCREW_HEAD_D - 2.0) / 2  # 90° の頭の円すい部（首の径 2.0 まで）
        head = Pos(sx, sy, 0.05 + cone_h / 2) * Cone(SCREW_HEAD_D / 2, 1.0, cone_h)
        assert (plates[side] & head).volume < 1e-6
    assert plates[side].bounding_box().min.Z == pytest.approx(0.0)


@pytest.mark.parametrize("side", ["left", "right"])
def test_shell_has_insert_holes(shells, side):
    """柱にインサート（φ3 × 3）が入る穴がある。穴のまわりと上には肉が残る。インサートは基板にも当たらない。"""
    from contour import INSERT_HOLE_D
    from gen_case import INSERT_D, INSERT_L, INSERT_TOP_SKIN, INSERT_Z0, SCREW_L

    it = board_items(side, LEFT, PARTS)
    pcb = Pos(0, 0, Z["pcb_top"] - PARTS["pcb"]["t"]) * extrude(_shp(side)["pcb"], PARTS["pcb"]["t"])
    for sx, sy in screw_positions(it, PARTS, _shp(side)):
        insert = Pos(sx, sy, INSERT_Z0 + INSERT_L / 2) * Cylinder(INSERT_D / 2, INSERT_L)
        assert (shells[side] & insert).volume < 1e-6
        assert (pcb & insert).volume < 1e-6  # 基板は柱のまわりを切り欠いてある
        ring = Pos(sx + INSERT_HOLE_D / 2 + 0.6, sy, INSERT_Z0 + INSERT_L - 0.5) * Box(0.6, 0.6, 0.4)
        assert (shells[side] & ring).volume == pytest.approx(ring.volume)  # 穴のまわりに 1.4 mm の肉
        # 奥の段: インサートの上の端で止まる（φ3.2 → φ2.2 の段の上に肉がある）
        from gen_case import TIP_RELIEF_D
        step = Pos(sx + (INSERT_HOLE_D + TIP_RELIEF_D) / 4, sy, INSERT_Z0 + INSERT_L + 0.1) * Box(0.3, 0.3, 0.1)
        assert (shells[side] & step).volume == pytest.approx(step.volume)
        tip_room = Pos(sx, sy, 0.15 + SCREW_L - 0.1) * Cylinder(1.0, 0.2)
        assert (shells[side] & tip_room).volume < 1e-6  # ネジの先は逃げの中
        # 入口の面取り
        mouth = Pos(sx + INSERT_HOLE_D / 2 + 0.1, sy, Z["plate_t"] + 0.05) * Box(0.1, 0.1, 0.05)
        assert (shells[side] & mouth).volume < 1e-9
        skin = Pos(sx, sy, Z["deck_top"] - INSERT_TOP_SKIN / 2) * Box(1.0, 1.0, INSERT_TOP_SKIN - 0.02)
        assert (shells[side] & skin).volume == pytest.approx(skin.volume)  # 上面に穴が抜けない
        # M2 × 4 の皿ねじ: 頭の面は皿穴で 0.15 上がり、先は穴の中に収まり、インサートに 2 mm 以上かかる
        tip = 0.15 + SCREW_L
        assert tip < Z["deck_top"] - INSERT_TOP_SKIN
        assert tip - INSERT_Z0 >= 2.0


def test_tongue_fits_groove_when_joined(shells):
    """持ち歩くとき: 右を縦の軸で 180° 回して奥の辺どうしを合わせると、重ならずに凸が凹に入る。"""
    joint_y = -(WALL + 2.0 + 0.4)
    right = Pos(IW / 2, joint_y, 0) * (Rot(0, 0, 180) * (Pos(-IW / 2, -joint_y, 0) * shells["right"]))
    assert (shells["left"] & right).volume < 1e-6
    bl, br = shells["left"].bounding_box(), right.bounding_box()
    assert bl.min.X == pytest.approx(br.min.X, abs=0.01)


def test_joint_features_avoid_usb():
    jl = joint_layout(PARTS, board_items("left", LEFT, PARTS))
    ux = board_items("left", LEFT, PARTS)["xiao"]["x_mm"]
    for a, b in jl["tongues"]:
        assert b < ux - USB_HOLE[0] / 2 - 2 or a > ux + USB_HOLE[0] / 2 + 2
    for mx in jl["magnets"]:
        assert abs(mx - ux) > USB_HOLE[0] / 2 + 3


def test_physical_case_is_right_handed(shells):
    """書き出すケースは実物の向き（Z が上、y は奥が正）。左手側: 合わせ目の凸は奥（+y）、親指は手前（−y）。"""
    from gen_case import physical
    bb = physical(shells["left"]).bounding_box()
    assert bb.max.Y == pytest.approx(WALL + 2.4 + TONGUE[2], abs=0.01)
    assert bb.min.Y < -80


@pytest.mark.parametrize("side, ipad_x, ipad_y", [("left", 56.09, 130.52), ("right", 133.45, 130.80)])
def test_ipad_pockets_align_with_magnets_and_clear_the_plate(shells, plates, side, ipad_x, ipad_y):
    from export_3d import carry_matrix, carry_y_offset, ipad_outline

    assert (shells[side] & plates[side]).volume < 1e-6
    bb = shells[side].bounding_box()
    edge = bb.max.X - 0.7 if side == "left" else bb.min.X + 0.7
    side_strip = Pos(edge, 34, Z["deck_top"] - 0.2) * Box(0.6, 48, 0.2)
    assert (shells[side] & side_strip).volume == pytest.approx(side_strip.volume)

    ipad = PARTS["ipad"]
    m = carry_matrix(side, PARTS, carry_y_offset(PARTS, _shp("left")["outer"]))
    carried = Pos(m[0][3], m[1][3]) * Rot(0, 0, 90 if side == "left" else -90) * shells[side]
    boundary = extrude(offset(ipad_outline(PARTS), -1.0, kind=Kind.ARC), 10)
    assert (carried - boundary).volume < 1e-6

    x = ipad_x - ipad["h"] / 2
    y = ipad_y - ipad["w"] / 2
    # 鉄片は底板の窓に入れ、カバーの下面に貼る。下面は底板の下面とそろう
    carried_plate = Pos(m[0][3], m[1][3]) * Rot(0, 0, 90 if side == "left" else -90) * plates[side]
    iron_w = IPAD_WINDOW_W - 0.4
    insert = Pos(x, y, Z["plate_t"] / 2) * Box(3.8, iron_w, Z["plate_t"] - 0.02)
    cover_above_insert = Pos(x, y, Z["plate_t"] + 0.3) * Box(3.8, iron_w, 0.5)
    assert (carried_plate & insert).volume < 1e-6
    assert (carried & insert).volume < 1e-6
    assert (carried & cover_above_insert).volume == pytest.approx(cover_above_insert.volume)
