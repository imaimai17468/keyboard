import numpy as np

import keycap_params as KP
from keycap_parts import Shape
from keycap_print import Pose, support_contacts


def _gcode(points):
    lines = ["; FEATURE: Support", "G1 X{:.3f} Y{:.3f} Z{:.3f}".format(*points[0])]
    lines += ["G1 X{:.3f} Y{:.3f} Z{:.3f} E0.01".format(*p) for p in points[1:]]
    return "\n".join(lines)


def _on_bed(pose, q):
    return np.atleast_2d(q) @ pose.R.T + pose.off


def test_support_next_to_the_seat_chamfer_is_not_an_outer_side_contact():
    # 面取りした面（板に着く面）の上の点は、外の側面ではなく「板に着く面」に数える
    pose = Pose(Shape(height=10.0, fb="tilted", rim_l=0.6))
    x = KP.BASE / 2 - KP.SEAT_CHAMFER / 2
    q = np.array([[x, y, KP.SEAT_CHAMFER / 2 - 0.05] for y in np.linspace(-4, 4, 5)])
    cnt, _brim, n = support_contacts(_gcode(_on_bed(pose, q)), pose)
    assert n == 4                                  # 1 点目は移動だけ（材料を出さない）
    assert cnt["外の側面"] == 0 and cnt["板に着く面"] >= 3


def test_support_on_a_real_outer_side_is_still_counted():
    pose = Pose(Shape(height=10.0, fb="tilted", rim_l=0.6))
    q = np.array([[-8.0, y, 3.0] for y in np.linspace(-4, 4, 5)])      # 板に着かない側の側面
    cnt, _brim, _n = support_contacts(_gcode(_on_bed(pose, q)), pose)
    assert cnt["外の側面"] >= 3
