"""サンドイッチ型の組み立ての条件。置き方ぜんぶのぶつかりは scripts/assembly.py が調べる（約 1 分）。"""
import math
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import assembly as A  # noqa: E402
import parts as PT  # noqa: E402
from build123d import Pos  # noqa: E402


@pytest.fixture(scope="module")
def base():
    return A.base_plate()


def test_stack_is_12_6():
    assert A.BASE_T + A.GAP_T + A.PCB_T + 5.0 == pytest.approx(12.6)
    assert A.thickness() == 12.6
    assert max(A.column_plate().bounding_box().max.Z, A.thumb_plate().bounding_box().max.Z, A.cover_with_module("pad").bounding_box().max.Z) == pytest.approx(12.6)


def test_every_plate_is_one_piece(base):
    for s in (base, A.window_plate(), A.column_plate(), A.column_pcb(), A.thumb_plate(), A.thumb_pcb(), A.bay_plate(), A.hub_pcb(), A.power_pcb()):
        assert len(s.solids()) == 1


def test_only_rubber_feet_go_below_the_bottom_plate():
    for p in A.base_parts("pad") + A.base_parts("lcd"):
        assert p.shape.bounding_box().min.Z >= (-2.21 if p.name == "feet" else -1e-6), p.name
    assert A.col_screws(0, 0).bounding_box().min.Z >= 0


def test_screws_hold_the_inserts():
    into = A.SCREW_LEN - (A.BASE_T - A.CB_D)
    assert 2.5 <= into <= 3.2          # インサート 3.0 に 2.5 以上かかり、穴の底（3.2）に当たらない
    assert 2.5 <= 4.0 - (2.0 - 0.8) <= 3.2     # カバーのネジ × 4


@pytest.mark.parametrize("i", range(5))
def test_column_rests_on_the_bottom_plate_and_cannot_turn(base, i):
    """どの高さでも、下の両方の脚と上の両方の脚がボトムプレートに載り、突起が長穴の中にある。"""
    for dy in (0.0, 3.0, 6.0, 9.0, 12.0):
        x, y = A.COL_X[i], A.col_y(i) + dy
        for sx in (-1, 1):
            a, b = sorted((sx * A.W / 2, sx * (A.W / 2 - A.WALL)))
            foot = A.box(x + a, x + b, y - A.LS / 2, y + A.RAIL_Y1, A.BASE_T - 0.1, A.BASE_T)
            hit = base & foot
            assert hit and hit.volume / 0.1 > 3.0, (i, dy, sx, "下の脚")
        nub = Pos(x, y, 0) * A.cyl(A.COL_SCREW_X, A.COL_SCREW_Y, A.Z0 - A.NUB_H, A.Z0, A.NUB_D)
        hit = base & nub
        assert not hit or hit.volume < 1e-6
        side = Pos(x + 0.3, y, 0) * A.cyl(A.COL_SCREW_X, A.COL_SCREW_Y, A.Z0 - A.NUB_H, A.Z0, A.NUB_D)
        assert (base & side).volume > 0.01     # 横へ 0.3 動こうとすると長穴の縁に当たる


def test_overlap_is_detected():
    """ぶつかりの測り方が働くか: わざとソケットを柱へ寄せると見つかる。"""
    assert A.vol(A.column_plate(), Pos(0, A.P, A.Z_PCB) * PT.hotswap_socket()) == 0
    assert A.vol(A.column_plate(), Pos(-1.5, -A.P + 3.0, A.Z_PCB) * PT.hotswap_socket()) > 0.1


def test_pressing_an_outer_key_does_not_tip_it():
    """列と親指をどこへ動かしても、いちばん外のキーの中心を 500 gf で押して浮かない（足の囲みの辺まわりのつり合い）。"""
    print("倒す力 / 支える力", round(A.tip_ratio(A.foot_points()), 2), A.foot_points())
    assert len(A.foot_points()) == 5
    assert A.tip_ratio(A.foot_points()) < 0.8


def test_lcd_up_to_5_mm_fits():
    assert A.Z_COV1 - 5.0 >= A.Z_BAY_TOP - 1e-6
    assert A.Z_BAY_TOP - (A.Z_BAT + PT.BAT_T) >= 0.5    # 電池の上の空き


METAL = {"base", "base_screws", "cover_screws", "post_inserts", "power_switch", "battery_socket", "battery", "trackpad", "lcd"}


@pytest.mark.parametrize("module", ["pad", "lcd"])
def test_no_metal_over_or_under_the_antenna(module):
    """左手と右手（鏡）のどちらのアンテナの位置でも、真上・真下に金属が無く、いちばん近い金属まで 2.5 mm 以上ある。"""
    parts = [p for p in A.base_parts(module) if p.name in METAL]
    assert {p.name for p in parts} >= METAL - {"lcd", "trackpad"}
    for (x, y) in A.ANT:
        chip = A.box(x - 0.8, x + 0.8, y - 1.5, y + 1.5, -5, 40)
        for p in parts:
            assert A.vol(p.shape, chip) == 0, (module, p.name)
            d = p.shape.distance_to(chip)
            print(module, (round(x, 1), round(y, 1)), p.name, round(d, 1))
            assert d >= 2.5, (module, p.name, d)


def test_metal_bottom_plate_does_not_touch_the_solder_side():
    """真鍮と、基板の裏・切りそろえた足・ソケットのあいだに空きがある。"""
    assert A.Z_HUB - A.TAPE == pytest.approx(1.0) and A.TAPE >= 0.2
    pins = A.Z_HUB_TOP - PT.HUB_T - PT.PIN_CUT
    assert pins - A.Z_PINS >= 0.3
    assert A.Z_PCB - PT.HOTSWAP_T - A.BASE_T >= 1.0
