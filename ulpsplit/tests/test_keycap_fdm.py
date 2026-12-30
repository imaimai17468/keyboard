from pathlib import Path

import pytest
from build123d import Box, Pos, Rot, import_step

from gen_keycap_fdm import COUPON_OFFSETS, KEYCAP_H, KEYCAP_W, POCKET_D, POCKET_W, TOP_T, coupon, make_keycap, plate

NOZZLE = 0.4


@pytest.fixture(scope="module")
def plain():
    return make_keycap(0.0)


def test_outer_size_matches_the_kailh_keycap(plain):
    """外形と高さは純正と同じ（トップケースの 17 mm の穴と、本体の厚さを変えない）。"""
    bb = plain.bounding_box()
    assert (bb.size.X, bb.size.Y, bb.size.Z) == pytest.approx((KEYCAP_W, KEYCAP_W, KEYCAP_H), abs=0.01)
    assert bb.max.Z == pytest.approx(0.0, abs=1e-6)


def test_single_solid_without_overhangs(plain):
    """1 つの塊で、天面を台に付けたとき内側の穴は上に開く（天板の下に浮いた所が無い）。"""
    assert len(plain.solids()) == 1
    probe = Pos(0, 0, -KEYCAP_H + 0.05) * Box(POCKET_W - 1, POCKET_D - 1, 0.1)
    hit = plain & probe
    assert hit is None or hit.volume < 1e-6  # スカートの下端の中は空いている


def test_walls_and_top_are_printable(plain):
    """つかむ縦の壁はノズル 3 本分以上、触れない横の壁は 2 本分以上、天板は純正の 0.70 mm。"""
    assert (KEYCAP_W - POCKET_W) / 2 >= 2 * NOZZLE
    assert (KEYCAP_W - POCKET_D) / 2 >= 3 * NOZZLE
    col = Pos(3.0, 3.0, -KEYCAP_H / 2) * Box(0.2, 0.2, KEYCAP_H + 1)
    assert (plain & col).volume / 0.04 == pytest.approx(TOP_T, abs=0.01)


def test_pocket_offset_changes_the_grip():
    big = make_keycap(0.15)
    small = make_keycap(-0.15)
    assert small.volume - big.volume == pytest.approx(
        POCKET_W * 0.30 * (KEYCAP_H - TOP_T), rel=0.02)  # 縦だけが変わる


def test_homing_groove_is_cut_into_the_top(plain):
    homing = make_keycap(0.0, homing=True)
    assert homing.volume < plain.volume
    assert homing.bounding_box().max.Z == pytest.approx(0.0, abs=1e-6)  # 天面より上に出ない（サポートが要らない）


def test_coupon_has_seven_marked_sizes():
    c = coupon()
    assert len(c.solids()) == len(COUPON_OFFSETS) == 7
    vols = [s.volume for s in sorted(c.solids(), key=lambda s: s.center().X)]
    assert all(a > b for a, b in zip(vols, vols[1:]))  # 左ほど内側が小さい（肉が多い）
    assert c.bounding_box().min.Z == pytest.approx(0.0, abs=1e-6)


def test_plate_fits_the_p2s_bed():
    p = plate(0.0)
    assert len(p.solids()) == 40
    bb = p.bounding_box()
    assert bb.size.X < 250 and bb.size.Y < 250


STEP = Path(__file__).resolve().parent.parent / "build/ref/pg1316s/PG1316S.step"


@pytest.mark.skipif(not STEP.exists(), reason="スイッチの STEP が無い")
@pytest.mark.parametrize("style", ["wall", "clip"])
def test_switch_plates_can_spread_while_pressed(style):
    """押すと板が倒れて横に広がる。押し切る（1.8 mm）まで、板にも底板にも当たらない。"""
    solids = import_step(str(STEP)).solids()
    base, wing = (Pos(-4.755, -6.265, -10.24) * solids[i] for i in (0, 7))
    pivot = Pos(1.52, 0, 1.05)  # 板の根元の軸
    rest = wing.bounding_box().max.Z
    cap = make_keycap(style=style)
    widest = drop = 0.0
    for deg in range(0, 22, 3):
        w = pivot * (Rot(0, deg, 0) * (pivot.inverse() * wing))
        bb = w.bounding_box()
        widest, drop = max(widest, 2 * bb.max.X), rest - bb.max.Z
        c = Pos(0, 0, bb.max.Z + TOP_T) * cap
        for name, part in (("plate", w), ("base", base)):
            hit = c & part
            assert hit is None or hit.volume < 0.002, (style, name, deg, hit.volume)
    assert 1.6 < drop < 2.0 and 13.55 < widest < POCKET_W - 0.3


def test_clip_hooks_reach_under_the_plate_ends():
    """爪の先は板の端（縦 13.00 mm）の内側まで来る。1 つの塊で、外形は変わらない。"""
    c = make_keycap(style="clip")
    assert len(c.solids()) == 1
    assert c.bounding_box().size.X == pytest.approx(KEYCAP_W, abs=0.01)
    for sx in (-1, 1):
        for sy in (-1, 1):
            hook = Pos(sx * 5.7, sy * 6.45, -TOP_T - 1.2) * Box(0.5, 0.08, 0.1)
            gap = Pos(sx * 5.7, sy * 6.45, -TOP_T - 0.5) * Box(1.0, 0.08, 0.8)
            assert (c & hook).volume == pytest.approx(0.5 * 0.08 * 0.1, rel=0.01)
            free = c & gap
            assert free is None or free.volume < 1e-6
