from pathlib import Path

import pytest
from build123d import Box, Pos, Rot, import_step

from gen_keycap_fdm import CLIP_TRIALS, COUPON_OFFSETS, FINAL, HOMING_GROOVE, MIKEFIVE, MIKEFIVE_TRIALS, KEYCAP_H, KEYCAP_W, POCKET_D, POCKET_W, TOP_T, coupon, make_keycap, plate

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
    # 0.3 mm の深さは刷ると指でほぼ分からなかった（2026-12-30）。深くしても、天板を 0.1 mm の層 3 枚分は残す
    col = Pos(0, 0, -KEYCAP_H / 2) * Box(0.2, 0.2, KEYCAP_H + 1)
    left = (homing & col).volume / 0.04
    assert HOMING_GROOVE[2] >= 0.4 - 1e-9 and left == pytest.approx(TOP_T - HOMING_GROOVE[2], abs=0.01) and left >= 0.3 - 1e-3


def test_coupon_has_seven_marked_sizes():
    c = coupon()
    assert len(c.solids()) == len(COUPON_OFFSETS) == 7
    vols = [s.volume for s in sorted(c.solids(), key=lambda s: s.center().X)]
    assert all(a > b for a, b in zip(vols, vols[1:]))  # 左ほど内側が小さい（肉が多い）
    assert c.bounding_box().min.Z == pytest.approx(0.0, abs=1e-6)


@pytest.mark.skipif(not MIKEFIVE.exists(), reason="mikefive の STEP が無い")
def test_plate_fits_the_p2s_bed():
    p = plate()
    assert len(p.solids()) == 40
    bb = p.bounding_box()
    assert bb.size.X < 250 and bb.size.Y < 250
    vols = sorted(round(s.volume, 2) for s in p.solids())
    assert vols[1] < vols[2] - 1 and vols[2] == pytest.approx(vols[-1], abs=0.02)  # 溝のある F・J 用が 2 個、残りは同じ形
    assert vols[-1] == pytest.approx(make_keycap(**FINAL).volume, abs=0.02)


STEP = Path(__file__).resolve().parent.parent / "build/ref/pg1316s/PG1316S.step"


CASES = [("wall", None)] + [("clip", c) for c in CLIP_TRIALS] + [("mikefive", c) for c in MIKEFIVE_TRIALS]


def _cap(style, clip):
    return make_keycap(style="wall") if clip is None else make_keycap(style=style, clip=clip)


@pytest.mark.skipif(not STEP.exists(), reason="スイッチの STEP が無い")
@pytest.mark.parametrize("style,clip", CASES)
def test_switch_plates_can_spread_while_pressed(style, clip):
    """押すと板が倒れて横に広がる。横に 0.25 mm ずれてはまっていても、押し切る（1.8 mm）まで板にも底板にも当たらない。"""
    if style == "mikefive" and not MIKEFIVE.exists():
        pytest.skip("mikefive の STEP が無い")
    solids = import_step(str(STEP)).solids()
    base, wing = (Pos(-4.755, -6.265, -10.24) * solids[i] for i in (0, 7))
    pivot = Pos(1.52, 0, 1.05)  # 板の根元の軸
    rest = wing.bounding_box().max.Z
    cap = _cap(style, clip)
    widest = drop = 0.0
    for deg in range(0, 22, 3):
        w = pivot * (Rot(0, deg, 0) * (pivot.inverse() * wing))
        bb = w.bounding_box()
        widest, drop = max(widest, 2 * bb.max.X), rest - bb.max.Z
        for dx in ((0.0,) if style == "mikefive" else (-0.25, 0.0, 0.2)):  # 自分の形は、横にずれてはまっても当たらないようにした
            c = Pos(dx, 0, bb.max.Z + TOP_T) * cap
            for name, part in (("plate", w), ("base", base)):
                hit = c & part
                assert hit is None or hit.volume < 0.002, (style, name, deg, dx, hit.volume)
    assert 1.6 < drop < 2.0 and 13.55 < widest < 13.7


@pytest.mark.parametrize("clip", CLIP_TRIALS)
def test_clip_hooks_reach_under_the_plate_ends(clip):
    """爪の先は板の端（縦 13.00 mm）の内側まで来る。面は斜めで、板の端の下の角（天板の裏から 1.00 mm）から 0.13 mm 以上離れる。"""
    c = make_keycap(style="clip", clip=clip)
    assert len(c.solids()) == 1
    assert c.bounding_box().size.X == pytest.approx(KEYCAP_W, abs=0.01)
    for sx in (-1, 1):
        for sy in (-1, 1):
            tip = Pos(sx * 5.7, sy * 6.40, -TOP_T - clip[0] - 0.19) * Box(0.5, 0.02, 0.02)
            gap = Pos(sx * 5.7, sy * 6.45, -TOP_T - 0.565) * Box(1.0, 0.1, 1.13)
            assert (c & tip).volume == pytest.approx(0.5 * 0.02 * 0.02, rel=0.01)
            free = c & gap
            assert free is None or free.volume < 1e-6


@pytest.mark.skipif(not MIKEFIVE.exists(), reason="mikefive の STEP が無い")
@pytest.mark.parametrize("clip", MIKEFIVE_TRIALS)
def test_mikefive_inside_keeps_our_outside(clip):
    """外形・高さ・天板は今のまま、1 つの塊で、爪が 4 か所に残る。"""
    c = make_keycap(style="mikefive", clip=clip)
    bb = c.bounding_box()
    assert len(c.solids()) == 1
    assert (bb.size.X, bb.size.Y, bb.size.Z) == pytest.approx((KEYCAP_W, KEYCAP_W, KEYCAP_H), abs=0.01)
    col = Pos(3.0, 3.0, -KEYCAP_H / 2) * Box(0.2, 0.2, KEYCAP_H + 1)
    assert (c & col).volume / 0.04 == pytest.approx(TOP_T, abs=0.01)
    f, relief = clip
    for sx in (-1, 1):
        for sy in (-1, 1):
            hook = Pos(sx * 5.9 * f, sy * 6.40 * f, -TOP_T - 1.24) * Box(0.4, 0.04, 0.02)
            assert (c & hook).volume == pytest.approx(0.4 * 0.04 * 0.02, rel=0.02)
            above = Pos(sx * 5.9 * f, sy * 6.40 * f, -TOP_T - 1.10 - relief / 2 + 0.03) * Box(0.4, 0.04, max(relief, 0.02))
            free = c & above
            assert free is None or free.volume < 1e-6
