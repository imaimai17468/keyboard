#!/usr/bin/env python3
"""部品の寸法（ulpsplit/data/parts.json）を読む。

parts.json は確かめた寸法の唯一の置き場所。値ごとに出典 (source) と確かめた日 (checked) を持つ。
source が「未確認」の値は使えるが、読むたびに標準エラーへ警告を出す。
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

UNVERIFIED = "未確認"


def unverified_keys(path: Path) -> set[str]:
    raw = json.loads(Path(path).read_text())
    return {f"{part}.{name}" for part, dims in raw.items() for name, e in dims.items() if e["source"] == UNVERIFIED}


def load_parts(path: Path) -> dict[str, dict[str, float]]:
    raw = json.loads(Path(path).read_text())
    out: dict[str, dict[str, float]] = {}
    for part, dims in raw.items():
        out[part] = {}
        for name, entry in dims.items():
            if entry["source"] == UNVERIFIED:
                print(f"{UNVERIFIED}: {part}.{name}", file=sys.stderr)
            out[part][name] = float(entry["value"])
    return out
