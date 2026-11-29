import json
from pathlib import Path

import pytest
from layout import generate, keycap_corners
from matrix import assign
from netlist import (SW_FP_D, SW_FP_W, XIAO_L, XIAO_USB_MM, XIAO_W, board_items, nets, poly_gap, rect_poly,
                     xiao_placement)
from outline import inner_area
from parts import load_parts

DATA = Path(__file__).resolve().parent.parent / "data"
PARTS = load_parts(DATA / "parts.json")
_PARAMS = json.loads((DATA / "layout_params.json").read_text())
LEFT = assign(generate(_PARAMS, PARTS, "left"))
RIGHT = assign(generate(_PARAMS, PARTS, "right"))


def test_netlist_col2row():
    n = nets(LEFT)
    k0 = LEFT[0]  # 列 0・段 0
    assert ("SW1", "1") in n[f"COL{k0['matrix_col']}"]
    assert ("SW1", "2") in n["K1_D"] and ("D1", "2") in n["K1_D"]
    assert ("D1", "1") in n[f"ROW{k0['matrix_row']}"]
    assert not any(pad == "3" and ref.startswith("SW") for pads in n.values() for ref, pad in pads)


def test_every_switch_reaches_xiao():
    n = nets(LEFT)
    for r in range(4):
        assert any(ref == "U1" for ref, _ in n[f"ROW{r}"])
    for c in range(5):
        assert any(ref == "U1" for ref, _ in n[f"COL{c}"])
    assert ("U1", "28") in n["BAT+"] and ("BT1", "1") in n["BAT+"]
    assert ("U1", "29") in n["GND"] and ("BT1", "2") in n["GND"]


def test_right_xiao_on_front():
    p = xiao_placement("right", LEFT, PARTS)
    assert p["front"] is True and p["rot_deg"] == pytest.approx(90.0)  # USB-C は奥（−y）


def test_xiao_usb_reaches_back_wall():
    """USB-C は奥の壁（合わせ目の側、y = 0 が壁の内側の面）に向け、口の先を壁の内側の面に合わせる。"""
    for side in ("left", "right"):
        x = xiao_placement(side, LEFT, PARTS)
        assert x["y_mm"] - XIAO_USB_MM == pytest.approx(0.0)


def _keycaps(items):
    return [keycap_corners({"x_mm": s["x_mm"], "y_mm": s["y_mm"], "rot_deg": s["rot_deg"]}, PARTS)
            for s in items["switches"]]


@pytest.mark.parametrize("side", ["left", "right"])
def test_xiao_and_battery_clear_keys(side):
    it = board_items(side, LEFT, PARTS)
    x = it["xiao"]
    xiao = rect_poly(x["x_mm"], x["y_mm"], 21.0, 17.8, x["rot_deg"])
    bx0, by0, bx1, by1 = it["battery"]
    batt = [(bx0, by0), (bx1, by0), (bx1, by1), (bx0, by1)]
    for cap in _keycaps(it):
        assert poly_gap(xiao, cap) >= 0.5
        assert poly_gap(batt, cap) >= 0.5
    assert poly_gap(xiao, batt) >= 0.5


@pytest.mark.parametrize("side", ["left", "right"])
def test_everything_inside_inner_area(side):
    iw, id_ = inner_area(PARTS, "rotated")
    it = board_items(side, LEFT, PARTS)
    pts = [p for cap in _keycaps(it) for p in cap]
    bx0, by0, bx1, by1 = it["battery"]
    pts += [(bx0, by0), (bx1, by1)]
    assert all(-1e-6 <= x <= iw + 1e-6 and -1e-6 <= y <= id_ + 1e-6 for x, y in pts)


def test_diodes_sit_in_keycap_gaps():
    it = board_items("left", LEFT, PARTS)
    for d in it["diodes"]:
        body = rect_poly(d["x_mm"], d["y_mm"], 3.7, 1.6, d["rot_deg"])
        for cap in _keycaps(it):
            assert poly_gap(body, cap) > 0.0


def test_diodes_clear_switch_footprints():
    it = board_items("left", LEFT, PARTS)
    for d in it["diodes"]:
        pads = rect_poly(d["x_mm"], d["y_mm"], 4.6, 1.4, d["rot_deg"])
        for s in it["switches"]:
            assert poly_gap(pads, rect_poly(s["x_mm"], s["y_mm"], SW_FP_W, SW_FP_D, s["rot_deg"])) >= 0.3


def test_right_board_mirrors_left():
    iw, _ = inner_area(PARTS, "rotated")
    l, r = board_items("left", LEFT, PARTS), board_items("right", LEFT, PARTS)
    for a, b in zip(l["switches"], r["switches"]):
        assert b["x_mm"] == pytest.approx(iw - a["x_mm"]) and b["y_mm"] == pytest.approx(a["y_mm"])
        assert b["rot_deg"] == pytest.approx(-a["rot_deg"])


@pytest.mark.parametrize("side", ["left", "right"])
def test_switch_copper_clears_pcb_edge(side):
    it = board_items(side, LEFT, PARTS)
    o = it["outline"]
    for s in it["switches"]:
        for x, y in rect_poly(s["x_mm"], s["y_mm"], SW_FP_W, SW_FP_D, s["rot_deg"]):
            assert o["x0"] + 0.5 <= x <= o["x1"] - 0.5 and o["y0"] + 0.5 <= y <= o["y1"] - 0.5


@pytest.mark.parametrize("side", ["left", "right"])
def test_xiao_copper_clears_pcb_edge(side):
    from netlist import XIAO_COPPER_HALF_Y
    it = board_items(side, LEFT, PARTS)
    assert it["xiao"]["y_mm"] - XIAO_COPPER_HALF_Y >= it["outline"]["y0"] + 0.5 - 1e-9


def test_xiao_and_battery_sit_next_to_keys():
    """主キーの右に、XIAO の窓をキーの開口から離せるすき間を取る。"""
    it = board_items("left", LEFT, PARTS)
    main_right = max(p[0] for s in it["switches"][:15] for p in keycap_corners(s, PARTS))
    x = it["xiao"]
    assert x["x_mm"] - XIAO_W / 2 - main_right == pytest.approx(3.0)
    bx0, _, bx1, _ = it["battery"]
    assert bx0 - main_right < 1.5
    assert max(bx1, x["x_mm"] + XIAO_W / 2) < 115.0


def test_antenna_gap_before_battery():
    """XIAO のアンテナ（USB と反対の端）の先 7 mm には電池を置かない。"""
    it = board_items("left", LEFT, PARTS)
    x = it["xiao"]
    antenna_end = x["y_mm"] + XIAO_L / 2
    assert it["battery"][1] - antenna_end >= 7.0


def test_thumb_diodes_behind_thumb_keys():
    """親指のキーのダイオードはキーの奥側に置く（手前に出すと外形が iPad の半分からはみ出す）。"""
    it = board_items("left", LEFT, PARTS)
    for k, s, d in zip(LEFT, it["switches"], it["diodes"]):
        if k["kind"] == "thumb":
            assert d["y_mm"] < s["y_mm"]
