"""斜めに立てて刷るキーキャップの試し片: 向きと、手で折り取る支えの付き方。"""
import math

import pytest

from build_tilted_keycap_3mf import ANGLES, BASE_T, LIFT, placer, pose, stand, upright
from gen_keycap_fdm import FINAL, KEYCAP_H, MIKEFIVE, TOP_EDGE_C, make_keycap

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
