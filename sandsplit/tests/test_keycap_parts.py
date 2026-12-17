import pytest

import keycap_params as KP
from keycap_parts import Shape, sculpted


@pytest.mark.parametrize("kw", [dict(height=KP.SCULPT_HEIGHT[0]), dict(height=KP.SCULPT_HEIGHT[1], fb="tilted"),
                                dict(height=8.0, rim_l=KP.SCULPT_RIM, rim_r=0.4)])
def test_sculpted_is_one_piece_with_the_given_height(kw):
    s = Shape(**kw)
    k = sculpted(s)
    assert len(k.decompose()) == 1
    bb = k.bounding_box()
    assert bb[3] - bb[0] == pytest.approx(KP.BASE, abs=0.05)      # 下の端の外形
    assert bb[2] == pytest.approx(0.0, abs=1e-6)
    top = k.slice(s.h(0, 0) - 0.05).area()                         # 天面の中心のすぐ下に断面がある
    above = k.slice(s.h(0, 0) + 0.3).area() if s.rim_l == s.rim_r == 0 and s.fb_name == "normal" else 0.0
    assert top > 0 and above == 0.0
