#!/usr/bin/env python3
"""keys.json の各キーにマトリクスの行と列を付け、XIAO nRF52840 のピンを割り当てて matrix.json を出す。

片側 18 キーを 4 行 × 5 列で読む（9 本）。XIAO nRF52840 Plus の縁の D0〜D10 で足りるので、
裏の追加パッドは使わない（電池の 2 つは使う）。macjis で起きた D17 の取り違え（skills/diy-keyboard/references/lessons.md の 1）は
裏の追加パッドの話なので、ここでは起きない。
- 主のキー: 行 = 段（0〜2）、列 = 列（0 が小指、4 が人差し指の内側。左右とも内側が 4）
- 親指: 行 3、列 1〜3
左右とも同じピン、同じ行列の規則。ダイオードは col2row。

usage: .venv/bin/python ulpsplit/scripts/matrix.py ulpsplit/build/layout/keys.json ulpsplit/build/layout/matrix.json
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

# XIAO nRF52840 の縁の端子 → nRF52840 のピン。
# 出典: macjis の scripts/matrix.py の XIAO の表（Seeed の Arduino variant から）。D0〜D10 は Plus と共通
XIAO_NRF = {"D0": "P0.02", "D1": "P0.03", "D2": "P0.28", "D3": "P0.29", "D4": "P0.04", "D5": "P0.05",
            "D6": "P1.11", "D7": "P1.12", "D8": "P1.13", "D9": "P1.14", "D10": "P1.15"}
ROW_PINS = ["D0", "D1", "D2", "D3"]
COL_PINS = ["D4", "D5", "D6", "D7", "D8"]
# D9・D10 は予備


def assign(keys: list[dict]) -> list[dict]:
    return [{**k, "matrix_row": k["row"], "matrix_col": k["col"]} for k in keys]


def main() -> None:
    keys = json.loads(Path(sys.argv[1]).read_text())
    out = {"left": assign(keys["left"]), "right": assign(keys["right"]),
           "row_pins": [{"pin": p, "nrf": XIAO_NRF[p]} for p in ROW_PINS],
           "col_pins": [{"pin": p, "nrf": XIAO_NRF[p]} for p in COL_PINS],
           "diode_direction": "col2row"}
    Path(sys.argv[2]).write_text(json.dumps(out, ensure_ascii=False, indent=1))
    print(f"matrix: 4 x 5, rows {ROW_PINS}, cols {COL_PINS}")


if __name__ == "__main__":
    main()
