import pytest
from gen_keycap import KEYCAP_MIN_WALL_MM, TOP_T_MM, keycap_min_wall, keycap_top_thickness, make_keycap

W, D = 14.8, 15.45


@pytest.fixture(scope="module")
def plain():
    return make_keycap(W, D, False)


@pytest.fixture(scope="module")
def homing():
    return make_keycap(W, D, True)


def test_keycap_outer_size_matches_parts(plain):
    bb = plain.bounding_box()
    assert (bb.size.X, bb.size.Y) == pytest.approx((W, D), abs=0.01)


def test_keycap_is_single_solid(homing):
    assert len(homing.solids()) == 1


def test_keycap_min_wall(plain):
    assert KEYCAP_MIN_WALL_MM >= 0.8
    assert keycap_min_wall(plain) >= KEYCAP_MIN_WALL_MM - 1e-3


def test_keycap_top_is_thick(plain):
    assert TOP_T_MM >= 0.8
    assert keycap_top_thickness(plain) >= TOP_T_MM - 1e-3


def test_homing_bump_adds_material(plain, homing):
    assert homing.volume > plain.volume
    assert homing.bounding_box().size.Z == pytest.approx(plain.bounding_box().size.Z + 0.5, abs=0.01)
