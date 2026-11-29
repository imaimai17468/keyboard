#!/usr/bin/env python3
"""本体の厚さを見積もる。

部品はキーの下に重ねず横に並べるので、中身の厚さは「スイッチ＋キーキャップ」「XIAO」「電池」の
足し算ではなく、一番厚い物で決まる。蓋として閉じたときにキーキャップが画面のフィルムに当たらないよう、
ふちはキーキャップの天面（F・J の突起を含む）＋すき間＋フィルムの厚さまで上げる。
基板は、裏から半田付けしたはんだの盛り上がりの分（pcb.underside_clear）だけ底から浮かせる。

usage: .venv/bin/python ulpsplit/scripts/stackup.py ulpsplit/data/parts.json
"""
from __future__ import annotations

import sys
from pathlib import Path

from parts import load_parts

BATTERY_ALLOWANCE_MM = 0.3  # 電池の下の絶縁テープと膨らみの分


def stackup(p: dict[str, dict[str, float]]) -> dict[str, float]:
    # 基板は裏のはんだ（ULP を裏から付ける）の分だけ底から浮く。電池は底に直接置く
    board = p["pcb"]["underside_clear"] + p["pcb"]["t"]
    key = board + p["ulp"]["height_above_pcb"] + p["keycap"]["top_above_switch"]
    xiao = board + p["xiao"]["h_total"]
    battery = p["battery"]["t"] + BATTERY_ALLOWANCE_MM
    inner = max(key, xiao, battery)
    # F・J の突起の頂上からフィルムまで rim_gap を空ける
    rim_top = key + p["keycap"]["homing_bump_h"] + p["case"]["rim_gap"] + p["film"]["t"]
    return {
        "key_stack": key,
        "xiao_stack": xiao,
        "battery_stack": battery,
        "inner": inner,
        "rim_top": rim_top,
        "total": p["case"]["floor_t"] + max(inner, rim_top),
    }


def main() -> None:
    for name, mm in stackup(load_parts(Path(sys.argv[1]))).items():
        print(f"{name}: {mm:.2f} mm")


if __name__ == "__main__":
    main()
