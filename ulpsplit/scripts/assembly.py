#!/usr/bin/env python3
"""KiCad の部品位置 CSV から、実装を依頼する部品（ダイオードだけ）の BOM と座標表を作る。

4 つ目の引数に panel を付けると、左右を 1 枚にまとめた基板（右の部品番号は 100 を足したもの）として確かめる。"""
import csv
import sys
from pathlib import Path

# JLCPCB に載せてもらうのはダイオードだけ。スイッチ（PG1316S）は LCSC に無いので
# 自分で買い、スイッチ用のステンシルでペーストを塗ってホットプレートでリフローする
# 列の名前は JLCPCB の見本（BOM: Comment / Designator / Footprint / LCSC Part #、
# 座標: Designator / Mid X / Mid Y / Layer / Rotation）にそろえる。KiCad の列名のままでは
# 2026-12-20 に JLCPCB の画面で「File processing failed」になった
PARTS = {
    "D": ("1N4148W", "SOD-123", "C81598"),
}


def main() -> None:
    pos, bom, placement = map(Path, sys.argv[1:4])
    numbers = list(range(1, 19))
    if sys.argv[4:] == ["panel"]:
        numbers += [n + 100 for n in numbers]
    with pos.open(newline="") as f:
        reader = csv.DictReader(f)
        rows = list(reader)
    groups = {prefix: [r for r in rows if r["Ref"].startswith(prefix)] for prefix in PARTS}
    for prefix, group in groups.items():
        expected = {f"{prefix}{i}" for i in numbers}
        if len(group) != len(expected) or {r["Ref"] for r in group} != expected:
            raise ValueError(f"{pos}: expected one placement for each of {sorted(expected)}")
        if any(r["Side"] != "top" for r in group):
            raise ValueError(f"{pos}: expected all {prefix} parts on the top side")
    with bom.open("w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["Comment", "Designator", "Footprint", "LCSC Part #"])
        for prefix, group in groups.items():
            value, footprint, lcsc = PARTS[prefix]
            writer.writerow([value, ",".join(r["Ref"] for r in group), footprint, lcsc])
    with placement.open("w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["Designator", "Mid X", "Mid Y", "Layer", "Rotation"])
        for group in groups.values():
            for r in group:
                writer.writerow([r["Ref"], f"{float(r['PosX']):.4f}mm", f"{float(r['PosY']):.4f}mm",
                                 "Top", f"{float(r['Rot']):g}"])
    print(f"assembly: {len(numbers)} diodes (switches are reflowed by hand) → {bom.name}, {placement.name}")


if __name__ == "__main__":
    main()
