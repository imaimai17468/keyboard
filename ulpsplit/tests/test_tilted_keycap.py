"""斜めに立てて刷るキーキャップの試し片: 向きと、手で折り取る支えの付き方。"""
import math

import pytest
from build123d import Box, Pos

from build_tilted_keycap_3mf import ANGLES, BASE_T, LIFT, lean, placer, pose, prop, stand, upright
from gen_keycap_fdm import FINAL, UPRIGHT, KEYCAP_H, MIKEFIVE, TOP_EDGE_C, make_keycap

pytestmark = pytest.mark.skipif(not MIKEFIVE.exists(), reason="元の STEP が無い")


@pytest.fixture(scope="module", params=ANGLES)
def posed(request):
    a = request.param
    return a, pose(make_keycap(notches=ANGLES.index(a) + 1, **FINAL), a), stand(a)


def test_top_face_tilts_up_and_forward(posed):
    a, cap, _ = posed
    n = max(cap.faces(), key=lambda f: f.area).normal_at()
    assert n.Z == pytest.approx(math.cos(math.radians(a)), abs=1e-3)
    assert n.Y == pytest.approx(-math.sin(math.radians(a)), abs=1e-3)
    assert cap.bounding_box().min.Z == pytest.approx(BASE_T + LIFT, abs=1e-3)


def test_stand_touches_only_intended_places(posed):
    a, cap, support = posed
    touches = (cap & support).solids()
    assert len(touches) == 7 + 3 + 4 and sum(t.volume for t in touches) < 0.3
    s, c = math.sin(math.radians(a)), math.cos(math.radians(a))
    z0 = placer(a)(0, 0)[1]
    for t in touches:
        p = t.center()
        u, w = p.Y * c + (p.Z - z0) * s, -p.Y * s + (p.Z - z0) * c  # 形の横の位置と、天面からの高さ
        assert w < -TOP_EDGE_C, "天面に触れている"
        # 爪（四隅、形の前後 6.36 mm より外・横 4.64 mm より外、天面から 0.7〜1.9 mm）には触れない
        assert not (abs(p.X) > 6.3 and 4.6 < abs(u) < 7.05 and w > -KEYCAP_H + 0.1)
    assert len((cap + support).solids()) == 1


def test_upright_stands_on_its_flat_side():
    cap = upright()
    b = cap.bounding_box()
    assert b.min.Z == pytest.approx(0, abs=1e-6) and b.size.Z == pytest.approx(16.0, abs=1e-3)
    top = max(cap.faces(), key=lambda f: f.area).normal_at()
    assert top.Y == pytest.approx(-1, abs=1e-6)  # 天面は真横（手前）を向く
    side = max((f for f in cap.faces() if abs(f.center().Z) < 1e-6), key=lambda f: f.area)
    assert side.area > 25


def test_prop_holds_the_top_wall_without_touching_clips():
    """支えは、上の端の壁の下に 1 層のすき間で入り、左右の裏の縁だけに触れる。"""
    for homing in (False, True):
        cap, support = upright(homing), prop()
        touches = (cap & support).solids()
        assert len(touches) == 2 and sum(t.volume for t in touches) < 0.03
        assert all(t.bounding_box().min.Y > KEYCAP_H - 0.05 for t in touches)
        assert support.bounding_box().max.Z == pytest.approx(14.8) and len(support.solids()) == 1
        # 爪のある高さ（横 4.64 mm より外）では、爪（中心から 6.36 mm）より 0.5 mm 以上内側
        high = [v for v in support.vertices() if v.Y < KEYCAP_H - 0.05]
        assert high and max(abs(v.X) for v in high) < 6.36 - 0.5


def test_lean_support_touches_only_the_lower_side_and_two_rim_points():
    """75° の支え: 下の側面に 7 か所、裏の縁に 2 か所だけ付く。上の端の壁とは離れ、天面と爪には触れない。"""
    for homing in (False, True):
        cap, support = lean(75, homing)
        touches = (cap & support).solids()
        low = [t for t in touches if t.bounding_box().max.Z < 2.0]
        rim = [t for t in touches if t.bounding_box().min.Z > 5.0]
        assert (len(low), len(rim), len(touches)) == (7, 2, 9) and sum(t.volume for t in touches) < 0.25
        assert all(t.bounding_box().max.Z < 11.5 for t in rim)   # 上の爪（高さ 13 mm から）より下
        assert len((cap + support).solids()) == 1
        inside = [v for v in support.vertices() if v.Z > 13]
        assert inside and max(abs(v.X) for v in inside) < 6.36 - 0.5


def test_upright_inside_is_printable_and_keeps_the_outside():
    """立てて刷る形: 外形は同じ。爪は 4 か所とも線 1 本（0.42 mm）より厚く、板の端（6.50 mm）より内側まで来る。"""
    cap, flat = make_keycap(**UPRIGHT), make_keycap(**FINAL)
    assert len(cap.solids()) == 1
    assert tuple(cap.bounding_box().size) == pytest.approx(tuple(flat.bounding_box().size), abs=0.01)
    for sx in (-1, 1):
        for sy in (-1, 1):
            hook = cap & Pos(sx * 6.0, sy * 6.49, -1.9) * Box(0.1, 0.002, 1.5)
            assert hook.bounding_box().size.Z >= 0.42 + 0.06
            assert (cap & Pos(sx * 6.0, sy * 6.38, -2.0) * Box(0.1, 0.02, 0.1)).volume == pytest.approx(0.1 * 0.02 * 0.1, rel=0.02)
