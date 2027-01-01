"""試し片の条件。動く部品の置き方ごとに、共通部分の体積が 0 であることを見る。"""
import math
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import trial as T  # noqa: E402

EPS = 1e-3


@pytest.fixture(scope="module", params=T.GAPS)
def rail(request):
    return request.param, T.rail(request.param)


def test_folded_parts_are_separate_and_sit_on_the_bed(rail):
    g, body = rail
    l, a = T.posed(g, 0, 0)
    for p in (body, l, a):
        assert len(p.solids()) == 1
        assert p.bounding_box().min.Z == pytest.approx(0, abs=1e-6)
    assert min(l.distance_to(body), a.distance_to(body), a.distance_to(l)) == pytest.approx(g, abs=0.011)
    assert max(l.bounding_box().max.X, a.bounding_box().max.X) <= T.W


@pytest.mark.parametrize("deg", T.ANGLES)
def test_seated_without_clash(rail, deg):
    g, body = rail
    phi, (x, psi) = T.leg_angle(deg), T.seat(deg)
    l, a = T.posed(g, phi, psi)
    assert (T.overlap(body, l), T.overlap(body, a), T.overlap(l, a)) == pytest.approx((0, 0, 0), abs=EPS)
    assert math.degrees(T.tilt(phi)) == pytest.approx(deg, abs=0.01)
    # 足を 4° 閉じる（棒を押し上げる）と、棒が溝の右の壁か奥に当たる＝荷重で閉じない
    l2, a2 = T.posed(g, phi - math.radians(4), psi)
    assert T.overlap(body, a2) > 0.1


def test_clash_check_catches_an_overlap(rail):
    g, body = rail
    l, a = T.posed(g, 0, math.radians(40))      # たたんだまま棒だけ起こすと天井に当たる
    assert T.clash(body, l, a) > 1


@pytest.mark.parametrize("deg", T.ANGLES)
def test_can_be_opened_and_hooked(rail, deg):
    """足を開く → 棒を起こす → 先を溝に入れる、の順に通れる。"""
    g, body = rail
    phi, (x, psi) = T.leg_angle(deg), T.seat(deg)
    low = T.ROOF - T.TIP_R - 0.05
    far, psi0 = T.from_tip(x, low)
    path = [(far * k / 6, -far * k / 6) for k in range(7)]                        # 足と棒が一緒に開く
    path += [(far, -far + (psi0 + far) * k / 6) for k in range(1, 7)]             # 棒を、先が天井に触れる所まで起こす
    path += [T.from_tip(x - 0.01, low + (T.SEAT_Z - low) * k / 5) for k in range(1, 6)]   # 溝に入れる
    assert path[-1] == pytest.approx((phi, psi), abs=0.01)
    bad = [(round(math.degrees(p)), round(math.degrees(q)), round(v, 2)) for p, q in path if (v := T.clash(body, *T.posed(g, p, q))) > EPS]
    assert not bad


def test_inner_keys_do_not_tip_it():
    """足の先より内側に出る長さが、幅の 2 割より短い。"""
    for deg in T.ANGLES:
        assert T.W - (T.HX + T.LEG_L * math.cos(T.leg_angle(deg))) < 0.2 * T.W


def test_slides_to_the_next_notch():
    """5° の溝から、足を開くだけで先が次の溝へ進む（外側の斜めの面に沿って下がれる）。逆向きは垂直な壁で止まる。"""
    xs = [T.seat(a)[0] for a in T.ANGLES]
    assert xs == sorted(xs, reverse=True)
    for (a, x), nxt in zip(zip(T.ANGLES, xs), xs[1:]):
        left = x - T.TIP_R / math.sin(T.seat(a)[1]) - (T.SEAT_Z - T.ROOF) / math.tan(T.seat(a)[1]) - 0.3
        assert left - (nxt + T.TIP_R) >= 1.0      # 溝の間に残る天井の幅
