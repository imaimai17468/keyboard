from layout import generate
from matrix import COL_PINS, ROW_PINS, XIAO_NRF, assign
from test_layout import PARAMS, PARTS

LEFT = generate(PARAMS, PARTS, "left")
RIGHT = generate(PARAMS, PARTS, "right")


def test_each_key_has_unique_cell():
    ks = assign(LEFT)
    cells = [(k["matrix_row"], k["matrix_col"]) for k in ks]
    assert len(set(cells)) == 18
    assert all(0 <= r <= 3 and 0 <= c <= 4 for r, c in cells)


def test_thumbs_use_row_3_columns_1_to_3():
    thumbs = [k for k in assign(LEFT) if k["kind"] == "thumb"]
    assert sorted((k["matrix_row"], k["matrix_col"]) for k in thumbs) == [(3, 1), (3, 2), (3, 3)]


def test_pins_fit_xiao_edge_and_avoid_reserved():
    assert len(ROW_PINS) == 4 and len(COL_PINS) == 5
    assert set(ROW_PINS + COL_PINS) <= {f"D{i}" for i in range(11)}
    assert len(set(ROW_PINS + COL_PINS)) == 9
    assert all(p in XIAO_NRF for p in ROW_PINS + COL_PINS)


def test_right_half_uses_same_pins_and_mirrored_columns():
    l, r = assign(LEFT), assign(RIGHT)
    for a, b in zip(l, r):
        assert (a["matrix_row"], a["matrix_col"]) == (b["matrix_row"], b["matrix_col"])
        assert b["x_mm"] == -a["x_mm"]
