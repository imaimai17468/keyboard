"""片手を全部の部品で組み、部品どうしの衝突を確かめる。

座標: 2D（layout.py, outline.py）は y が手前向き。3D では y3 = -y にして、z を上向きにする（上から見た形が実物と同じ向きになる）。
衝突: 2 つの部品の共通部分の体積が 0.001 mm³ を超えたら衝突とする。はまる組み合わせ（スイッチの足とソケット）は ALLOWED で除く。

使い方: ../.venv/bin/python scripts/assembly.py   → 4 つの組み合わせの衝突を表示する
"""
from __future__ import annotations

import math

from build123d import Location, Plane, Polyline, Pos, Rot, Shape, extrude, make_face

import parts as P
from layout import generate, keycap_corners, load_params
from outline import FIT, PILLAR_D, foot_points, module_window_rect, outline, screw_points, xiao_rect
from stackup import zlevels

Part = tuple  # (name, shape, color, category)

COLORS = {"bottom": "#cfe3ea", "pcb": "#f4f4f2", "plate": "#cfe3ea", "frame": "#cfe3ea", "switch": "#dfeef3", "stem": "#f2f2f2", "socket": "#6c757d",
          "keycap": "#cfe3ea", "spacer": "#ced4da", "screw": "#adb5bd", "module": "#264653", "xiao": "#457b9d", "battery": "#e76f51",
          "foot": "#212529"}
CLEAR = {"bottom", "plate", "frame", "keycap", "switch"}   # 透明の物（3D 表示で半透明にする）。スイッチは TTC Frozen Silent V2 の透明のハウジング
ALLOWED_PREFIX = [("switch", "socket")]
FRAME_RIM = 2.0                      # 枠がプレートの穴より外へ広がる幅（プレートが上から押さえる）
FRAME_LEDGE = 2.0                    # 枠がトラックパッドの裏の縁を受ける幅
LIP_W = 1.5                          # プレートの押さえの縁がモジュールにかぶさる幅
OPENING = (10.0, 6.0)                # 液晶の裏のコネクタを逃がす基板の穴（幅、奥行き）
PCB_PILLAR_HOLE = 4.6                # スペーサーが基板を通る穴


def _plate2d(pts, z0, z1):
    """2D の外形（y が手前向き）を z0〜z1 の板にする。"""
    w = Polyline(*[(x, -y) for x, y in pts], close=True)
    return extrude(make_face(w), z1 - z0).moved(Location((0, 0, z0)))


def _rect(r, z0, z1):
    x0, x1, y0, y1 = r
    return P.box(x0, x1, -y1, -y0, z0, z1)


def _at(shape, x, y, rot=0.0, z=0.0):
    return Pos(x, -y, z) * Rot(0, 0, -rot) * shape


def _center(r):
    return ((r[0] + r[1]) / 2, (r[2] + r[3]) / 2)


def _grow(r, d):
    return (r[0] - d, r[1] + d, r[2] - d, r[3] + d)


def build_half(side: str, module: str, lcd_t: float = P.LCD_T, battery=(P.BAT_L, P.BAT_W, P.BAT_T)) -> list[Part]:
    if module not in ("lcd", "pad"):
        raise ValueError(module)
    keys = generate(load_params(), side)
    z = zlevels(battery_t=battery[2], lcd_t=lcd_t)
    ol = outline(keys, side)
    win = module_window_rect(keys, side)
    xr = xiao_rect(keys, side)
    pillars = screw_points(keys, side)
    wc = _center(win)
    sign = 1 if side == "left" else -1
    out: list[Part] = []

    def add(name, shape, cat):
        out.append((name, shape, COLORS[cat], cat))

    # 底板（ネジの穴と、下の面のざぐり）
    bottom = _plate2d(ol, z["bottom0"], z["bottom1"])
    for x, y in pillars:
        bottom -= _at(P.counterbore_m2(z["bottom0"], z["bottom1"], top=False), x, y)
    add("bottom", bottom, "bottom")

    # 基板（スイッチの穴、スペーサーの穴、液晶の裏のコネクタの穴）
    pcb = _plate2d(ol, z["pcb0"], z["pcb1"])
    for k in keys:
        for hx, hy, d in P.MX_HOLES:
            pcb -= _at(P.cyl(hx, hy, z["pcb0"] - 0.01, z["pcb1"] + 0.01, d), k["x_mm"], k["y_mm"], k["rot_deg"])
    for x, y in pillars:
        pcb -= _at(P.cyl(0, 0, z["pcb0"] - 0.01, z["pcb1"] + 0.01, PCB_PILLAR_HOLE), x, y)
    conn_y = wc[1] - (P.LCD_PCB_H / 2 - 3.0 - P.LCD_CONN[1] / 2)   # 3D の +y が 2D の奥（-y）なので、コネクタは 2D で中心より奥
    opening = (wc[0] - OPENING[0] / 2, wc[0] + OPENING[0] / 2, conn_y - OPENING[1] / 2, conn_y + OPENING[1] / 2)
    pcb -= _rect(opening, z["pcb0"] - 0.01, z["pcb1"] + 0.01)
    add("pcb", pcb, "pcb")

    # モジュール（基板の上の枠で下から受け、プレートの押さえの縁で上から押さえる。テープは使わない）
    if module == "lcd":
        mw, mh, m0, m1 = P.LCD_W, P.LCD_H, z["lcd0"], z["lcd1"]      # 液晶は基板の上面に直接載る
        add("lcd", _at(P.lcd_module(lcd_t), *wc, z=m0), "module")
        add("lcd_connector", _at(P.lcd_back_connector(), *wc, z=m0), "module")
    else:
        mw, mh, m0, m1 = P.TPS43_W, P.TPS43_H, z["pad0"], z["pad1"]
        add("trackpad", _at(P.trackpad_tps43(), *wc, z=m0), "module")
    pocket = (wc[0] - mw / 2 - FIT, wc[0] + mw / 2 + FIT, wc[1] - mh / 2 - FIT, wc[1] + mh / 2 + FIT)
    lip = (wc[0] - mw / 2 + LIP_W, wc[0] + mw / 2 - LIP_W, wc[1] - mh / 2 + LIP_W, wc[1] + mh / 2 - LIP_W)

    # 枠（基板の上面〜プレートの下面。プレートの穴より FRAME_RIM 広く、プレートと基板に挟まれて留まる）
    frame = _rect(_grow(win, FRAME_RIM), z["pcb1"], z["plate0"])
    frame -= _rect(pocket, max(m0, z["pcb1"]) - 0.01, z["plate0"] + 0.01)
    if module == "pad":                                # 真ん中は抜き、縁 FRAME_LEDGE でトラックパッドを受ける
        ledge = (wc[0] - mw / 2 + FRAME_LEDGE, wc[0] + mw / 2 - FRAME_LEDGE, wc[1] - mh / 2 + FRAME_LEDGE, wc[1] + mh / 2 - FRAME_LEDGE)
        frame -= _rect(ledge, z["pcb1"] - 0.01, z["plate0"] + 0.01)
    for x, y in pillars:
        frame -= _at(P.cyl(0, 0, z["pcb1"] - 0.01, z["plate0"] + 0.01, PILLAR_D + 2 * FIT), x, y)
    add("frame", frame, "frame")

    # プレート（スイッチの穴、モジュールの押さえの縁、XIAO の穴と USB-C の切り欠き、ネジの穴と上の面のざぐり）。モジュールの側ごとに形が違う
    plate = _plate2d(ol, z["plate0"], z["plate1"])
    for k in keys:
        plate -= _at(P.box(-P.MX_HOLE / 2, P.MX_HOLE / 2, -P.MX_HOLE / 2, P.MX_HOLE / 2, z["plate0"] - 0.01, z["plate1"] + 0.01),
                     k["x_mm"], k["y_mm"], k["rot_deg"])
        if z["plate1"] - z["plate0"] > P.MX_CLIP_T + 1e-6:     # 厚いプレート: 下を掘り、爪が掛かる縁を MX_CLIP_T にする
            h = P.MX_POCKET / 2
            plate -= _at(P.box(-h, h, -h, h, z["plate0"] - 0.01, z["plate1"] - P.MX_CLIP_T), k["x_mm"], k["y_mm"], k["rot_deg"])
    # モジュールの所: 下からモジュールの外形 ＋ FIT をモジュールの上面まで掘り、上は外形より LIP_W 内側を抜く（押さえの縁）
    plate -= _rect(pocket, z["plate0"] - 0.01, m1)
    plate -= _rect(lip, m1 - 0.01, z["plate1"] + 0.01)
    xg = _grow(xr, FIT)
    notch = (xg[0], xg[1] + 30.0, xg[2], xg[3]) if side == "left" else (xg[0] - 30.0, xg[1], xg[2], xg[3])
    plate -= _rect(notch, z["plate0"] - 0.01, z["plate1"] + 0.01)
    for x, y in pillars:
        plate -= _at(P.counterbore_m2(z["plate0"], z["plate1"], top=True), x, y)
    add("plate", plate, "plate")

    # スペーサー（底板〜プレート、基板の穴を通る）とネジ
    for i, (x, y) in enumerate(pillars):
        add(f"spacer{i}", _at(P.spacer_m2(z["plate0"] - z["bottom1"]), x, y, z=z["bottom1"]), "spacer")
        add(f"screw_top{i}", _at(P.screw_m2_slim(P.SCREW_TOP_L), x, y, z=z["plate1"] - P.CBORE_DEPTH), "screw")
        add(f"screw_bottom{i}", _at(P.screw_m2_slim(P.SCREW_BOTTOM_L, head_up=False), x, y, z=z["bottom0"] + P.CBORE_DEPTH), "screw")

    # キー（スイッチ、ソケット、キーキャップ）
    for k in keys:
        x, y, r = k["x_mm"], k["y_mm"], k["rot_deg"]
        add(f"switch_{k['id']}", _at(P.mx_switch(z["pcb1"], z["plate1"]), x, y, r), "switch")
        add(f"stem_{k['id']}", _at(P.mx_stem(z["plate1"]), x, y, r), "stem")
        add(f"socket_{k['id']}", _at(P.hotswap_socket(), x, y, r, z=z["pcb0"]), "socket")
        add(f"keycap_{k['id']}", _at(P.keycap(z["plate1"]), x, y, r), "keycap")


    # XIAO（基板の表、USB-C を外形の外へ向ける）と電池（基板の裏、モジュールの下）
    add("xiao", _at(P.xiao(), *_center(xr), 0 if side == "left" else 180, z=z["pcb1"]), "xiao")
    bl, bw, bt = battery
    bat_y = win[3] - 2.0 - bw / 2                      # 液晶の裏のコネクタ（奥の側）を避けて手前に置く
    add("battery", _at(P.battery(bl, bw, bt), wc[0], bat_y, z=z["bottom1"]), "battery")

    # ゴム足（底板より下に出るのはこれだけ）
    for i, (fx, fy) in enumerate(foot_points(keys, side)):
        add(f"foot{i}", _at(P.rubber_foot(), fx, fy, z=z["bottom0"]), "foot")
    return out


def _allowed(a: str, b: str) -> bool:
    for p, q in ALLOWED_PREFIX:
        if (a.startswith(p) and b.startswith(q)) or (a.startswith(q) and b.startswith(p)):
            return a.split("_", 1)[-1] == b.split("_", 1)[-1]      # 同じキーのスイッチとソケットだけ
    return False


def _bbox_overlap(a, b) -> bool:
    return (a.min.X < b.max.X and b.min.X < a.max.X and a.min.Y < b.max.Y and b.min.Y < a.max.Y and a.min.Z < b.max.Z and b.min.Z < a.max.Z)


def collisions(parts: list[Part]) -> list[tuple[str, str, float]]:
    hits = []
    boxes = [p[1].bounding_box() for p in parts]
    for i in range(len(parts)):
        for j in range(i + 1, len(parts)):
            if not _bbox_overlap(boxes[i], boxes[j]) or _allowed(parts[i][0], parts[j][0]):
                continue
            inter = parts[i][1] & parts[j][1]
            v = float(inter.volume) if inter else 0.0
            if v > 1e-3:
                hits.append((parts[i][0], parts[j][0], round(v, 3)))
    return hits


def main():
    import time
    for side, module in (("left", "lcd"), ("right", "pad"), ("left", "pad"), ("right", "lcd")):
        t = time.time()
        print(side, module, collisions(build_half(side, module)) or "ぶつかりなし", f"{time.time() - t:.0f} 秒", flush=True)


if __name__ == "__main__":
    main()
