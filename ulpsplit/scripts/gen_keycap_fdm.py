#!/usr/bin/env python3
"""Kailh PG1316S 用のキーキャップを、自分の FDM プリンター（Bambu Lab P2S、0.4 mm ノズル、透明 PETG）で刷る形にする。

2026-12-19 に使う人が、市販品（holykeebs）を買わずに自分で印刷すると決めた。外形と高さは純正
（Kailh BSPG1316S-06003、https://docs.holykeebs.com/datasheets/PG1316_1U.pdf）と同じにして、トップケースの穴と
本体の厚さを変えない。純正がスイッチをつかむ細い突起（厚さ約 0.2 mm）は 0.4 mm のノズルでは刷れないので、
純正どおりの突起は付けず、縦の壁か爪でスイッチの上の板をつかむ。

横（x）はつかまない。スイッチは押すと左右の金属の板が倒れ、横幅が 13.31 mm から約 13.6 mm に広がる（STEP で計算）。
2026-12-30 まで横を 13.30 mm にしていて、板が広がれず、はめるとキーがとても重くなった。純正の横 13.80 mm も
触れない寸法で、止めているのは縦（y）の四隅の爪だけ（図面の 12.75 / 13.15 mm、爪 0.20 mm）。横は印刷のずれと横へのがたを足して 14.2 mm にする。

縦の止め方は 2 種類を試す（style）:
  wall … 縦の壁全体で板の端（13.00 ± 0.05 mm）をつかむ
  clip … 純正に近い、四隅の爪で板の端を下から引っかける。爪の裏に溝を切り、はめるときに外へたわむようにする
2026-12-30 に 1 個ずつ試した。wall（縦 13.15 mm）は逆さにするだけで落ちた。clip（爪の面が平ら、深さ 1.10 mm）は押すと
引っ込んだまま戻らず、抜けなかった。爪の面は刷るときに宙に出て垂れ、板とのすき間 0.10 mm が埋まって板が回れなくなったと
考え、面を斜め（垂れない、引けば外れる）にし、深さと縦の壁を変えた 4 個（CLIP_TRIALS）で選び直す。
壁でつかむときの縦の寸法は、0.05 mm ずつ変えた試し片をスイッチにはめて選ぶ（POCKET_OFFSET_MM。縦だけに足す）。

刷る向き: 天面を印刷台に付ける（内側の穴が上に開くのでサポートが要らず、天面は台の面で平らになる）。
F・J の印は、天面に出っ張らせるとサポートが要るので、天面に彫った溝にする。
試し片は、どれがどの寸法か分かるよう、スカートの下端に切り欠きを 1〜7 個入れる（1 個が一番小さい）。

座標: 天面が Z = 0、スカートの下端が Z = −KEYCAP_H（実物の向き）。STL は刷る向き（天面が下）でも出す。

usage: .venv/bin/python ulpsplit/scripts/gen_keycap_fdm.py ulpsplit/build/keycaps_fdm [POCKET_OFFSET_MM]
"""
from __future__ import annotations

import sys
from pathlib import Path

from build123d import Axis, Box, Compound, Plane, Polyline, Pos, Rot, export_stl, extrude, fillet, import_step, make_face, mirror, scale, section

KEYCAP_W = 16.0  # 純正の外形（図面 16.00）
KEYCAP_H = 2.25  # 純正の高さ（図面 2.25）
TOP_T = 0.70  # 純正の天板（図面 0.70）。0.1 mm の層で 7 層
POCKET_W = 14.20  # 横。押すと約 13.6 mm に広がる板に触れない幅。純正 13.80 に、印刷のずれと、横にずれてはまる分（片側 0.25 mm ほど）を足す
POCKET_D = 13.15  # 縦。純正の断面 B-B の 13.15
CORNER_R = 1.0  # 外の縦の角
POCKET_R = 0.3  # 内側の縦の角（ノズル 0.4 mm の半径ほど）
TOP_EDGE_C = 0.3  # 天面のふち（台に付く側）の面取り。象の足（1 層目の広がり）を目立たせない
HOMING_GROOVE = (6.0, 1.2, 0.4)  # F・J の溝（横 × 縦 × 深さ）。4 × 1 × 0.3 は刷ると指でほぼ分からなかった（2026-12-30）。残る天板は 0.3 mm
NOTCH = (0.8, 0.5, 0.4)  # 試し片の印の切り欠き（幅 × 奥行き × 高さ）
COUPON_OFFSETS = (-0.15, -0.10, -0.05, 0.0, 0.05, 0.10, 0.15)
POCKET_OFFSET_MM = 0.0  # 試し片で選んだ値に直す
PLATE_COUNT = (40, 2)  # 全部を刷るときの数（ふつう 38 ＋ F・J 2。予備 4 を含む）
PLATE_PITCH = 19.0


# 四隅の爪（1/4 の範囲、天板の裏からの深さと、中心からの距離）
CLIP_Y = 6.575  # 爪の付け根の面（純正 13.15 の半分）
HOOK_Y = 6.375  # 爪の先（純正 12.75 の半分）。板の端 6.50 に 0.125 mm かかる
CLIP_T = 0.475  # 爪の付いた壁の厚さ（ノズル 1 本分）
SLOT_T = 0.45  # 爪の裏の溝。残る外の壁は 0.5 mm
CLIP_X = (4.4, POCKET_W / 2)  # 爪の付いた壁の範囲（横）
RIB_X = 4.85  # ここまでは爪を天板の裏まで伸ばし、板の端（x 5.09〜）の内側への動きを止める
HOOK_DEPTH = 1.20  # 引っかける斜めの面が始まる深さ（純正の平らな面は 1.10）。
HOOK_SLOPE = 0.6  # 爪の先へ 1 mm 出る間に下がる量。平らだと刷るときに垂れる。45°（1.0）だと爪の先の厚みが残らない
CLIP_TRIALS = ((1.10, 6.575), (1.20, 6.575), (1.10, 6.625), (1.20, 6.625))  # 試す (HOOK_DEPTH, CLIP_Y)。番号は切り欠きの数
MID_Y = 6.90  # 爪の無い真ん中の壁（純正と同じ。板に触れない）


def _clip_pocket(hook_depth: float = HOOK_DEPTH, clip_y: float = CLIP_Y):
    """clip の内側の穴。爪は 4 か所とも同じ形（左右・前後に対称）。"""
    d = KEYCAP_H - TOP_T
    zb, zt = -KEYCAP_H, -TOP_T
    slot_y = clip_y + CLIP_T

    def box(x0, x1, y0, y1, z0, z1):
        return Pos((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2) * Box(x1 - x0, y1 - y0, z1 - z0)

    hollow = Pos(0, 0, zb + d / 2 - 0.01) * Box(POCKET_W, 2 * MID_Y, d + 0.02)
    x0, x1 = CLIP_X
    tip = hook_depth + HOOK_SLOPE * (clip_y - HOOK_Y)  # 斜めの面の終わり
    hook = Polyline((clip_y, zt - hook_depth), (HOOK_Y, zt - tip), (HOOK_Y, zt - tip - 0.10), (clip_y, zb), close=True)
    hook = extrude(make_face(Plane.YZ * hook), amount=x1 - x0)
    keep = box(x0, x1, clip_y, slot_y, zb, zt) + Pos(x0, 0, 0) * hook + box(x0, RIB_X, HOOK_Y, clip_y, zt - tip, zt)
    slot = box(x0 - SLOT_T, x1 - 0.1, slot_y, slot_y + SLOT_T, zb - 0.01, zt) + box(x0 - SLOT_T, x0, MID_Y - 0.1, slot_y + SLOT_T, zb - 0.01, zt)
    for my in (False, True):
        for mx in (False, True):
            k, s = keep, slot
            if mx:
                k, s = mirror(k, Plane.YZ), mirror(s, Plane.YZ)
            if my:
                k, s = mirror(k, Plane.XZ), mirror(s, Plane.XZ)
            hollow = hollow - k + s
    return hollow


# mikefive の作者 Mike Holscher が公開しているキーキャップの内側の形（https://github.com/mikeholscher/zmk-config-mikefive の
# files/custom-keycaps/mikeholscher_PG1316S_keycap_normal.step。作者名を示せば改造も使用もよい）。スイッチの STEP と同じ座標で、
# 天板の裏が z = 13.67。溝は無く、縦の壁は板の端から片側 0.15 mm 離れ、爪は 0.20 mm かかる（作者は自分のプリンターで合わせ、101% で合った例を挙げている）
MIKEFIVE = Path(__file__).resolve().parent.parent / "build/ref/mikefive/mikeholscher_PG1316S_keycap_normal.step"
MIKEFIVE_ORIGIN = (4.755, 6.265, 13.67)
HOOK_RELIEF = 0.10  # 爪の面を下げる量。平らな面は天面を下にして刷ると垂れるので、下げた形も試す
MIKEFIVE_TRIALS = ((1.00, 0.0), (1.01, 0.0), (1.02, 0.0), (1.00, HOOK_RELIEF), (1.01, HOOK_RELIEF), (1.02, HOOK_RELIEF))  # (内側の横縦の倍率, 爪の面を下げる量)

FINAL = {"style": "mikefive", "clip": MIKEFIVE_TRIALS[1]}  # 本番の形。2026-12-30 に使う人が M2（101%、爪の面は元のまま）を選んだ。0.1 mm 下げた M5 は上下に動いて鳴った


def _mikefive_pocket(factor: float, relief: float):
    """作者の内側の穴を、横と縦だけ factor 倍して、天板の裏を −TOP_T に合わせる。スカートが 0.05 mm 長い分は下へ延ばす。"""
    ox, oy, oz = MIKEFIVE_ORIGIN
    src = Pos(-ox, -oy, -oz) * import_step(str(MIKEFIVE)).solids()[0]  # 天板の裏が z = 0
    d, src_d = KEYCAP_H - TOP_T, 1.50
    hollow = Pos(0, 0, -src_d / 2) * Box(14.4, 14.4, src_d) - src
    hollow = max(hollow.solids(), key=lambda s: s.volume)
    if relief:
        for sy in (-1, 1):  # 爪の面（深さ 1.10）の上を、爪の付け根の壁まで削る。内側への動きを止める支え（|x| < 5）は残す
            for sx in (-1, 1):
                hollow = hollow + Pos(sx * 5.975, sy * 6.45, -1.10 - relief / 2) * Box(1.95, 0.39, relief + 0.002)
    hollow = scale(hollow, by=(factor, factor, 1))
    low = section(hollow, section_by=Plane.XY.offset(-src_d + 0.001)).faces()
    tail = [extrude(Pos(0, 0, -0.001) * f, amount=d - src_d + 0.02, dir=(0, 0, -1)) for f in low]
    for x in tail:
        hollow = hollow + x
    return Pos(0, 0, -TOP_T) * hollow


# 立てて刷る（左右の端が上下）ときの内側。mikefive の形の寸法を元に、刷れる太さへ直した（2027-01-03）。mikefive の形のまま立てて
# 刷ると、爪（厚み 0.31〜0.45 mm）が線の幅より薄くて出っ張りが刷られず、左右のずれを止める斜めの出っ張りも層の段で板に近づき、
# 押すと戻らなかった
UP_ROOF = 0.70         # 天板の裏
UP_HALF, UP_WALL, UP_HOOK = 7.02, 6.72, 6.36   # 中心から: 左右と真ん中の壁、爪の付け根の壁、爪の先
UP_HOOK_Z = 1.76       # 爪の面の、天面からの深さ。下の端（2.25）まで厚み 0.49。角が丸まって刷られ、天板の裏からのすき間は約 1.14 になる
                       # （平置きで戻った v2 は 1.11、鳴った M5 は 1.2、戻らなかった版は 1.0。check_printed_fit.py で測った）
UP_STOP_GAP = 0.10     # 左右のずれを止める出っ張りを、元の形より中央へ離す量
UP_STOP_W = 0.6        # その幅


def _upright_pocket():
    """立てて刷る内側の穴。四隅とも同じ形。"""
    d = KEYCAP_H - UP_ROOF
    hollow = Pos(0, 0, -UP_ROOF - d / 2 - 0.01) * Box(2 * UP_HALF, 2 * UP_HALF, d + 0.02)
    # 爪の付け根の壁と爪（断面は y-z）。外側の下の角は、はめるときに板が滑り込む面取り
    x0, c = 5.45, 0.12
    sect = Polyline((UP_HALF + 0.1, -UP_ROOF), (UP_WALL, -UP_ROOF), (UP_WALL, -UP_HOOK_Z), (UP_HOOK, -UP_HOOK_Z), (UP_HOOK, -KEYCAP_H + c),
                    (UP_HOOK + c, -KEYCAP_H), (UP_HOOK + c, -KEYCAP_H - 0.1), (UP_HALF + 0.1, -KEYCAP_H - 0.1), close=True)
    hook = extrude(Plane((x0, 0, 0), x_dir=(0, 1, 0), z_dir=(1, 0, 0)) * make_face(sect), amount=UP_HALF + 0.1 - x0)
    wall = Pos((4.6 + UP_HALF + 0.1) / 2, (UP_WALL + UP_HALF + 0.1) / 2, -(UP_ROOF + 2.0) / 2) * Box(UP_HALF + 0.1 - 4.6, UP_HALF + 0.1 - UP_WALL, 2.0 - UP_ROOF)
    # 出っ張り: 板の角に向く面は、深さ 1.3 から先で板の倒れに合わせて外へ逃げる元の線を UP_STOP_GAP だけ中央へ寄せた。
    # 板の側も中央の側も 45° の坂（y が 1 進むと x も 1 進む）にし、立てたとき下を向く面が垂れないようにする
    e = 5.04 - UP_STOP_GAP
    far = UP_HALF + 0.1 - UP_HOOK
    face = [(e + far, UP_HALF + 0.1), (e, UP_HOOK), (e - UP_STOP_W, UP_HOOK), (e - UP_STOP_W - far, UP_HALF + 0.1)]
    stop = extrude(Plane((0, 0, -UP_ROOF), x_dir=(1, 0, 0), z_dir=(0, 0, 1)) * make_face(Polyline(*face, close=True)), amount=-(1.70 - UP_ROOF))
    keep = hook + wall + stop
    for mx, my in ((0, 0), (1, 0), (0, 1), (1, 1)):
        k = mirror(keep, Plane.YZ) if mx else keep
        hollow = hollow - (mirror(k, Plane.XZ) if my else k)
    return max(hollow.solids(), key=lambda s: s.volume)


UPRIGHT = {"style": "upright"}   # 立てて刷るキーの形


def make_keycap(offset: float = POCKET_OFFSET_MM, homing: bool = False, notches: int = 0, style: str = "wall",
                clip: tuple[float, float] = (HOOK_DEPTH, CLIP_Y)):
    # style="mikefive" のときの clip は (内側の倍率, 爪の面を下げる量)
    """実物の向き（天面が Z = 0、下が −Z）のキーキャップ。"""
    outer = Pos(0, 0, -KEYCAP_H / 2) * Box(KEYCAP_W, KEYCAP_W, KEYCAP_H)
    outer = fillet(outer.edges().filter_by(Axis.Z), CORNER_R)
    outer = outer.chamfer(TOP_EDGE_C, None, outer.edges().group_by(Axis.Z)[-1])
    pw, pd = POCKET_W, POCKET_D + offset
    depth = KEYCAP_H - TOP_T
    pocket = Pos(0, 0, -KEYCAP_H + depth / 2 - 0.01) * Box(pw, pd, depth + 0.02)
    pocket = fillet(pocket.edges().filter_by(Axis.Z), POCKET_R)
    part = outer - (_clip_pocket(*clip) if style == "clip" else _mikefive_pocket(*clip) if style == "mikefive" else _upright_pocket() if style == "upright" else pocket)
    if homing:
        gw, gd, gh = HOMING_GROOVE
        part = part - Pos(0, 0, -gh / 2 + 0.01) * Box(gw, gd, gh + 0.02)
    nw, nd, nh = NOTCH
    for i in range(notches):  # 手前（−y）のスカートの下端に、左から並べる
        x = (i - (notches - 1) / 2) * (nw + 0.8)
        part = part - Pos(x, -KEYCAP_W / 2 + nd / 2 - 0.01, -KEYCAP_H + nh / 2 - 0.01) * Box(nw, nd + 0.02, nh + 0.02)
    return part


def print_pose(part):
    """刷る向き（天面を台に付ける）。台の面が Z = 0。"""
    return Pos(0, 0, 0) * (Rot(180, 0, 0) * part)


def coupon():
    """試し片: 寸法を 0.05 mm ずつ変えた 7 個を、刷る向きで横に並べる。切り欠きの数が左からの番号。"""
    caps = [Pos(i * PLATE_PITCH, 0, 0) * print_pose(make_keycap(o, notches=i + 1)) for i, o in enumerate(COUPON_OFFSETS)]
    return Compound(children=caps)


def plate():
    """全部を刷るとき: 刷る向きで 7 列に並べる。F・J の 2 個は最後の行に置く。"""
    n, n_homing = PLATE_COUNT
    caps = []
    for i in range(n):
        homing = i >= n - n_homing
        caps.append(Pos((i % 7) * PLATE_PITCH, (i // 7) * PLATE_PITCH, 0) * print_pose(make_keycap(homing=homing, **FINAL)))
    return Compound(children=caps)


def main() -> None:
    out = Path(sys.argv[1])
    offset = float(sys.argv[2]) if len(sys.argv) > 2 else POCKET_OFFSET_MM
    out.mkdir(parents=True, exist_ok=True)
    export_stl(print_pose(make_keycap(**FINAL)), str(out / "keycap.stl"))  # 刷る向き
    export_stl(print_pose(make_keycap(homing=True, **FINAL)), str(out / "keycap_homing.stl"))
    export_stl(coupon(), str(out / "coupon.stl"))
    export_stl(plate(), str(out / "plate.stl"))
    trial = out / "trial"
    trial.mkdir(exist_ok=True)
    trials = {f"keycap_M{i}": make_keycap(offset, style="mikefive", notches=i, clip=c) for i, c in enumerate(MIKEFIVE_TRIALS, 1)}
    for name, cap in trials.items():
        export_stl(print_pose(cap), str(trial / f"{name}.stl"))
    # 印刷の設定が入った 3MF は build_keycap_3mf.py で作る
    sizes = ", ".join(f"{i + 1}: {POCKET_W:.2f} × {POCKET_D + o:.2f}" for i, o in enumerate(COUPON_OFFSETS))
    print(f"wrote {out}: keycap / keycap_homing / plate (offset {offset:+.2f}), coupon 切り欠きの数 → 内側の寸法 {sizes}")


if __name__ == "__main__":
    main()
