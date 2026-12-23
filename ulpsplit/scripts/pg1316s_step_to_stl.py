"""Kailh の PG1316S の STEP を、Blender の完成図で使う 2 つの STL（金属の部品と透明の部品）に分ける。

使い方: .venv/bin/python -I ulpsplit/scripts/pg1316s_step_to_stl.py
STEP は modulo.industries の商品ページで配布されているもの（https://modulo.industries/wp-content/uploads/PG1316S.step）を
ulpsplit/build/ref/pg1316s/PG1316S.step に置く（2026-12-23 に使う人の了承を得てダウンロードした）。
STEP の 9 個の立体のうち、1・2 が透明な本体と軸、0・3〜7 が金属（底板、キャップをつかむ板 2 枚、ばね、接点）、
8 は付属のキーキャップなので使わない。底板の下面を基板の上面（z = 0）、本体の中心を原点に動かす。
"""
from pathlib import Path

from build123d import Compound, Pos, export_stl, import_step

REF = Path(__file__).resolve().parent.parent / "build/ref/pg1316s"
GROUPS = {"clear": [1, 2], "metal": [0, 3, 4, 5, 6, 7]}
MOVE = Pos(-4.755, -6.265, -10.24)  # STEP の座標での本体の中心と、底板の下面


def main():
    sol = import_step(str(REF / "PG1316S.step")).solids()
    assert len(sol) == 9, len(sol)
    for name, idx in GROUPS.items():
        c = Compound([MOVE * sol[i] for i in idx])
        export_stl(c, str(REF / f"pg1316s_{name}.stl"), tolerance=0.01, angular_tolerance=0.15)
        b = c.bounding_box()
        print(name, f"{b.size.X:.2f} x {b.size.Y:.2f}, z {b.min.Z:.2f}..{b.max.Z:.2f}")


if __name__ == "__main__":
    main()
