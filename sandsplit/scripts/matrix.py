"""マトリクスの割り当てと、XIAO nRF52840 Plus のピンが足りるかの計算。

マトリクスは 6 列 × 3 行（9 本）。5 列 × 3 段はそのまま列と行に、親指 3 キーは 6 本目の列に入れる。
モジュールの口は、トラックパッド（I2C ＋ 割り込み ＋ リセット）と液晶（SPI ＋ DC ＋ CS ＋ リセット ＋ バックライト）の
信号の和を 1 つのピンヘッダーにまとめる。液晶のタッチの信号はつながない（設計書）。
"""
from __future__ import annotations

MATRIX_ROWS, MATRIX_COLS = 3, 6

MODULE_SIGNALS = ["VCC", "GND", "SDA", "SCL", "TP_INT", "TP_RST", "SCK", "MOSI", "LCD_CS", "LCD_DC", "LCD_RST", "LCD_BL"]
POWER = {"VCC", "GND"}


def assign(keys: list[dict]) -> list[dict]:
    out = []
    for k in keys:
        if k["row"] == 3:
            mrow, mcol = k["col"] - 2, 5        # 親指は col 2, 3, 4 に入っている
        else:
            mrow, mcol = k["row"], k["col"]
        out.append({**k, "mrow": mrow, "mcol": mcol})
    return out


def pin_budget(xiao_pins: list[str]) -> dict:
    used = MATRIX_ROWS + MATRIX_COLS + sum(s not in POWER for s in MODULE_SIGNALS)
    return {"used": used, "available": len(xiao_pins), "ok": used <= len(xiao_pins)}
