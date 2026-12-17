import json
from itertools import combinations
from pathlib import Path

import pytest
from conftest import poly

from layout import generate, keycap_corners

PARAMS = json.loads((Path(__file__).resolve().parent.parent / "data" / "layout_params.json").read_text())


def test_counts():
    keys = generate(PARAMS, "left")
    assert len(keys) == 18
    assert sum(k["row"] == 3 for k in keys) == 3
    assert len({k["id"] for k in keys}) == 18


def test_pitch_and_stagger():
    keys = {(k["col"], k["row"]): k for k in generate(PARAMS, "left")}
    assert keys[(1, 0)]["x_mm"] - keys[(0, 0)]["x_mm"] == pytest.approx(19.05)
    assert keys[(0, 1)]["y_mm"] - keys[(0, 0)]["y_mm"] == pytest.approx(19.05)
    for c in range(5):
        assert keys[(c, 0)]["y_mm"] - keys[(2, 0)]["y_mm"] == pytest.approx(PARAMS["col_stagger_mm"][c])


@pytest.mark.parametrize("side", ["left", "right"])
def test_keycaps_do_not_overlap(side):
    caps = [poly(keycap_corners(k)) for k in generate(PARAMS, side)]
    for a, b in combinations(caps, 2):
        assert a.distance_to(b) >= 0.5


def test_keycap_corners_square_and_rotated():
    pts = keycap_corners({"x_mm": 10.0, "y_mm": 5.0, "rot_deg": 0.0})
    assert poly(pts).area == pytest.approx(18.0 * 18.0)
    assert min(p[0] for p in pts) == pytest.approx(1.0)
    rot = keycap_corners({"x_mm": 0.0, "y_mm": 0.0, "rot_deg": 45.0})
    assert max(p[0] for p in rot) == pytest.approx(9.0 * 2 ** 0.5)


def test_right_is_mirror():
    l, r = generate(PARAMS, "left"), generate(PARAMS, "right")
    for a, b in zip(l, r):
        assert b["x_mm"] == pytest.approx(-a["x_mm"]) and b["rot_deg"] == pytest.approx(-a["rot_deg"])
        assert b["y_mm"] == pytest.approx(a["y_mm"])
