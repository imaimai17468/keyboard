import json
import math
from pathlib import Path

import pytest
from build123d import Box, Circle, Cylinder, Kind, Pos, Rot, extrude, offset

from contour import contour, screw_positions
from gen_case import PLATE_HOLE_D, TONGUE, USB_H, USB_HOLE, cover_outline, foot_positions, joint_layout, \
    make_case, make_plate, stack_magnet_positions, stack_magnet_windows, zlevels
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
    assert Z["pcb_top"] == pytest.approx(0.8 + 1.6 + 0.8)  # ボトムプレート ＋ 柱（φ3 × 2 の磁石を埋める高さ）＋ 基板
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
        assert bb.size.Y <= limit_y + 0.08  # 2026-12-26 に奥の壁を 1.4 mm 厚くして片側 0.078 mm 長くなった（使う人が了承）
        assert bb.max.Z == pytest.approx(Z["deck_top"])
        assert bb.min.Z == pytest.approx(Z["plate_t"])  # トップケースはボトムプレートの上に載り、下へは回り込まない


@pytest.mark.parametrize("side", ["left", "right"])
def test_pcb_fits_and_lip_holds_its_edge(shells, side):
    face = _shp(side)["pcb"]
    from gen_case import LIP_PRESS

    max_pcb = offset(face, 0.59, kind=Kind.ARC)
    # 縁は LIP_PRESS だけ基板に食い込む形に作り、締めるとたわんで基板を柱に押し付ける。それより下では当たらない
    pcb = Pos(0, 0, Z["pcb_top"] - PARTS["pcb"]["t"]) * extrude(max_pcb, PARTS["pcb"]["t"] - LIP_PRESS)
    assert (shells[side] & pcb).volume < 1e-3
    assert 0.05 <= LIP_PRESS <= 0.2
    # 基板の縁の上の面から LIP_PRESS 下まで、縁の出っ張りがある
    ring = face - offset(face, -0.4, kind=Kind.ARC)
    band = Pos(0, 0, Z["pcb_top"] - LIP_PRESS) * extrude(ring, LIP_PRESS)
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
    """キーキャップのスカートが全ストローク下がっても、トップケースに当たらない。"""
    from contour import face_from_points

    k, switch = PARTS["keycap"], PARTS["ulp"]
    # 16.15 mm の最大寸法に、トップケースと基板の相対ずれ・開口の縮み 0.4 mm/辺を加える。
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
    """ケーブルの根元が、ボトムプレートを取り付けた状態でコネクタの入口まで通る。"""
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
def test_usb_notch_leaves_no_thin_strip_below(shells, side):
    """USB-C の切り欠きの下に、刷れない薄い壁を残さない（ボトムプレートの上面まで切り抜く）。"""
    x = board_items(side, LEFT, PARTS)["xiao"]
    zc = Z["pcb_top"] + PARTS["xiao"]["h_total"] - USB_H / 2
    plug_bottom = zc - 6.5 / 2
    below = Pos(x["x_mm"], -5.0, (Z["plate_t"] + plug_bottom) / 2) * Box(USB_HOLE[0] - 0.2, 10.0, plug_bottom - Z["plate_t"])
    assert (shells[side] & below).volume < 1e-3


@pytest.mark.parametrize("side", ["left", "right"])
def test_lip_ends_at_xiao_window_are_filled_to_the_deck(shells, side):
    """XIAO の窓で切った縁の端が宙に出ない（縁の上から天面の下まで埋まっている）。裏返して刷ると糸を引いたため。"""
    from contour import XIAO_W, XIAO_WINDOW_CLEAR
    from gen_case import LIP_PRESS, LIP_W, PCB_FIT_ALLOWANCE

    x = board_items(side, LEFT, PARTS)["xiao"]
    w2 = XIAO_W / 2 + XIAO_WINDOW_CLEAR
    y = (PCB_FIT_ALLOWANCE + PARTS["case"]["joint_clear"] + LIP_W) / 2
    z0, z1 = Z["pcb_top"] - LIP_PRESS, Z["deck_bot"]
    for ex in (x["x_mm"] - w2 - 1.0, x["x_mm"] + w2 + 1.0):
        probe = Pos(ex, y, (z0 + z1) / 2) * Box(0.5, 0.5, z1 - z0 - 0.1)
        assert (shells[side] & probe).volume == pytest.approx(probe.volume, rel=1e-3)


@pytest.mark.parametrize("side", ["left", "right"])
def test_plate_covers_the_underside_except_at_screw_holes(plates, side):
    it = board_items(side, LEFT, PARTS)
    p = plates[side]
    screws = screw_positions(it, PARTS, _shp(side))
    for sx, sy in screws:
        rod = Pos(sx, sy, 0.4) * Box(1.4, 1.4, 2.0)  # 角までの半径 0.99 mm（穴は φ2.2）
        hit = p & rod
        assert hit is None or hit.volume < 1e-6  # 穴が開いている
    from gen_case import (FDM_HOLE_COMP, FLOOR_POST_D, FOOT_BOSS_D, FOOT_CEIL_T, FOOT_WINDOW_D, STACK_MAGNET_FLOOR,
                          floor_post_positions, stack_magnet_boss_d, stack_magnet_pause_z, stack_magnet_window_d)
    outer_area = cover_outline(side, PARTS, it).area
    hole_area = len(screws) * math.pi * ((PLATE_HOLE_D + FDM_HOLE_COMP) / 2) ** 2  # FDM の穴は小さく出来るので大きめに切る
    window_area = 0.0  # 磁石は閉じた部屋に入る（素通しの穴はネジだけ）
    h = Z["pcb_z0"] - Z["plate_t"]
    posts = len(floor_post_positions(side, PARTS, it)) * math.pi * (FLOOR_POST_D / 2) ** 2 * h
    n_mag, n_feet = len(stack_magnet_positions(side, PARTS, it)), len(foot_positions(side, PARTS, it))
    rooms = math.pi * (stack_magnet_window_d(PARTS) / 2) ** 2 * (stack_magnet_pause_z(PARTS) - STACK_MAGNET_FLOOR)
    rings = n_mag * (math.pi * (stack_magnet_boss_d(PARTS) / 2) ** 2 * h - rooms)
    feet = n_feet * math.pi * ((FOOT_BOSS_D / 2) ** 2 * h - (FOOT_WINDOW_D / 2) ** 2 * (Z["pcb_z0"] - FOOT_CEIL_T))
    assert p.volume == pytest.approx((outer_area - hole_area - window_area) * Z["plate_t"] + posts + rings + feet, abs=3e-2)
    bx0, by0, bx1, by1 = it["battery"]
    under = Pos((bx0 + bx1) / 2, (by0 + by1) / 2, 0.4) * Box(bx1 - bx0 - 1, by1 - by0 - 1, 0.6)
    assert (p & under).volume == pytest.approx(under.volume, rel=1e-3)  # 電池の下は塞ぐ


@pytest.mark.parametrize("side", ["left", "right"])
def test_plate_follows_the_cover_outline(shells, plates, side):
    """裏から見て、トップケースの外周までボトムプレートが届く（合わせ目の凸を除く）。"""
    c, p = shells[side].bounding_box(), plates[side].bounding_box()
    assert p.min.X == pytest.approx(c.min.X, abs=0.01)
    assert p.max.X == pytest.approx(c.max.X, abs=0.01)
    assert p.max.Y == pytest.approx(c.max.Y, abs=0.01)


@pytest.mark.parametrize("side", ["left", "right"])
def test_rubber_feet_sit_in_plate_pockets_without_touching_the_pcb(plates, side):
    """ゴム足はボトムプレートの下から掘ったくぼみの天井に貼り、基板には貼らない。くぼみのまわりの輪は基板の裏まで立ち、
    基板の裏の空いている所に触れる。重ねる磁石・ネジの頭・電池の下には掛からず、足が囲む範囲にボトムプレートの重心が入る。"""
    import numpy as np

    from gen_case import (FOOT_BOSS_D, FOOT_CEIL_T, FOOT_PAD_GAP, FOOT_PCB_EDGE, FOOT_WINDOW_D, RUBBER_T, _hull_points,
                          foot_proud)
    from netlist import switch_locator_holes

    assert foot_proud(PARTS) == pytest.approx(0.9)  # 3M CS-01（高さ 2.2）、くぼみの深さ 1.3
    it = board_items(side, LEFT, PARTS)
    feet = foot_positions(side, PARTS, it)
    assert len(feet) == 5
    # キーの中心はすべて足が囲む範囲に入る（どのキーを押しても傾かない）。_hull_points は反時計回り
    h = _hull_points(np.array(feet))
    for sw in it["switches"]:
        for k in range(len(h)):
            (ax, ay), (bx, by) = h[k], h[(k + 1) % len(h)]
            assert (bx - ax) * (sw["y_mm"] - ay) - (by - ay) * (sw["x_mm"] - ax) >= -1e-6
    pcb = _shp(side)["pcb"]
    win = stack_magnet_windows(side, PARTS, it)
    bx0, by0, bx1, by1 = it["battery"]
    for fx, fy in feet:
        hole = Pos(fx, fy) * Circle(FOOT_WINDOW_D / 2)
        depth = Z["pcb_z0"] - FOOT_CEIL_T
        assert depth + foot_proud(PARTS) == pytest.approx(RUBBER_T)
        rod = Pos(fx, fy, depth / 2) * Cylinder(FOOT_WINDOW_D / 2 - 0.05, depth - 0.02)
        hit = plates[side] & rod
        assert hit is None or hit.volume < 1e-6  # 下からくぼみがある
        ceil = Pos(fx, fy, depth + FOOT_CEIL_T / 2) * Cylinder(FOOT_BOSS_D / 2 - 0.05, FOOT_CEIL_T - 0.02)
        assert (plates[side] & ceil).volume == pytest.approx(ceil.volume, rel=1e-3)  # 天井と輪が基板の裏まである
        boss = Pos(fx, fy) * Circle(FOOT_BOSS_D / 2)
        assert (hole - offset(pcb, -(FOOT_PCB_EDGE - 0.01), kind=Kind.ARC)).area < 1e-3
        assert (boss - offset(pcb, 0.01, kind=Kind.ARC)).area < 1e-3  # 輪は基板の内側（外周いっぱいまで）
        assert (boss & win).area < 1e-6
        assert not (bx0 - 4 < fx < bx1 + 4 and by0 - 4 < fy < by1 + 4)
        for sx, sy in screw_positions(it, PARTS, _shp(side)):
            assert math.hypot(fx - sx, fy - sy) > FOOT_WINDOW_D / 2 + 3.0
        for s in it["switches"]:
            for pad in switch_locator_holes(s):
                gap = poly_gap(rect_poly(fx, fy, 0.01, 0.01, 0.0), pad)
                assert gap >= FOOT_WINDOW_D / 2 + FOOT_PAD_GAP - 0.02  # 輪の縁からは 0.3 mm
    hull = _hull_points(np.array(feet))
    c = plates[side].center()
    n = len(hull)
    signs = [(hull[(k + 1) % n][0] - hull[k][0]) * (c.Y - hull[k][1]) - (hull[(k + 1) % n][1] - hull[k][1]) * (c.X - hull[k][0])
             for k in range(n)]
    assert all(v > 0 for v in signs) or all(v < 0 for v in signs)


@pytest.mark.parametrize("side", ["left", "right"])
def test_screw_heads_rest_on_the_plate_below_the_feet(plates, side):
    """スリムヘッドの頭はボトムプレートの裏に当たる（座面が窓や縁に掛からない）。頭はゴム足より低く、机と画面に触れない。"""
    from gen_case import FDM_HOLE_COMP, SCREW_HEAD_D, SCREW_HEAD_H, foot_proud, plate_face

    assert SCREW_HEAD_H < foot_proud(PARTS) - 0.05
    it = board_items(side, LEFT, PARTS)
    face = plate_face(side, PARTS, it)
    for sx, sy in screw_positions(it, PARTS, _shp(side)):
        seat = Pos(sx, sy) * Circle(SCREW_HEAD_D / 2) - Pos(sx, sy) * Circle((PLATE_HOLE_D + FDM_HOLE_COMP) / 2)
        assert (seat - face).area < 1e-3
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
        tip_room = Pos(sx, sy, SCREW_L - 0.1) * Cylinder(1.0, 0.2)
        assert (shells[side] & tip_room).volume < 1e-6  # ネジの先は逃げの中
        # 入口の面取り
        mouth = Pos(sx + INSERT_HOLE_D / 2 + 0.1, sy, Z["plate_t"] + 0.05) * Box(0.1, 0.1, 0.05)
        assert (shells[side] & mouth).volume < 1e-9
        skin = Pos(sx, sy, Z["deck_top"] - INSERT_TOP_SKIN / 2) * Box(1.0, 1.0, INSERT_TOP_SKIN - 0.02)
        assert (shells[side] & skin).volume == pytest.approx(skin.volume)  # 上面に穴が抜けない
        # M2 × 4 のスリムヘッド: 座面はボトムプレートの裏。先は穴の中に収まり、インサートに 2 mm 以上かかる
        tip = SCREW_L
        assert tip < Z["deck_top"] - INSERT_TOP_SKIN
        assert tip - INSERT_Z0 >= 2.0


def test_tongue_fits_groove_when_joined(shells):
    """持ち歩くとき: 右を縦の軸で 180° 回して奥の辺どうしを合わせると、重ならずに凸が凹に入る。"""
    from contour import back_wall_t
    joint_y = -back_wall_t(PARTS)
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


@pytest.mark.parametrize("side", ["left", "right"])
def test_side_magnets_are_sealed_inside_the_back_wall(shells, side):
    """横につなぐ磁石は奥の壁の中の閉じた部屋に入る。奥の面との間に皮 SIDE_MAGNET_SKIN、部屋の内側・上下にも
    材料が残り、部屋の上下の端は層の境にそろう。右の位置は左の鏡写し。"""
    from outline import JOINT_DEPTH_MM
    from gen_case import COVER_LAYER, SIDE_MAGNET_SKIN, side_magnet_positions, side_magnet_room

    def vol(a):
        return 0.0 if a is None else a.volume

    def solid(box):
        return vol(box & shells[side]) == pytest.approx(box.volume, rel=1e-3)

    d, t = PARTS["magnet"]["d"], PARTS["magnet"]["t"]
    from contour import back_wall_t
    back_t = back_wall_t(PARTS)
    room = side_magnet_room(PARTS)
    (y0, y1), (z0, z1), w = room["y"], room["z"], room["w"]
    for v in room["print_z"]:
        assert v / COVER_LAYER == pytest.approx(round(v / COVER_LAYER))
    pts = side_magnet_positions(side, PARTS, board_items(side, LEFT, PARTS))
    assert len(pts) == 4
    for x, y, zc in pts:
        assert y - t / 2 == pytest.approx(-back_t + SIDE_MAGNET_SKIN)
        e = 1e-9
        assert y0 <= y - t / 2 + e and y + t / 2 <= y1 + e and z0 <= zc - d / 2 + e and zc + d / 2 <= z1 + e
        assert vol(Pos(x, y, zc) * (Rot(90, 0, 0) * Cylinder(d / 2, t)) & shells[side]) < 1e-6
        ym, zm = (y0 + y1) / 2, (z0 + z1) / 2
        assert vol(Pos(x, ym, zm) * Box(w - 0.02, y1 - y0 - 0.02, z1 - z0 - 0.02) & shells[side]) < 1e-6  # 部屋は空
        assert solid(Pos(x, (-back_t + y0) / 2, zm) * Box(w, SIDE_MAGNET_SKIN - 0.02, z1 - z0))  # 皮
        assert solid(Pos(x, y1 + 0.5, zm) * Box(w, 0.98, z1 - z0))  # 内側
        assert solid(Pos(x, ym, z0 - 0.25) * Box(w, y1 - y0, 0.48))  # 刷るときのふた（トップケースの下の端の側）
        assert solid(Pos(x, ym, z1 + 0.25) * Box(w, y1 - y0, 0.48))  # 刷るときの床（天面の側）
        assert solid(Pos(x - w / 2 - 0.5, ym, zm) * Box(0.98, y1 - y0, z1 - z0))
        assert solid(Pos(x + w / 2 + 0.5, ym, zm) * Box(0.98, y1 - y0, z1 - z0))
    if side == "right":
        left = side_magnet_positions("left", PARTS, board_items("left", LEFT, PARTS))
        w = inner_area(PARTS, "rotated")[0]
        assert sorted(round(w - p[0], 6) for p in left) == sorted(round(p[0], 6) for p in pts)


def test_cover_coupon_contains_one_side_magnet_room():
    """トップケースの試し片は横につなぐ磁石の部屋を 1 つ以上、まるごと含み、ボトムプレートの試し片と同じ範囲で切る
    （2026-12-26 に磁石を片側 4 個にして、試し片の範囲に 2 つ入るようになった）。"""
    from gen_case import make_coupon, make_plate_coupon, side_magnet_positions, side_magnet_room

    items = board_items("left", LEFT, PARTS)
    coupon = make_coupon(PARTS, items)
    room = side_magnet_room(PARTS)
    (y0, y1), (z0, z1), w = room["y"], room["z"], room["w"]
    bb = coupon.bounding_box()
    inside = [x for x, _, _ in side_magnet_positions("left", PARTS, items) if bb.min.X + 2 < x - w / 2 and x + w / 2 < bb.max.X - 2]
    assert len(inside) >= 1
    for x in inside:
        shell = Pos(x, (y0 + y1) / 2, (z0 + z1) / 2) * Box(w + 1.0, y1 - y0 + 0.6, z1 - z0 + 0.8)
        cavity = Pos(x, (y0 + y1) / 2, (z0 + z1) / 2) * Box(w, y1 - y0, z1 - z0)
        assert (coupon & shell).volume == pytest.approx(shell.volume - cavity.volume, rel=1e-3)
    pb = make_plate_coupon(PARTS, items).bounding_box()
    assert (pb.min.X, pb.max.X) == pytest.approx((bb.min.X, bb.max.X), abs=0.01)


def test_physical_case_is_right_handed(shells):
    """書き出すケースは実物の向き（Z が上、y は奥が正）。左手側: 合わせ目の凸は奥（+y）、親指は手前（−y）。"""
    from gen_case import physical
    bb = physical(shells["left"]).bounding_box()
    from contour import back_wall_t
    assert bb.max.Y == pytest.approx(back_wall_t(PARTS) + TONGUE[2], abs=0.01)
    assert bb.min.Y < -80


@pytest.mark.parametrize("side", ["left", "right"])
def test_joined_halves_fit_on_the_ipad(shells, plates, side):
    """横につないだとき、iPad の外形から 0.08 mm より外へ出ない（2026-12-26 までは画面の輪郭の 1 mm 内側に収めていた。
    奥の壁を 1.4 mm 厚くして端が最大 0.07 mm 出るのを、使う人が了承した）。"""
    from export_3d import carry_matrix, carry_y_offset, ipad_outline

    assert (shells[side] & plates[side]).volume < 1e-6
    m = carry_matrix(side, PARTS, carry_y_offset(PARTS, _shp("left")["outer"]))
    carried = Pos(m[0][3], m[1][3]) * Rot(0, 0, 90 if side == "left" else -90) * shells[side]
    boundary = extrude(offset(ipad_outline(PARTS), 0.08, kind=Kind.ARC), 10)
    assert (carried - boundary).volume < 1e-6


@pytest.mark.parametrize("side", ["left", "right"])
def test_stack_magnets_are_sealed_inside_the_plate(plates, side):
    """重ねる磁石はボトムプレートの中の閉じた部屋に入り（刷る途中で止めて入れる）、基板には貼らない。部屋の下に床、上にふたがあり、
    ふたの上の面は基板の裏の高さ。ゴム足・ネジ・電池・基板の裏のパッドから離れている。"""
    from gen_case import (FOOT_BOSS_D, FOOT_CEIL_T, FOOT_PAD_GAP, FOOT_PCB_EDGE, FOOT_WINDOW_D, STACK_MAGNET_CAP, STACK_MAGNET_FLOOR,
                          STACK_MAGNET_N, stack_magnet_boss_d, stack_magnet_pause_z, stack_magnet_proud,
                          stack_magnet_window_d)
    from netlist import switch_locator_holes

    assert stack_magnet_proud(PARTS) == pytest.approx(-STACK_MAGNET_FLOOR)
    assert stack_magnet_pause_z(PARTS) + STACK_MAGNET_CAP == pytest.approx(Z["pcb_z0"])  # ふたの上が基板の裏
    it = board_items(side, LEFT, PARTS)
    mags = stack_magnet_positions(side, PARTS, it)
    assert len(mags) == STACK_MAGNET_N
    r = stack_magnet_window_d(PARTS) / 2
    rb = stack_magnet_boss_d(PARTS) / 2
    assert 0.2 <= 2 * r - PARTS["magnet"]["d"] <= 0.4  # 止めたときに落とし込める
    pcb = _shp(side)["pcb"]
    bx0, by0, bx1, by1 = it["battery"]
    for mx, my in mags:
        t = stack_magnet_pause_z(PARTS) - STACK_MAGNET_FLOOR  # 部屋の高さ（磁石の厚さ）
        room = Pos(mx, my, STACK_MAGNET_FLOOR + t / 2) * Cylinder(r - 0.05, t - 0.02)
        hit = plates[side] & room
        assert hit is None or hit.volume < 1e-6  # 部屋は空いている
        for z0, z1 in ((0, STACK_MAGNET_FLOOR), (STACK_MAGNET_FLOOR + t, Z["pcb_z0"])):  # 床とふた
            lid = Pos(mx, my, (z0 + z1) / 2) * Cylinder(rb - 0.05, z1 - z0 - 0.02)
            assert (plates[side] & lid).volume == pytest.approx(lid.volume, rel=1e-3)
        boss = Pos(mx, my) * Circle(rb)
        assert (boss - offset(pcb, -(FOOT_PCB_EDGE - 0.01), kind=Kind.ARC)).area < 1e-3  # 輪の上は基板
        assert not (bx0 - rb < mx < bx1 + rb and by0 - rb < my < by1 + rb)
        for fx, fy in foot_positions(side, PARTS, it):
            assert math.hypot(mx - fx, my - fy) > FOOT_WINDOW_D / 2 + r + 1.9
            assert math.hypot(mx - fx, my - fy) > FOOT_BOSS_D / 2 + rb + 0.9
        for sx, sy in screw_positions(it, PARTS, _shp(side)):
            assert math.hypot(mx - sx, my - sy) > rb + 3.9
        for s in it["switches"]:
            for pad in switch_locator_holes(s):
                assert poly_gap(rect_poly(mx, my, 0.01, 0.01, 0.0), pad) >= rb + FOOT_PAD_GAP - 0.02


def test_stacked_magnets_and_feet_face_each_other():
    """右を裏返して左に重ねると、磁石どうし・ゴム足どうしが同じ所で向かい合う。"""
    from export_3d import stack_matrix
    import numpy as np

    lm, rm = np.array(stack_matrix("left", PARTS)), np.array(stack_matrix("right", PARTS))
    for fn in (stack_magnet_positions, foot_positions):
        left = sorted(tuple(np.round((lm @ [x, y, 0, 1])[:2], 3)) for x, y in fn("left", PARTS, board_items("left", LEFT, PARTS)))
        right = sorted(tuple(np.round((rm @ [x, y, 0, 1])[:2], 3)) for x, y in fn("right", PARTS, board_items("right", LEFT, PARTS)))
        assert left == right


@pytest.mark.parametrize("side", ["left", "right"])
def test_floor_posts_carry_the_pcb_under_the_lip(shells, plates, side):
    """ボトムプレートの柱（クッション材の代わり）は基板の裏の高さまで立ち、基板の裏のパッド・穴、電池、ゴム足と磁石の窓、
    ネジを避ける。縁の柱はトップケースの縁の真下にあり、基板の縁を縁と柱ではさむ。"""
    from gen_case import (FLOOR_POST_D, FOOT_BOSS_D, FOOT_PAD_GAP, floor_post_positions, stack_magnet_boss_d)
    from netlist import switch_locator_holes

    it = board_items(side, LEFT, PARTS)
    posts = floor_post_positions(side, PARTS, it)
    r = FLOOR_POST_D / 2
    assert len(posts) >= 16
    assert plates[side].bounding_box().max.Z == pytest.approx(Z["pcb_z0"])
    pcb = _shp(side)["pcb"]
    bx0, by0, bx1, by1 = it["battery"]
    feet = foot_positions(side, PARTS, it)
    mags = stack_magnet_positions(side, PARTS, it)
    rm = stack_magnet_boss_d(PARTS) / 2
    under_lip = 0
    lip_zone = Pos(0, 0, Z["pcb_top"] - 0.05) * extrude(pcb, 0.05)
    for x, y in posts:
        top = Pos(x, y, Z["pcb_z0"] - 0.05) * Cylinder(r - 0.05, 0.04)
        assert (plates[side] & top).volume == pytest.approx(top.volume, rel=1e-3)  # 柱の上の端は基板の裏
        assert (Pos(x, y) * Circle(r) - pcb).area < 1e-3  # 基板の内側（縁の柱は外周いっぱいまで）
        assert not (bx0 - r < x < bx1 + r and by0 - r < y < by1 + r)
        for fx, fy in feet:
            assert math.hypot(x - fx, y - fy) >= FOOT_BOSS_D / 2 + r + 0.95
        for mx, my in mags:
            assert math.hypot(x - mx, y - my) >= rm + r + 0.95
        for sx, sy in screw_positions(it, PARTS, _shp(side)):
            assert math.hypot(x - sx, y - sy) >= r + 2.95
        for s in it["switches"]:
            for pad in switch_locator_holes(s):
                assert poly_gap(rect_poly(x, y, 0.01, 0.01, 0.0), pad) >= r + FOOT_PAD_GAP - 0.02
        above = Pos(x, y, 0) * Cylinder(r, 20) & lip_zone
        if above is not None and (shells[side] & above) is not None and (shells[side] & above).volume > 1e-4:
            under_lip += 1
    assert under_lip >= 12  # 縁の柱は縁の真下
