"""試し片の条件。動く部品の置き方ごとに、共通部分の体積とすき間を見る。"""
import math
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import trial as T  # noqa: E402

RAD = math.radians


@pytest.fixture(scope="module")
def body():
    return T.body()


def test_folded_parts_are_separate_and_sit_on_the_bed(body):
    l, a = T.posed(0, 0)
    for p in (body, l, a):
        assert len(p.solids()) == 1
        assert p.bounding_box().min.Z == pytest.approx(0, abs=1e-6)
    assert min(l.distance_to(body), a.distance_to(body), a.distance_to(l)) == pytest.approx(T.GAP, abs=0.011)
    assert max(l.bounding_box().max.X, a.bounding_box().max.X) <= T.W


@pytest.mark.parametrize("deg", T.ANGLES)
def test_seated_without_clash_and_holds(body, deg):
    phi, (r, psi) = T.leg_angle(deg), T.seat(deg)
    l, a = T.posed(phi, psi)
    assert T.overlap(body, l) < 1e-3 and T.overlap(body, a) < 1e-3 and T.overlap(l, a) < 5e-3
    assert math.degrees(T.tilt(phi)) == pytest.approx(deg, abs=0.01)
    assert T.overlap(T.posed(phi - RAD(1.5), psi)[0], a) > 0.1          # 足を閉じようとすると、棒に当たって止まる
    assert T.turn(a, 0, 0, -RAD(deg)).bounding_box().min.Z > 1.0        # 棒は机に触れない


@pytest.mark.parametrize("deg", T.ANGLES)
def test_arm_falls_into_the_notch_when_the_leg_opens(deg):
    """足をその角度より 2.5° 多く開くと、棒は自分の重さで溝に落ちる。戻すと溝の壁で止まる。"""
    phi, (r, psi) = math.degrees(T.leg_angle(deg)), T.seat(deg)
    def spot(p):
        q = T.drop(RAD(p))
        x, z = T.SX + T.REACH * math.cos(T.REST - q) - T.HX, T.SZ + T.REACH * math.sin(T.REST - q) - T.PZ
        return x * math.cos(RAD(p)) - z * math.sin(RAD(p)), x * math.sin(RAD(p)) + z * math.cos(RAD(p)) + T.PZ
    assert spot(phi - 1)[1] > T.SEAT + 0.6                              # 手前では、まだ歯の坂に載っている
    rr, h = spot(phi + 2.5)
    assert rr < r and h < T.SEAT + 0.5


@pytest.mark.parametrize("deg", T.ANGLES)
def test_load_pushes_the_arm_into_the_notch(deg):
    """溝の壁が棒を押す力は、棒の先を下げる（溝に押し込む）向きに働く。"""
    phi, (_, psi) = T.leg_angle(deg), T.seat(deg)
    ux, uz = math.cos(T.REST - psi), math.sin(T.REST - psi)
    nx, nz = -math.cos(phi), math.sin(phi)                              # 壁が棒を押す向き（足の軸の側へ）
    assert ux * nz - uz * nx < 0


@pytest.mark.parametrize("deg", (0, 30, 60, 90))
def test_arm_swings_clear_of_the_body(body, deg):
    assert T.overlap(body, T.posed(0, RAD(deg))[1]) < 1e-3


@pytest.mark.parametrize("deg", (20, 40, 60))
def test_leg_swings_clear_of_the_body(body, deg):
    assert T.overlap(body, T.posed(RAD(deg), 0)[0]) < 1e-3
    assert T.overlap(*T.posed(RAD(deg), 0)) < 1e-3                      # 裏返して棒が戻った状態なら、足を閉じられる


def test_teeth_are_wide_enough():
    rs = [T.seat(a)[0] for a in T.ANGLES]
    assert all(a - b > 2.5 for a, b in zip(rs, rs[1:]))


def test_inner_keys_do_not_tip_it():
    """足の先より内側に出る長さが、幅の 2 割より短い。"""
    for deg in T.ANGLES:
        assert T.W - (T.HX + T.LEG_L * math.cos(T.leg_angle(deg))) < 0.2 * T.W
