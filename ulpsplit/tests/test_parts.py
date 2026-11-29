from conftest import FIX
from parts import load_parts


def test_unverified_value_warns(capsys):
    p = load_parts(FIX / "parts_min.json")
    assert "未確認: ulp.height_above_pcb" in capsys.readouterr().err
    assert isinstance(p["ulp"]["height_above_pcb"], float)


def test_verified_values_do_not_warn(capsys):
    load_parts(FIX / "parts_min.json")
    err = capsys.readouterr().err
    assert "keycap" not in err and "ipad" not in err


def test_unverified_keys_lists_unverified_values():
    from parts import unverified_keys
    assert unverified_keys(FIX / "parts_min.json") == {"ulp.height_above_pcb"}
