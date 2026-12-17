import pytest

import keycap_params as KP
import parts as PT
from keycap_parts import Shape
from keycap_place import placed_keycaps
from keycap_profile import CLASSES

MX_STEM_ABOVE_CAP_BOTTOM = 11.6 - PT.KEYCAP_Z   # スイッチの軸の先（プレートの上面 + 11.6）が、キーキャップの下の端から入る深さ


@pytest.mark.parametrize("side", ["left", "right"])
def test_keycaps_do_not_overlap(side):
    caps = placed_keycaps(side)
    assert len(caps) == 18
    for i in range(len(caps)):
        for j in range(i + 1, len(caps)):
            assert (caps[i][1] ^ caps[j][1]).volume() < 1e-3, (caps[i][0]["id"], caps[j][0]["id"])


def test_right_keycap_is_mirror_of_left():
    l = {k["id"]: m for k, m in placed_keycaps("left")}
    r = {k["id"]: m for k, m in placed_keycaps("right")}
    for kid in ("c0r0", "c4r1", "t2"):
        a, b = l[kid].bounding_box(), r[kid].bounding_box()
        assert b[0] == pytest.approx(-a[3], abs=1e-3) and b[3] == pytest.approx(-a[0], abs=1e-3)
        assert l[kid].volume() == pytest.approx(r[kid].volume(), rel=1e-4)


@pytest.mark.parametrize("name", list(CLASSES))
def test_cross_slot_takes_the_whole_stem(name):  # 十字の溝の奥（天板の裏のいちばん低い所）が、スイッチの軸の先より上
    import numpy as np
    s = Shape(**CLASSES[name])
    th = np.linspace(0, 2 * np.pi, 48, endpoint=False)
    ring = np.c_[np.cos(th), np.sin(th)] * (KP.STEM_D / 2 + KP.STEM_FLARE)
    z_low = float(np.min(s.h(ring[:, 0], ring[:, 1]))) - KP.TOP_T
    assert z_low >= MX_STEM_ABOVE_CAP_BOTTOM
