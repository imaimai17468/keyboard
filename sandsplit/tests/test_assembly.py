import pytest

from assembly import build_half, collisions
from parts import box


def test_check_detects_overlap():  # わざと重ねた 2 つの箱が衝突として出る
    parts = [("a", box(0, 10, 0, 10, 0, 10), "#888", "test"), ("b", box(5, 15, 0, 10, 0, 10), "#888", "test"),
             ("c", box(20, 30, 0, 10, 0, 10), "#888", "test")]
    hits = collisions(parts)
    assert len(hits) == 1
    assert {hits[0][0], hits[0][1]} == {"a", "b"} and hits[0][2] == pytest.approx(500.0)


def test_touching_is_not_a_collision():
    parts = [("a", box(0, 10, 0, 10, 0, 10), "#888", "test"), ("b", box(10, 20, 0, 10, 0, 10), "#888", "test")]
    assert collisions(parts) == []


def test_half_has_every_part():
    names = [p[0] for p in build_half("left", "lcd")]
    for n in ("bottom", "pcb", "plate", "lcd", "xiao", "battery", "battery_holder", "boost"):
        assert n in names
    assert sum(n.startswith("keycap") for n in names) == 18
    assert sum(n.startswith("spacer") for n in names) >= 6


def test_only_rubber_feet_below_bottom():
    for name, shape, _c, _cat in build_half("left", "pad"):
        if not name.startswith("foot"):
            assert shape.bounding_box().min.Z >= -1e-6, name


@pytest.mark.parametrize("side,module", [("left", "lcd"), ("right", "pad"), ("left", "pad"), ("right", "lcd")])
def test_no_collisions(side, module):
    assert collisions(build_half(side, module)) == []


def test_thicker_lcd_still_fits():
    assert collisions(build_half("left", "lcd", lcd_t=5.0)) == []
