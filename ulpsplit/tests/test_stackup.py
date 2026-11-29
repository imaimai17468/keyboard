import pytest
from stackup import stackup

# key_stack = 0.8 + 2.0 + 1.2 = 4.0, xiao_stack = 0.8 + 2.8 = 3.6, battery_stack = 2.7 + 0.3 = 3.0
P = {
    "pcb": {"t": 0.8, "underside_clear": 0.0},
    "ulp": {"height_above_pcb": 2.0},
    "keycap": {"top_above_switch": 1.2, "homing_bump_h": 0.0},
    "xiao": {"h_total": 2.8},
    "battery": {"t": 2.7},
    "film": {"t": 0.3},
    "case": {"floor_t": 1.0, "rim_gap": 0.5},
}


def test_inner_is_max_not_sum():
    s = stackup(P)
    assert s["inner"] == pytest.approx(4.0)


def test_battery_becomes_inner_when_thickest():
    s = stackup({**P, "battery": {"t": 4.5}})
    assert s["inner"] == pytest.approx(4.8)


def test_rim_clears_keycap_with_film():
    s = stackup(P)
    assert s["rim_top"] == pytest.approx(s["key_stack"] + 0.5 + 0.3)
    assert s["total"] == pytest.approx(P["case"]["floor_t"] + max(s["inner"], s["rim_top"]))


def test_underside_solder_raises_board_parts_but_not_battery():
    s = stackup({**P, "pcb": {"t": 0.8, "underside_clear": 0.5}})
    assert s["key_stack"] == pytest.approx(4.5)
    assert s["xiao_stack"] == pytest.approx(4.1)
    assert s["battery_stack"] == pytest.approx(3.0)


def test_rim_clears_homing_bump():
    s = stackup({**P, "keycap": {"top_above_switch": 1.2, "homing_bump_h": 0.5}})
    assert s["rim_top"] == pytest.approx(4.0 + 0.5 + 0.5 + 0.3)
