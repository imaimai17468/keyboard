#!/usr/bin/env python3
"""JLC の部品の検索（読むだけの POST）で、LCSC 番号ごとに Basic か Extended か、JLC の在庫、型番を調べる。

usage: python3 tools/pcb/jlc_stock.py <BOM の csv | LCSC 番号> ... [--need N]

- BOM の csv（jlc_export.py が書く。列 "LCSC Part #" と "Designator"）を渡すと、行ごとに 1 枚あたりの数を数える
- --need は作る枚数。在庫が 1 枚あたりの数 × 枚数に届かない部品に印を付け、終了コードを 1 にする
- 出どころ: https://jlcpcb.com/api/overseas-pcb-order/v1/shoppingCart/smtGood/selectSmtComponentList
  （componentLibraryType: base = Basic、expand = Extended。preferredComponentFlag は Preferred Extended）
"""
import argparse
import csv
import datetime
import json
import sys
import time
import urllib.request

URL = "https://jlcpcb.com/api/overseas-pcb-order/v1/shoppingCart/smtGood/selectSmtComponentList"


def lookup(code: str) -> dict | None:
    body = json.dumps({"keyword": code, "currentPage": 1, "pageSize": 10}).encode()
    req = urllib.request.Request(URL, data=body, headers={"Content-Type": "application/json",
                                                          "User-Agent": "bom-check"})
    with urllib.request.urlopen(req, timeout=30) as r:
        data = json.load(r)
    for row in (data.get("data") or {}).get("componentPageInfo", {}).get("list") or []:
        if row.get("componentCode") == code:
            return row
    return None


def parts_from(args: list[str]) -> dict[str, int]:
    out: dict[str, int] = {}
    for a in args:
        if a.lower().endswith(".csv"):
            with open(a, newline="") as f:
                for row in csv.DictReader(f):
                    code = (row.get("LCSC Part #") or row.get("LCSC") or "").strip()
                    if code:
                        n = len([d for d in (row.get("Designator") or "").split(",") if d.strip()]) or 1
                        out[code] = out.get(code, 0) + n
        else:
            out.setdefault(a, 1)
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("items", nargs="+")
    ap.add_argument("--need", type=int, default=5, help="作る枚数（既定 5、JLC の PCBA の最小）")
    args = ap.parse_args()
    parts = parts_from(args.items)
    print(f"調べた日: {datetime.date.today().isoformat()}、出どころ: JLC の部品の検索（{URL}）")
    print("| LCSC | 型番 | 区分 | JLC 在庫 | 1 枚あたり | 足りるか |")
    print("|---|---|---|---|---|---|")
    short = 0
    for code, n in parts.items():
        row = lookup(code)
        time.sleep(0.3)
        if row is None:
            print(f"| {code} | 見つからない | – | – | {n} | 確かめる |")
            short += 1
            continue
        tier = {"base": "Basic", "expand": "Extended"}.get(row.get("componentLibraryType"), row.get("componentLibraryType"))
        if tier == "Extended" and row.get("preferredComponentFlag"):
            tier = "Extended（Preferred）"
        stock = int(row.get("stockCount") or 0)
        ok = stock >= n * args.need
        short += not ok
        print(f"| {code} | {row.get('componentModelEn')} | {tier} | {stock:,} | {n} | {'足りる' if ok else '足りない'} |")
    return 1 if short else 0


if __name__ == "__main__":
    sys.exit(main())
