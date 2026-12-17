"""高さの決まり（z は底板の下面が 0、上向き、mm）。

底板 1.6 ／ すき間 ／ 基板 1.6 ／ スイッチの分 ／ プレート 1.5。プレートの上面 = 基板の上面 + 5.0（MX）。
基板と底板の間には、ホットスワップソケット（＋0.5）と電池（＋0.4）が入る。大きい方ですき間が決まる。
モジュールの上面はプレートの上面にそろえる。モジュールの下面は厚さから決まり、その下に枠（台）を置く。
"""
from __future__ import annotations

from parts import HOTSWAP_T, MX_PCB_TO_PLATE_TOP, TPS43_T

BOTTOM_T, PCB_T, PLATE_T = 1.6, 1.6, 1.5
SOCKET_CLEAR, BATTERY_CLEAR = 0.5, 0.4


def zlevels(battery_t: float, lcd_t: float) -> dict:
    bottom0, bottom1 = 0.0, BOTTOM_T
    gap = max(HOTSWAP_T + SOCKET_CLEAR, battery_t + BATTERY_CLEAR)
    pcb0 = bottom1 + gap
    pcb1 = pcb0 + PCB_T
    plate1 = pcb1 + MX_PCB_TO_PLATE_TOP
    plate0 = plate1 - PLATE_T
    return {"bottom0": bottom0, "bottom1": bottom1, "pcb0": pcb0, "pcb1": pcb1, "plate0": plate0, "plate1": plate1,
            "module_top": plate1, "lcd0": plate1 - lcd_t, "pad0": plate1 - TPS43_T}
