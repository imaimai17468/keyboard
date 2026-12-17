import numpy as np
import pytest

import keycap_params as KP
from keycap_parts import Shape, sculpted


@pytest.mark.parametrize("kw", [dict(height=KP.SCULPT_HEIGHT[0]), dict(height=KP.SCULPT_HEIGHT[1], fb="tilted"),
                                dict(height=8.0, rim_l=KP.SCULPT_RIM, rim_r=0.4)])
def test_sculpted_is_one_piece_with_the_given_height(kw):
    s = Shape(**kw)
    k = sculpted(s)
    assert len(k.decompose()) == 1
    bb = sculpted(s, seat=0).bounding_box()                        # 面取りの前の外形
    assert bb[3] - bb[0] == pytest.approx(KP.BASE, abs=0.05)      # 下の端の外形
    assert bb[2] == pytest.approx(0.0, abs=1e-6)
    top = k.slice(s.h(0, 0) - 0.05).area()                         # 天面の中心のすぐ下に断面がある
    above = k.slice(s.h(0, 0) + 0.3).area() if s.rim_l == s.rim_r == 0 and s.fb_name == "normal" else 0.0
    assert top > 0 and above == 0.0


@pytest.mark.parametrize("kw", [dict(height=7.5), dict(height=9.0, fb="tilted", rim_r=0.8), dict(height=8.5, rim_l=0.6)])
def test_seat_chamfer_gives_flat_contact_on_the_bed(kw):  # 面取りを付けると、斜めに置いたとき板に着く 1 層目が平らな面になる
    from keycap_print import Pose
    p = Pose(Shape(**kw), seat=KP.WALL)
    assert len(p.k.decompose()) == 1
    a = p.m.slice(0.1)
    assert a.area() >= 15.0                      # 面取りなしでは 2.4 mm²（幅 0.15 mm × 16 mm）
    assert len(a.to_polygons()) == 1             # 1 つの面（空洞に届いて 2 本に分かれない）


@pytest.mark.parametrize("kw", [dict(height=7.5), dict(height=9.0, fb="tilted", rim_r=0.8), dict(height=8.5, rim_l=0.6)])
def test_all_bottom_edges_are_chamfered(kw):  # 面取りを付けるときは、下の端の 4 辺を同じにする（左右・前後で形がそろう）
    k = sculpted(Shape(**kw), seat=KP.WALL)
    pts = np.vstack([np.array(p) for p in k.slice(0.05).to_polygons()])
    w = KP.BASE - 2 * KP.WALL + 2 * 0.05             # 45° の面取りなので、高さ 0.05 では片側 0.05 広い
    assert pts[:, 0].max() - pts[:, 0].min() == pytest.approx(w, abs=0.05)
    assert pts[:, 1].max() - pts[:, 1].min() == pytest.approx(w, abs=0.05)
    assert pts[:, 0].max() == pytest.approx(-pts[:, 0].min(), abs=0.05)


def test_no_chamfer_by_default():  # 面取りは付けない（利用者が決めた。前にきれいに刷れた斜めの版と同じ）。4 辺を面取りすると U の字の壁の先が薄くなり、刷る途中で曲がってぐらついた
    k = sculpted(Shape(height=7.5))
    pts = np.vstack([np.array(p) for p in k.slice(0.05).to_polygons()])
    assert pts[:, 0].max() - pts[:, 0].min() == pytest.approx(KP.BASE, abs=0.1)
