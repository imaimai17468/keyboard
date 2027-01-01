"""足 1 本で受けられる力の下限（概算）。"""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import strength as S  # noqa: E402
import trial as T  # noqa: E402


@pytest.mark.parametrize("g", T.GAPS)
@pytest.mark.parametrize("deg", T.ANGLES)
def test_one_leg_holds_40_n_at_the_inner_edge(g, deg):
    assert min(10 * m / s for s, m in S.stresses(deg, g).values() if m) >= 40
