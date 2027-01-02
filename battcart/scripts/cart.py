"""単3を1本入れた箱を横から差し込む電池部。x=差し込む向き（入口が0、奥が＋）、y=前後（＋がキーの側）、z=上。mm"""
from build123d import *

# 電池（LR6 の最大・最小）
CELL_D, CELL_L, CELL_L_MIN, NUB_D, NUB_H = 14.5, 50.5, 49.2, 5.5, 1.0
# 端子（タカチ IT-3SP ＋、IT-3SM −。図面の値）
PL, PL_FAR, PL_TAB, TAB_L, TAB_W, PL_T, DOME, SPRING_FREE = 12.0, 5.0, 7.0, 6.0, 3.0, 0.3, 1.5, 10.0
SPRING_D = 8.5   # 図から読んだ値。実物で測る
# 差し込み口
FLOOR, GAP, WALL_L, WALL_C, END = 1.6, 0.3, 1.6, 2.4, 2.0
# 箱（z は箱の底から）
HW, CF, R = 9.1, 1.2, 7.5
CZ = CF + R                 # 丸い受けの中心
LIP = 6.95                  # 受けの開きの半分（13.9 mm）
TOP, CH = 12.7, 1.6         # 壁の上端、肩の面取り
GRIP, HIGH = 8.0, 14.4      # 外に出る長さ、つまみの高さ
Z0 = FLOOR + GAP            # 箱の底の高さ
CELLZ = CF + CELL_D / 2     # 電池の中心（箱の底から）
# 前後の位置
PX = 1.6                    # ＋の板の背
TIP = PX + DOME             # ＋の端子の先＝電池の＋の先
GUARD = TIP + 0.4           # 逆向きの電池を止める壁の面
CELL_END = TIP + CELL_L
CART_END = CELL_END + 0.4 + 1.4
SEAT = CELL_END + 5.0       # −の板の背（ばねは最大の電池で 5.0 mm まで縮む）
OVER = 0.4                  # 掛かったあと、さらに押し込める量
# 爪の腕
ARM_T, ARM_H, ARM_ROOT, HOOK_X, HOOK_OUT, HOOK_L = 2.0, 3.8, 22.0, 3.0, 1.3, 3.5
EDGE = 5.3                  # 腕の所の底板の端
ROOM = 12.0                 # 昇圧モジュールの部屋
LEN = SEAT + END + ROOM + WALL_L


def box(x0, x1, y0, y1, z0, z1):
    return Pos((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2) * Box(x1 - x0, y1 - y0, z1 - z0)


def prism(pts, x0, x1):
    """yz の多角形を x0 から x1 まで"""
    f = make_face(Polyline(*[(x0, y, z) for y, z in pts], close=True))
    return Solid(extrude(f, amount=x1 - x0, dir=(1, 0, 0)).wrapped) if False else extrude(f, amount=x1 - x0, dir=(1, 0, 0))


def cyl(r, x0, x1, z, y=0):
    return Pos((x0 + x1) / 2, y, z) * Rot(0, 90, 0) * Cylinder(r, x1 - x0)


def one(s):
    return s if isinstance(s, Solid) else s.solids()[0] if len(s.solids()) == 1 else s


def arm():
    """爪の腕（箱と一体。たわむ部分だけ）"""
    a = box(-0.6, ARM_ROOT, -HW, -HW + ARM_T, 0, ARM_H)
    a += box(-GRIP, -0.6, -11.0, -8.6, 0, 12.0)
    a += box(-GRIP, -0.6, -9.1, -HW + ARM_T, 0, ARM_H)
    f = make_face(Polyline((HOOK_X, -HW, 0), (HOOK_X, -HW - HOOK_OUT, 0), (HOOK_X + 0.8, -HW - HOOK_OUT, 0),
                           (HOOK_X + HOOK_L, -HW, 0), close=True))
    return a + extrude(f, amount=ARM_H, dir=(0, 0, 1))


def frame():
    """箱の、腕を除いた部分"""
    full = [(-HW, 0), (HW, 0), (HW, TOP - CH), (HW - CH, TOP), (-HW + CH, TOP), (-HW, TOP - CH)]
    front = [(-EDGE, 0), (HW, 0), (HW, TOP - CH), (HW - CH, TOP), (-6.8, TOP), (-6.8, 5.8), (-EDGE, 4.3)]
    grip = [(-EDGE, 0), (11.8, 0), (11.8, HIGH), (-6.8, HIGH), (-6.8, 5.8), (-EDGE, 4.3)]
    s = prism(full, ARM_ROOT, CART_END) + prism(front, -0.8, GUARD)
    s += prism([(-EDGE, 0), (HW, 0), (HW, TOP - CH), (HW - CH, TOP), (-EDGE, TOP)], GUARD, ARM_ROOT)
    s += prism(grip, -GRIP, -0.8)
    s -= cyl(R, GUARD, CELL_END + 0.4, CZ) + box(GUARD, CELL_END + 0.4, -LIP, LIP, CZ, 20)
    s -= cyl(5.25, CELL_END, CART_END + 1, CELLZ) + box(CELL_END, CART_END + 1, -5.25, 5.25, CELLZ, 20)
    # ＋の板の溝（上から入れる）と、先だけが通る切り欠き
    s -= box(PX, PX + 0.5, -PL_FAR - 0.2, PL_TAB + 0.2, CELLZ - PL / 2 - 0.2, 20)
    s -= box(PX, PX + 0.5, 0, 12, CELLZ - TAB_W / 2 - 0.2, 20)
    s -= cyl(3.4, PX, GUARD + 1, CELLZ) + box(PX, GUARD + 1, -3.4, 3.4, CELLZ, 20)
    # 折った足が寝るくぼみ
    s -= box(PX, 7.0, HW - 0.5, 12, CELLZ - TAB_W / 2 - 0.4, 20)
    return s


def cart():
    return frame() + arm()


def bay():
    w = HW + GAP
    yo0, yo1 = -w - WALL_L, w + WALL_C
    top = Z0 + HIGH
    k = HW + TOP - CH + Z0 + GAP * 2 ** .5       # 45°の面 y+z=k
    s = box(0, LEN, yo0, yo1, 0, top)
    hole = [(-w, FLOOR), (w, FLOOR), (w, k - w), (7.7, k - 7.7), (7.7, top + 1), (-7.7, top + 1), (-7.7, k - 7.7), (-w, k - w)]
    s -= prism(hole, -1, SEAT)
    s -= box(SEAT + END, LEN - WALL_L, -w, w, FLOOR, top + 1)
    # 押し込みすぎを止める段（奥の下の左右）
    for a, b in ((-w, -6.4), (6.4, w)):
        s += box(CART_END + OVER, SEAT, a, b, FLOOR, FLOOR + 3)
    z = Z0 + CELLZ
    # −の板を押さえる爪（板は上から入れる）
    for a, b in ((-w, -PL_FAR + 0.6), (PL_TAB - 0.6, w)):
        s += box(SEAT - PL_T - 0.2 - 1.2, SEAT - PL_T - 0.2, a, b, FLOOR, z + 2)
    s -= box(SEAT - PL_T - 0.2, SEAT, -PL_FAR - 0.2, PL_TAB + 0.2, z - PL / 2 - 0.1, top + 1)
    s -= box(SEAT - PL_T - 0.2, SEAT, 0, 15, z - TAB_W / 2 - 0.1, top + 1)
    # 爪の窓
    s -= box(HOOK_X, HOOK_X + HOOK_L + 1.0, -12, -w, Z0 - 0.3, Z0 + ARM_H + 0.4)
    # 板ばねの部屋
    s -= box(2.6, 16, w - 0.01, w + 1.5, z - 2.2, z + 2.2)
    return s


def cell(l=CELL_L):
    b = cyl(CELL_D / 2, TIP + NUB_H, TIP + l, Z0 + CELLZ)
    return b + cyl(NUB_D / 2, TIP, TIP + NUB_H, Z0 + CELLZ)


def plus():
    z = Z0 + CELLZ
    s = box(PX, PX + PL_T, -PL_FAR, PL_TAB, z - PL / 2, z + PL / 2)
    s += Pos(PX + PL_T + (DOME - PL_T) / 2, 0, z) * Rot(0, 90, 0) * Cone(3.0, 1.2, DOME - PL_T)
    s += box(PX, PX + PL_T, PL_TAB, HW - 0.5 + PL_T, z - 1.5, z + 1.5)
    return s + box(PX, PX + 4.1, HW - 0.5, HW - 0.5 + PL_T, z - 1.5, z + 1.5)


def minus():
    z = Z0 + CELLZ
    return box(SEAT - PL_T, SEAT, -PL_FAR, PL_TAB, z - PL / 2, z + PL / 2) + box(SEAT - PL_T, SEAT, PL_TAB, PL_TAB + TAB_L, z - 1.5, z + 1.5)


def spring():
    """縮んだばねの外形（筒）"""
    z = Z0 + CELLZ
    return cyl(SPRING_D / 2, CELL_END, SEAT - PL_T, z) - cyl(SPRING_D / 2 - 0.6, CELL_END - 1, SEAT, z)


def leaf():
    """＋を受ける板ばね（0.3 × 3 mm、差し込んだ位置）"""
    z, y = Z0 + CELLZ, HW - 0.5 + PL_T
    pts = [(3.2, y + .8), (4.4, y), (5.2, y), (15.8, HW + GAP + 1.2)]
    f = make_face(Polyline(*[(a, b, z - 1.5) for a, b in pts], *[(a, b + .3, z - 1.5) for a, b in reversed(pts)], close=True))
    return extrude(f, amount=3, dir=(0, 0, 1))


def boost():
    """秋月 113066（10 × 7.5 mm、高さは仮に 3 mm）"""
    x = SEAT + END + 1.0
    return box(x, x + 10, -3.75, 3.75, FLOOR + 0.5, FLOOR + 3.5)


def placed(s):
    return Pos(0, 0, Z0) * s
