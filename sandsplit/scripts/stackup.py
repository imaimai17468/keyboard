"""高さの決まり（z は底板の下面が 0、上向き、mm）。

底板 2.0 ／ すき間 ／ 基板 1.6 ／ スイッチの分 ／ プレート 3.0。プレートの上面 = 基板の上面 + 5.0（MX）。
底板とプレートは透明の PETG で刷る（2026-12-17 に利用者が決めた。前は FR-4 の 1.6 と 1.5）。PETG は FR-4 より
約 9 倍たわみやすいので、プレートは 3.0 にして、スイッチの穴の下を掘り、爪が掛かる縁だけ 1.5 にする（parts.MX_CLIP_T）。
基板と底板の間には、ホットスワップソケット（＋0.6）だけが入る。電池は単 4 を 2 本、奥の縁の外の筒に入れる（2026-12-18 に利用者が決めた）。
＋0.6 はスペーサーを一般的な 6.0 mm にするため（0.5 だと 5.9 mm）。
モジュールは液晶もトラックパッドも基板の上面に直接載せ、プレートの押さえの縁で上から押さえる（テープも枠も使わない、
2026-12-18 に利用者が決めた）。モジュールの裏の部品は基板の穴に逃がす。押さえの縁の厚さは残り（プレートの上面 − モジュールの上面）になる。
"""
from __future__ import annotations

from parts import HOTSWAP_T, MX_PCB_TO_PLATE_TOP, TPS43_T

BOTTOM_T, PCB_T, PLATE_T = 2.0, 1.6, 3.0
SOCKET_CLEAR = 0.6


def zlevels(lcd_t: float) -> dict:
    bottom0, bottom1 = 0.0, BOTTOM_T
    gap = HOTSWAP_T + SOCKET_CLEAR
    pcb0 = bottom1 + gap
    pcb1 = pcb0 + PCB_T
    plate1 = pcb1 + MX_PCB_TO_PLATE_TOP
    plate0 = plate1 - PLATE_T
    lcd0, lcd1 = pcb1, pcb1 + lcd_t
    if lcd1 > plate1 + 1e-9:
        raise ValueError(f"液晶 {lcd_t} mm はプレートの上面より上に出る")
    return {"bottom0": bottom0, "bottom1": bottom1, "pcb0": pcb0, "pcb1": pcb1, "plate0": plate0, "plate1": plate1,
            "lcd0": lcd0, "lcd1": lcd1, "pad0": pcb1, "pad1": pcb1 + TPS43_T}
