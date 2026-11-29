import pytest
from layout import generate, min_keycap_gap, render_print_html

PARTS = {"keycap": {"pitch_x": 17.0, "pitch_y": 17.0, "w": 15.25, "d": 15.25}}
PARAMS = {
    "col_stagger_mm": [0, 2.5, 5.0, 2.5, -2.0],
    "col_splay_deg": [0, 0, 0, 0, 0],
    "thumb": [
        {"dx_mm": -12.0, "dy_mm": 20.0, "rot_deg": 0.0},
        {"dx_mm": 6.0, "dy_mm": 21.0, "rot_deg": 10.0},
        {"dx_mm": 24.0, "dy_mm": 25.0, "rot_deg": 20.0},
    ],
    "min_gap_mm": 1.0,
}


def test_left_has_18_keys_5x3_plus_3_thumbs():
    ks = generate(PARAMS, PARTS, "left")
    assert len(ks) == 18
    assert sum(k["kind"] == "thumb" for k in ks) == 3
    assert {(k["col"], k["row"]) for k in ks if k["kind"] == "main"} == {(c, r) for c in range(5) for r in range(3)}
    assert all(k["row"] == 3 for k in ks if k["kind"] == "thumb")


def test_stagger_moves_column_up():
    ks = {(k["col"], k["row"]): k for k in generate(PARAMS, PARTS, "left")}
    assert ks[(2, 1)]["y_mm"] == pytest.approx(ks[(0, 1)]["y_mm"] - 5.0)


def test_default_params_keep_min_gap():
    assert min_keycap_gap(generate(PARAMS, PARTS, "left"), PARTS) >= PARAMS["min_gap_mm"]


def test_rotated_keys_keep_min_gap():
    params = {**PARAMS, "col_splay_deg": [8, 6, 3, 0, -3]}
    ks = generate(params, PARTS, "left")
    assert min_keycap_gap(ks, PARTS) >= params["min_gap_mm"]


def test_overlapping_keys_have_zero_gap():
    a = {"x_mm": 0.0, "y_mm": 0.0, "rot_deg": 0.0}
    b = {"x_mm": 10.0, "y_mm": 0.0, "rot_deg": 30.0}
    assert min_keycap_gap([a, b], PARTS) == 0.0


def test_gap_between_axis_aligned_neighbors():
    a = {"x_mm": 0.0, "y_mm": 0.0, "rot_deg": 0.0}
    b = {"x_mm": 17.0, "y_mm": 0.0, "rot_deg": 0.0}
    assert min_keycap_gap([a, b], PARTS) == pytest.approx(1.75)


def test_right_is_mirror_of_left():
    l, r = generate(PARAMS, PARTS, "left"), generate(PARAMS, PARTS, "right")
    for a, b in zip(l, r):
        assert b["side"] == "right" and (a["col"], a["row"]) == (b["col"], b["row"])
        assert b["x_mm"] == pytest.approx(-a["x_mm"]) and b["y_mm"] == pytest.approx(a["y_mm"])
        assert b["rot_deg"] == pytest.approx(-a["rot_deg"])


def test_print_html_uses_svg_size():
    html = render_print_html(129.54, 116.64, "見出し")
    assert "width: 129.54mm" in html and "height: 116.64mm" in html and "size: A4" in html


def test_splay_actually_pushes_columns_apart():
    params = {**PARAMS, "col_splay_deg": [8, 6, 3, 0, -3], "min_gap_mm": 3.0}
    ks = {(k["col"], k["row"]): k for k in generate(params, PARTS, "left")}
    unpushed = generate({**PARAMS, "min_gap_mm": 0.0}, PARTS, "left")
    assert ks[(4, 1)]["x_mm"] > 4 * 17.0
    assert {(k["col"], k["row"]): k for k in unpushed}[(4, 1)]["x_mm"] == pytest.approx(4 * 17.0)
