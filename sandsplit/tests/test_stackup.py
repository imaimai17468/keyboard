import pytest

from parts import HOTSWAP_T
from stackup import zlevels


def test_mx_spacing():
    z = zlevels(battery_t=4.5, lcd_t=4.0)
    assert z["plate1"] - z["pcb1"] == pytest.approx(5.0)
    assert z["module_top"] == pytest.approx(z["plate1"])


def test_board_thicknesses():
    z = zlevels(battery_t=4.5, lcd_t=4.0)
    assert z["bottom0"] == pytest.approx(0.0)
    assert z["bottom1"] - z["bottom0"] == pytest.approx(1.6)
    assert z["pcb1"] - z["pcb0"] == pytest.approx(1.6)
    assert z["plate1"] - z["plate0"] == pytest.approx(1.5)


def test_socket_clears_bottom():  # ホットスワップソケット（基板の裏）と底板のすき間 0.5 mm 以上
    z = zlevels(battery_t=4.5, lcd_t=4.0)
    assert (z["pcb0"] - HOTSWAP_T) - z["bottom1"] >= 0.5 - 1e-9


@pytest.mark.parametrize("battery_t", [3.0, 4.5, 6.0])
def test_battery_fits_under_pcb(battery_t):  # 電池を基板の裏に置くとき、底板との間に 0.4 mm 以上
    z = zlevels(battery_t=battery_t, lcd_t=4.0)
    assert z["pcb0"] - z["bottom1"] >= battery_t + 0.4 - 1e-9


def _size(shape):
    b = shape.bounding_box()
    return (round(b.size.X, 2), round(b.size.Y, 2), round(b.size.Z, 2))


def test_module_sizes():
    from parts import lcd_module, trackpad_tps43
    assert _size(trackpad_tps43())[:2] == (40.3, 43.3)
    assert _size(trackpad_tps43())[2] == pytest.approx(2.03)
    for t in (4.6, 5.0):
        assert _size(lcd_module(t)) == (28.8, 52.36, t)


def test_lcd_level_follows_thickness():
    a, b = zlevels(battery_t=4.0, lcd_t=4.6), zlevels(battery_t=4.0, lcd_t=5.0)
    assert a["module_top"] - a["lcd0"] == pytest.approx(4.6)
    assert b["lcd0"] == pytest.approx(a["lcd0"] - 0.4)
    assert a["module_top"] - a["pad0"] == pytest.approx(2.03)
