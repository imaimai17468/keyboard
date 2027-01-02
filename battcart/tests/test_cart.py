import pathlib
import sys

import pytest
from build123d import Pos

sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "scripts"))
import cart as C


def vol(a, b):
    r = a & b
    return sum(s.volume for s in r.solids()) if r else 0.0


@pytest.fixture(scope="module")
def P():
    return {"cart": C.placed(C.cart()), "frame": C.placed(C.frame()), "arm": C.placed(C.arm()), "bay": C.bay(),
            "cell": C.cell(), "plus": C.plus(), "minus": C.minus(), "spring": C.spring(), "leaf": C.leaf(), "boost": C.boost()}


def test_one_piece(P):
    assert len(P["cart"].solids()) == 1 and len(P["bay"].solids()) == 1


def test_check_finds_overlap(P):
    assert vol(Pos(0, 1, 0) * P["cart"], P["bay"]) > 1


def test_locked_no_overlap(P):
    names = ["cart", "bay", "cell", "plus", "minus", "spring", "leaf", "boost"]
    bad = {(a, b): vol(P[a], P[b]) for i, a in enumerate(names) for b in names[i + 1:]}
    assert {k: round(v, 3) for k, v in bad.items() if v > 0.01} == {}


def test_slides_in(P):
    """腕を 1.4 mm 内へたわませれば、どの深さでもぶつからない"""
    arm = Pos(0, 1.4, 0) * P["arm"]
    for d in (0.35, 0, -2, -5, -10, -25, -45):
        for s in (P["frame"], arm, P["cell"]):
            assert vol(Pos(d, 0, 0) * s, P["bay"]) < 0.01, d


def test_hook_holds(P):
    """たわませないと 0.5 mm も抜けない"""
    assert vol(Pos(-0.5, 0, 0) * P["arm"], P["bay"]) > 1


def test_arm_clears_cell(P):
    assert vol(Pos(0, 1.1, 0) * P["arm"], P["cell"]) < 0.01
    assert vol(Pos(0, 1.5, 0) * P["arm"], P["frame"] - C.placed(C.box(C.ARM_ROOT - 1, 99, -20, 20, -1, 30))) < 0.01


def test_reversed_cell_does_not_touch(P):
    """逆向きの電池（平らな−が＋の端子の側）は、壁で止まって端子に届かない"""
    flat = C.cyl(C.CELL_D / 2, C.GUARD, C.GUARD + 49, C.Z0 + C.CELLZ)
    assert vol(flat, P["plus"]) == 0 and vol(flat, P["cart"]) < 0.01
    assert C.GUARD - C.TIP == pytest.approx(0.4)
    assert C.NUB_H - (C.GUARD - C.TIP) >= 0.5


def test_arm_strain():
    L, d = C.ARM_ROOT - C.HOOK_X, C.HOOK_OUT - C.GAP + 0.1
    assert 1.5 * C.ARM_T * d / L ** 2 < 0.01


def test_spring_range():
    assert C.SPRING_FREE - (C.SEAT - C.TIP - C.CELL_L_MIN) > 3
