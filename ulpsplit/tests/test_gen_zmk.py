import json
import re
from pathlib import Path

from gen_zmk import keymap, overlay, physical_layout, transform_entries
from layout import generate
from matrix import assign
from parts import load_parts

DATA = Path(__file__).resolve().parent.parent / "data"
_PARTS = load_parts(DATA / "parts.json")
_PARAMS = json.loads((DATA / "layout_params.json").read_text())
MATRIX = {"left": assign(generate(_PARAMS, _PARTS, "left")), "right": assign(generate(_PARAMS, _PARTS, "right"))}


def test_transform_matches_matrix_json():
    e = transform_entries(MATRIX)
    assert len(e) == 36 and len(set(e)) == 36
    assert e[:10] == ["RC(0,0)", "RC(0,1)", "RC(0,2)", "RC(0,3)", "RC(0,4)",
                      "RC(0,9)", "RC(0,8)", "RC(0,7)", "RC(0,6)", "RC(0,5)"]
    assert e[-6:] == ["RC(3,1)", "RC(3,2)", "RC(3,3)", "RC(3,8)", "RC(3,7)", "RC(3,6)"]


def test_overlay_uses_only_assigned_pins():
    o = overlay("left")
    assert set(re.findall(r"&xiao_d (\d+)", o)) == {"4", "5", "6", "7", "8"}
    assert "col-offset" not in o


def test_shared_rows_use_assigned_pins():
    from gen_zmk import dtsi
    d = dtsi(MATRIX)
    rows = d[d.index("row-gpios"):d.index(";", d.index("row-gpios"))]
    assert set(re.findall(r"&xiao_d (\d+)", rows)) == {"0", "1", "2", "3"}
    assert 'diode-direction = "col2row"' in d and "rows = <4>" in d and "columns = <10>" in d


def test_right_overlay_has_col_offset():
    assert "col-offset = <5>" in overlay("right")


def test_physical_layout_has_36_keys():
    assert len(physical_layout(MATRIX)) == 36


def test_keymap_layers_have_36_bindings():
    km = keymap()
    for layer in re.findall(r"bindings = <(.*?)>;", km[km.index("    keymap {"):], re.S):
        assert len(re.findall(r"&\w+", layer)) == 36


def test_soft_off_wakes_only_on_row0_col0_key():
    from gen_zmk import dtsi
    d = dtsi(MATRIX)
    assert 'compatible = "zmk,soft-off-wakeup-sources"' in d
    assert 'compatible = "zmk,gpio-key-wakeup-trigger"' in d
    assert "gpios = <&xiao_d 0 (GPIO_ACTIVE_HIGH | GPIO_PULL_DOWN)>" in d  # 行 0 = D0
    assert "extra-gpios = <&xiao_d 4 GPIO_ACTIVE_HIGH>" in d  # 列 0 = D4


def test_power_combo_is_the_two_wake_keys():
    # 切る同時押しは、復帰のキー（左右の行 0・列 0）と同じ 2 つ。両方を離してから切る（slow-release）
    km = keymap()
    combo = km[km.index("power_off {"):km.index("};", km.index("power_off {"))]
    pos = [int(n) for n in re.search(r"key-positions = <([\d ]+)>", combo)[1].split()]
    assert [transform_entries(MATRIX)[i] for i in pos] == ["RC(0,0)", "RC(0,5)"]
    assert "bindings = <&soft_off_hold>" in combo and "slow-release;" in combo and "layers = <0>" in combo


def test_behavior_names_fit_the_split_payload():
    # 左から右へ送る behavior の名前は、終端を入れて 9 文字の枠（ZMK_SPLIT_RUN_BEHAVIOR_DEV_LEN）に入る長さにする
    km = keymap()
    names = re.findall(r"^\s+\w+: (\w+) \{", km[km.index("behaviors {"):km.index("combos {")], re.M)
    assert names and all(len(n) <= 8 for n in names), names


def test_each_built_shield_has_its_own_conf():
    # Zephyr が読むのは shield と同じ名前の .conf だけ。無いと soft off とスリープが黙って外れる
    fw = Path(__file__).resolve().parents[2] / "firmware"
    shields = re.findall(r"shield: (ulpsplit\w*)", (fw / "build.yaml").read_text())
    assert len(shields) == 2
    for s in shields:
        conf = (fw / "boards/shields/ulpsplit" / f"{s}.conf").read_text()
        assert "CONFIG_ZMK_PM_SOFT_OFF=y" in conf and "CONFIG_ZMK_SLEEP=y" in conf
