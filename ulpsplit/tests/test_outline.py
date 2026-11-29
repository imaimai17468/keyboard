import pytest
from outline import JOINT_DEPTH_MM, check_fit, half_outline, inner_area

PARTS = {
    "ipad": {"w": 195.4, "h": 134.8, "corner_r": 13.0},
    "case": {"wall_t": 1.2, "joint_clear": 0.4},
    "keycap": {"w": 15.25, "d": 15.25},
    "xiao": {"w": 17.8, "l": 21.0},
    "battery": {"w": 20.0, "l": 30.0},
}


def keys_with_bbox(width: float, depth: float = 60.0) -> list[dict]:
    """外形の囲みが width × depth になる、回していない 2 個のキー。"""
    h = 15.25 / 2
    return [{"x_mm": h, "y_mm": h, "rot_deg": 0.0},
            {"x_mm": width - h, "y_mm": depth - h, "rot_deg": 0.0}]


def test_half_outline_orientations():
    assert half_outline(PARTS, "upright") == pytest.approx((195.4 / 2, 134.8))
    assert half_outline(PARTS, "rotated") == pytest.approx((134.8, 195.4 / 2))


def test_half_outline_independent_of_ipad_axis_naming():
    swapped = {**PARTS, "ipad": {"w": 134.8, "h": 195.4}}
    assert half_outline(swapped, "upright") == pytest.approx(half_outline(PARTS, "upright"))


def test_fit_uses_inner_area_after_walls_and_joint():
    w, d = inner_area(PARTS, "upright")
    assert JOINT_DEPTH_MM == 2.0
    assert w == pytest.approx(195.4 / 2 - 2 * 1.2 - (2.0 + 0.4))
    assert d == pytest.approx(134.8 - 2 * 1.2)


def test_rotated_joint_reduces_depth():
    w, d = inner_area(PARTS, "rotated")
    assert w == pytest.approx(134.8 - 2 * 1.2)
    assert d == pytest.approx(195.4 / 2 - 2 * 1.2 - (2.0 + 0.4))


def test_keys_that_only_fit_raw_outline_are_rejected():
    keys = keys_with_bbox(width=195.4 / 2 - 0.5)
    assert check_fit(keys, PARTS, "upright")["fits"] is False


def test_keys_fit_with_room_for_xiao_and_battery():
    r = check_fit(keys_with_bbox(width=60.0, depth=60.0), PARTS, "rotated")
    assert r["fits"] is True
    assert r["key_bbox"] == pytest.approx((60.0, 60.0))


def test_no_room_for_xiao_and_battery_is_rejected():
    w, d = inner_area(PARTS, "upright")
    r = check_fit(keys_with_bbox(width=w - 5.0, depth=d - 5.0), PARTS, "upright")
    assert r["fits"] is False and "XIAO" in r["reason"]


def test_key_bbox_needs_clearance_to_wall():
    w, d = inner_area(PARTS, "rotated")
    keys = keys_with_bbox(width=w - 0.2, depth=40.0)  # 壁とのすき間が片側 0.1 mm しかない
    assert check_fit(keys, PARTS, "rotated")["fits"] is False


def test_key_in_front_rounded_corner_is_rejected():
    w, d = inner_area(PARTS, "rotated")
    h = 15.25 / 2
    # 手前左の角（合わせ目は奥）の丸みに、キーの角が入る
    keys = [{"x_mm": h, "y_mm": h, "rot_deg": 0.0}, {"x_mm": h, "y_mm": d - 0.8 - h, "rot_deg": 0.0}]
    r = check_fit(keys, PARTS, "rotated")
    assert r["fits"] is False and "角" in r["reason"]


def test_fit_reports_unverified_inputs():
    r = check_fit(keys_with_bbox(width=60.0, depth=60.0), PARTS, "rotated", unverified={"battery.w", "magnet.d"})
    assert r["assumes_unverified"] == ["battery.w"]
