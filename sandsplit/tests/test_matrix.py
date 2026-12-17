import json
from pathlib import Path

from layout import generate
from matrix import MODULE_SIGNALS, assign, pin_budget

PARAMS = json.loads((Path(__file__).resolve().parent.parent / "data" / "layout_params.json").read_text())
# docs/research.md: D0–D19、D16 は電池の電圧をはかる分圧器につながるので除く。D14, D15 は nfct-pins-as-gpios で使う
XIAO_PINS = [f"D{i}" for i in range(20) if i != 16]


def test_matrix_unique():
    keys = assign(generate(PARAMS, "left"))
    assert len({(k["mrow"], k["mcol"]) for k in keys}) == 18
    assert {k["mrow"] for k in keys} == {0, 1, 2}
    assert {k["mcol"] for k in keys} == set(range(6))


def test_module_signals():
    assert set(MODULE_SIGNALS) == {"VCC", "GND", "SDA", "SCL", "TP_INT", "TP_RST", "SCK", "MOSI", "LCD_CS", "LCD_DC", "LCD_RST", "LCD_BL"}


def test_pins_fit():
    b = pin_budget(XIAO_PINS)
    assert b == {"used": 19, "available": 19, "ok": True}


def test_pins_do_not_fit_when_short():
    assert pin_budget(XIAO_PINS[:11])["ok"] is False
