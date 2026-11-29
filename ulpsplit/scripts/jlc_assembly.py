#!/usr/bin/env python3
"""kicad-cli の部品位置（CSV）から、JLCPCB の PCBA 用の BOM と CPL を作る。載せるのはダイオードだけ。

usage: python3 ulpsplit/scripts/jlc_assembly.py pos.csv bom.csv cpl.csv
"""
import csv
import sys
from pathlib import Path

DIODE_LCSC = "C81598"  # 1N4148W（SOD-123）、JLCPCB の Basic Parts


def main() -> None:
    pos, bom, cpl = (Path(a) for a in sys.argv[1:4])
    rows = [r for r in csv.DictReader(pos.open()) if r["Ref"].startswith("D")]
    with cpl.open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["Designator", "Mid X", "Mid Y", "Layer", "Rotation"])
        for r in rows:
            w.writerow([r["Ref"], f"{float(r['PosX']):.3f}mm", f"{float(r['PosY']):.3f}mm",
                        "Top" if r["Side"] == "top" else "Bottom", r["Rot"]])
    with bom.open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["Comment", "Designator", "Footprint", "LCSC Part #"])
        w.writerow(["1N4148W", ",".join(r["Ref"] for r in rows), "SOD-123", DIODE_LCSC])
    print(f"jlc: {len(rows)} diodes → {bom.name}, {cpl.name}")


if __name__ == "__main__":
    main()
