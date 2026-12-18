"""高さの決まり（z は底板の下面が 0、上向き、mm）。

底板 2.0 ／ すき間 ／ 基板 1.6 ／ スイッチの分 ／ プレート 3.0。プレートの上面 = 基板の上面 + 5.0（MX）。
底板とプレートは透明の PETG で刷る（2026-12-17 に利用者が決めた。前は FR-4 の 1.6 と 1.5）。PETG は FR-4 より
約 9 倍たわみやすいので、プレートは 3.0 にして、スイッチの穴の下を掘り、爪が掛かる縁だけ 1.5 にする（parts.MX_CLIP_T）。
基板と底板の間には、ホットスワップソケット（＋0.5）と電池（＋0.4）が入る。大きい方ですき間が決まる。
モジュールは基板の上の枠で下から受け、プレートの押さえの縁で上から押さえる（テープを使わない、2026-12-18 に利用者が決めた）。
液晶は基板の上面に直接載せ、押さえの縁の厚さは残り（プレートの上面 − 液晶の上面）になる。
トラックパッドは押さえの縁 PAD_LIP_T の下に置き、下面の高さは厚さから決まる。
"""
from __future__ import annotations

from parts import HOTSWAP_T, MX_PCB_TO_PLATE_TOP, TPS43_T

BOTTOM_T, PCB_T, PLATE_T = 2.0, 1.6, 3.0
SOCKET_CLEAR, BATTERY_CLEAR = 0.5, 0.4
PAD_LIP_T = 1.0                      # トラックパッドを押さえるプレートの縁の厚さ


def zlevels(battery_t: float, lcd_t: float) -> dict:
    bottom0, bottom1 = 0.0, BOTTOM_T
    gap = max(HOTSWAP_T + SOCKET_CLEAR, battery_t + BATTERY_CLEAR)
    pcb0 = bottom1 + gap
    pcb1 = pcb0 + PCB_T
    plate1 = pcb1 + MX_PCB_TO_PLATE_TOP
    plate0 = plate1 - PLATE_T
    lcd0, lcd1 = pcb1, pcb1 + lcd_t
    if lcd1 > plate1 + 1e-9:
        raise ValueError(f"液晶 {lcd_t} mm はプレートの上面より上に出る")
    pad1 = plate1 - PAD_LIP_T
    return {"bottom0": bottom0, "bottom1": bottom1, "pcb0": pcb0, "pcb1": pcb1, "plate0": plate0, "plate1": plate1,
            "lcd0": lcd0, "lcd1": lcd1, "pad0": pad1 - TPS43_T, "pad1": pad1}
