"""分類したキーキャップを、sandsplit の配列の位置に置いた形（manifold3d）。

座標は scripts/assembly.py と同じ（y3 = -y、z は上向き）。キーキャップの下の端が z（既定 0）。
"""
from __future__ import annotations

from functools import lru_cache

import keycap_parts as C
from keycap_profile import key_class, shape_kwargs
from layout import generate, load_params


@lru_cache(maxsize=None)
def _cap(side: str, cls: str):
    key = next(k for k in generate(load_params(), side) if key_class(k) == cls)
    return C.sculpted(C.Shape(**shape_kwargs(key, side)))


def placed_keycaps(side: str, z: float = 0.0) -> list:
    """[(キー, 置いた形)]。"""
    out = []
    for k in generate(load_params(), side):
        m = _cap(side, key_class(k)).rotate([0, 0, -k["rot_deg"]]).translate([k["x_mm"], -k["y_mm"], z])
        out.append((k, m))
    return out
