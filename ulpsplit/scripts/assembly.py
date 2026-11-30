#!/usr/bin/env python3
"""KiCad の部品位置 CSV から、実装を依頼する部品の BOM と座標表を作る。"""
import csv
import sys
from pathlib import Path

PARTS = {
    "SW": ("CPG1316S01D02-01", "Kailh", "PG1316S 25 gf surface-mount switch",
           "https://modulo.industries/product/pg1316s-switch/"),
    "D": ("1N4148W", "ST (Semtech)", "SOD-123 switching diode",
          "https://www.lcsc.com/product-detail/C81598.html"),
}


def main() -> None:
    pos, bom, placement = map(Path, sys.argv[1:4])
    with pos.open(newline="") as f:
        reader = csv.DictReader(f)
        fields = reader.fieldnames
        rows = list(reader)
    groups = {prefix: [r for r in rows if r["Ref"].startswith(prefix)] for prefix in PARTS}
    for prefix, group in groups.items():
        expected = {f"{prefix}{i}" for i in range(1, 19)}
        if len(group) != len(expected) or {r["Ref"] for r in group} != expected:
            raise ValueError(f"{pos}: expected one placement for each {prefix}1 through {prefix}18")
        if any(r["Side"] != "top" for r in group):
            raise ValueError(f"{pos}: expected all {prefix} parts on the top side")
    with bom.open("w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["Reference", "MPN", "Description", "Original", "Quantity", "Purchase Link"])
        for prefix, group in groups.items():
            mpn, manufacturer, description, url = PARTS[prefix]
            writer.writerow([",".join(r["Ref"] for r in group), mpn, description, manufacturer, len(group), url])
    with placement.open("w", newline="") as f:
        writer = csv.DictWriter(f, fields)
        writer.writeheader()
        writer.writerows(row for group in groups.values() for row in group)
    print(f"assembly: 18 switches + 18 diodes → {bom.name}, {placement.name}")


if __name__ == "__main__":
    main()
