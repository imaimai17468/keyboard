import pytest
from build123d import Box, Pos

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
    """壁はノズル 3 本分以上、天板は純正の 0.70 mm。"""
    assert (KEYCAP_W - POCKET_W) / 2 >= 3 * NOZZLE
    assert (KEYCAP_W - POCKET_D) / 2 >= 3 * NOZZLE
    col = Pos(3.0, 3.0, -KEYCAP_H / 2) * Box(0.2, 0.2, KEYCAP_H + 1)
    assert (plain & col).volume / 0.04 == pytest.approx(TOP_T, abs=0.01)


def test_pocket_offset_changes_the_grip():
    big = make_keycap(0.15)
    small = make_keycap(-0.15)
    assert small.volume - big.volume == pytest.approx(
        ((POCKET_W + 0.15) * (POCKET_D + 0.15) - (POCKET_W - 0.15) * (POCKET_D - 0.15)) * (KEYCAP_H - TOP_T), rel=0.02)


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
