import json
from pathlib import Path

import pytest

import keycap_params as KP
from keycap_profile import CLASSES, key_class, shape_kwargs
from layout import generate

PARAMS = json.loads((Path(__file__).resolve().parent.parent / "data" / "layout_params.json").read_text())


def by_pos(side):
    return {(k["col"], k["row"]): k for k in generate(PARAMS, side)}


def test_twelve_classes_used_on_one_hand():
    names = [key_class(k) for k in generate(PARAMS, "left")]
    assert set(names) == set(CLASSES) and len(CLASSES) == 12


def test_class_of_each_key():
    k = by_pos("left")
    assert key_class(k[(0, 0)]) == "top_pinky" and key_class(k[(0, 1)]) == "home_pinky" and key_class(k[(0, 2)]) == "bottom_pinky"
    for c in (1, 2, 3):
        assert [key_class(k[(c, r)]) for r in range(3)] == ["top", "home", "bottom"]
    assert [key_class(k[(4, r)]) for r in range(3)] == ["top_inner", "home_inner", "bottom_inner"]
    assert [key_class(k[(c, 3)]) for c in (2, 3, 4)] == ["thumb_outer", "thumb_home", "thumb_inner"]


@pytest.mark.parametrize("side", ["left", "right"])
def test_within_printable_range(side):
    for k in generate(PARAMS, side):
        kw = shape_kwargs(k, side)
        assert KP.SCULPT_HEIGHT[0] <= kw["height"] <= KP.SCULPT_HEIGHT[1]
        assert 0 <= kw.get("rim_l", 0) <= KP.SCULPT_RIM and 0 <= kw.get("rim_r", 0) <= KP.SCULPT_RIM


def test_right_hand_mirrors_rims():
    l, r = by_pos("left"), by_pos("right")
    for pos in l:
        a, b = shape_kwargs(l[pos], "left"), shape_kwargs(r[pos], "right")
        assert a["height"] == b["height"] and a.get("fb", "normal") == b.get("fb", "normal")
        assert (a.get("rim_l", 0), a.get("rim_r", 0)) == (b.get("rim_r", 0), b.get("rim_l", 0))


def _fb(kw):
    from keycap_parts import FB
    f = kw.get("fb", "normal")
    return FB[f] if isinstance(f, str) else f


def test_rows_by_finger_motion():  # ホームがいちばん低い。上段は奥の縁が高く（手前を向く）、下段は手前の縁が高い（奥を向く）
    k = by_pos("left")
    for c in range(5):
        top, home, bottom = (shape_kwargs(k[(c, r)], "left") for r in range(3))
        assert home["height"] < top["height"] and home["height"] < bottom["height"]
        assert _fb(top)[4] > _fb(top)[0]
        assert _fb(bottom)[0] > _fb(bottom)[4]


def test_columns_by_finger_role():
    # 指で押すキーは全部、左右の縁を上げた円筒のくぼみ。小指は外の縁、内側の列は内の縁を反対側より高くする
    from keycap_profile import DISH
    for side, outer, inner in (("left", "rim_l", "rim_r"), ("right", "rim_r", "rim_l")):
        k = by_pos(side)
        for r in range(3):
            for c in range(5):
                kw = shape_kwargs(k[(c, r)], side)
                assert min(kw.get("rim_l", 0), kw.get("rim_r", 0)) >= DISH
            pinky, ring, idx_in = (shape_kwargs(k[(c, r)], side) for c in (0, 1, 4))
            assert pinky["height"] > ring["height"]                  # 小指は短いので高く
            assert pinky[outer] > pinky[inner]                       # 小指の外の縁
            assert idx_in[inner] > idx_in[outer]                     # 内側の列の内の縁（人差し指の止まり）
            assert ring["rim_l"] == ring["rim_r"]


def test_top_row_is_one_mm_above_home():
    k = by_pos("left")
    for c in range(5):
        assert shape_kwargs(k[(c, 0)], "left")["height"] - shape_kwargs(k[(c, 1)], "left")["height"] == pytest.approx(1.0)


def test_thumbs():  # 中央がホームで両方の縁をくぼませ、外側と内側は動く先の縁を高くする。3 つとも天面を手前に向ける
    for side, finger, end in (("left", "rim_l", "rim_r"), ("right", "rim_r", "rim_l")):
        k = by_pos(side)
        outer, home, inner = (shape_kwargs(k[(c, 3)], side) for c in (2, 3, 4))
        assert home["rim_l"] == home["rim_r"] > 0
        assert outer[finger] > outer[end]
        assert inner[end] > inner[finger]
        for kw in (outer, home, inner):
            assert _fb(kw)[4] > _fb(kw)[0]


def test_key_map_points_every_key_to_its_class_file():
    from keycap_export import key_map
    m = key_map()
    for side in ("left", "right"):
        assert len(m[side]) == 18 and len(set(m[side].values())) == 12
        assert all(v.startswith(side[0].upper() + "_") for v in m[side].values())
    assert m["left"]["t1"] == "L_thumb_home.3mf" and m["right"]["c4r0"] == "R_top_inner.3mf"


def test_plate_of_different_shapes(tmp_path, monkeypatch, capsys):
    import keycap_export as E
    monkeypatch.setattr(E, "PLATES", tmp_path)
    assert E.plate("left", ["top", "home", "bottom"])
    assert (tmp_path / "L_top-home-bottom.3mf").exists()
    assert capsys.readouterr().out.count("→ OK") == 3
