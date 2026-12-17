"""配列の元データ（data/layout_params.json）から、キーの位置を作る。

座標は左手側が基準で、x は右向き、y は手前向き（mm）。原点は小指の列（col 0）の上の段（row 0）の、ズレを入れる前の位置。
回転 rot_deg は上から見て時計回り。row 0〜2 が 5 列 × 3 段、row 3 が親指。右手側は x と回転の符号を反転する。

使い方: ../.venv/bin/python scripts/layout.py  → build/layout/keys_left.json, keys_right.json
"""
from __future__ import annotations

import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PARAMS_PATH = ROOT / "data" / "layout_params.json"


def load_params() -> dict:
    return json.loads(PARAMS_PATH.read_text())


def generate(params: dict, side: str) -> list[dict]:
    if side not in ("left", "right"):
        raise ValueError(side)
    p = params["pitch_mm"]
    st = params["col_stagger_mm"]
    keys = []
    for c in range(params["cols"]):
        for r in range(params["rows"]):
            keys.append({"id": f"c{c}r{r}", "col": c, "row": r, "x_mm": c * p, "y_mm": r * p + st[c], "rot_deg": 0.0})
    hx, hy = 2 * p, 1 * p + st[2]          # 中指のホーム
    for i, t in enumerate(params["thumbs"]):
        keys.append({"id": f"t{i}", "col": 2 + i, "row": 3, "x_mm": hx + t["dx_mm"], "y_mm": hy + t["dy_mm"], "rot_deg": t["rot_deg"]})
    if side == "right":
        for k in keys:
            k["x_mm"], k["rot_deg"] = -k["x_mm"], -k["rot_deg"]
    return keys


def keycap_corners(key: dict, cap_mm: float = 18.0) -> list[tuple[float, float]]:
    """キーキャップの外形（上から見た四角）の角 4 つ。y が手前向きなので、普通の回転の式で時計回りになる。"""
    h = cap_mm / 2
    a = math.radians(key["rot_deg"])
    ca, sa = math.cos(a), math.sin(a)
    return [(key["x_mm"] + x * ca - y * sa, key["y_mm"] + x * sa + y * ca) for x, y in ((-h, -h), (h, -h), (h, h), (-h, h))]


def main() -> None:
    out = ROOT / "build" / "layout"
    out.mkdir(parents=True, exist_ok=True)
    params = load_params()
    for side in ("left", "right"):
        (out / f"keys_{side}.json").write_text(json.dumps(generate(params, side), ensure_ascii=False, indent=1))
    print(f"wrote {out}/keys_left.json, keys_right.json")


if __name__ == "__main__":
    main()
