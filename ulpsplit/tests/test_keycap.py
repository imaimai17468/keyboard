import pytest
from gen_keycap import CHERRY_STEP

if not CHERRY_STEP.exists():  # git の管理外。取り方は ulpsplit/docs/parts.md（Keeb Supply が配る ulp_cap.stp）
    pytest.skip(f"{CHERRY_STEP} が無い", allow_module_level=True)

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



def _opening(part, axis, at, z):
    """内側の開口の幅。axis 方向の細い棒（0.05 mm 角）を、もう片方の座標 at・高さ z に通して測る。"""
    from build123d import Box, Pos
    strip = Pos(0, at, z) * Box(30, 0.05, 0.05) if axis == "x" else Pos(at, 0, z) * Box(0.05, 30, 0.05)
    c = (lambda v: v.X) if axis == "x" else (lambda v: v.Y)
    sol = (part & strip).solids()
    lo = [c(x.bounding_box().max) for x in sol if c(x.bounding_box().center()) < 0]
    hi = [c(x.bounding_box().min) for x in sol if c(x.bounding_box().center()) > 0]
    return min(hi) - max(lo)


@pytest.mark.parametrize("z", [-0.3, -0.8])
def test_opening_matches_switch_orientation(plain, z):
    # 4 つの角の近く（中央のカムを避ける）で、横はスイッチの 13.08 mm、奥行きは 13.6 mm より広い
    assert _opening(plain, "x", 5.5, z) >= 13.08 + 0.1
    assert _opening(plain, "y", 5.5, z) >= 13.6 + 0.1
    assert _opening(plain, "y", 5.5, z) > _opening(plain, "x", 5.5, z)


def test_added_material_stays_clear_of_switch(plain):
    """純正のキャップに足した肉が、スイッチの本体（13.08 × 13.6 mm）に入り込まない。"""
    from build123d import Box, Pos
    from gen_keycap import _cherry
    cap, _, bottom = _cherry()
    added = plain - cap.solids()[0]
    z0, z1 = bottom, 0.0
    body = Pos(0, 0, (z0 + z1) / 2) * Box(13.08, 13.6, z1 - z0)
    assert (added & body).volume < 1e-6


def test_orientation_notch_on_cam_side(plain):
    """カムの側（+x）のスカートの下端に、向きの印の切り欠きがある。反対側（−x）には無い。"""
    from build123d import Box, Pos
    from gen_keycap import NOTCH
    bb = plain.bounding_box()
    w, h = NOTCH[0], NOTCH[2]
    probe = lambda x: (plain & (Pos(x, 0, bb.min.Z + h / 2) * Box(1.0, w * 0.8, h * 0.8))).volume  # noqa: E731
    xo = bb.max.X - 0.5
    assert probe(xo) < probe(-xo) - 1e-3
