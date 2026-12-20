#!/usr/bin/env python3
"""左右の基板を 1 枚にまとめるときの外形を作る（2026-12-20、使う人が比べるために頼んだ）。

左の基板の右の辺と、右の基板の左の辺（どちらも合わせ目側のまっすぐな辺）を GAP_MM だけ離して並べ、
その間を幅 TAB_W_MM の橋でつなぐ。橋の両端（基板の辺の上）に小さい穴を並べ、届いたらニッパーで切る。
右の基板は KiCad のファイルの座標のまま dx だけ右へずらす。

usage: .venv/bin/python ulpsplit/scripts/panel_outline.py ulpsplit/build/layout/contour.json ulpsplit/build/layout/panel.json
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

from build123d import Pos

sys.path.insert(0, str(Path(__file__).resolve().parent))
from contour import _rect, face_from_points, hole_points, polygon_points  # noqa: E402

GAP_MM = 2.0  # 左右の基板の間
TAB_W_MM = 5.0  # 橋の幅
TAB_Y_MM = (12.0, 50.0, 62.0)  # 橋の位置（奥の辺からの距離）。電池の線のパッド（y 32〜35）の横は避ける
BITE_D_MM = 0.5  # 切るための穴の径
BITE_PITCH_MM = 0.8


def _face(points, holes):
    f = face_from_points(points)
    for h in holes:
        f = f - face_from_points(h)
    return f


def straight_edge_x(points, side: str, y0: float, y1: float) -> float:
    """y0〜y1 の間で、左の基板なら右の辺、右の基板なら左の辺の x（まっすぐな辺なので一定）。"""
    xs = [x for x, y in points if y0 <= y <= y1]
    return max(xs) if side == "left" else min(xs)


def main() -> None:
    c = json.loads(Path(sys.argv[1]).read_text())
    lo, hi = min(TAB_Y_MM) - TAB_W_MM, max(TAB_Y_MM) + TAB_W_MM
    lx = straight_edge_x(c["left"]["pcb"], "left", lo, hi)
    rx = straight_edge_x(c["right"]["pcb"], "right", lo, hi)
    dx = round(lx + GAP_MM - rx, 4)
    left = _face(c["left"]["pcb"], c["left"]["pcb_holes"])
    right = Pos(dx, 0) * _face(c["right"]["pcb"], c["right"]["pcb_holes"])
    panel = left.fuse(right)
    bites = []
    for ty in TAB_Y_MM:
        panel = panel.fuse(_rect(lx - 0.01, ty - TAB_W_MM / 2, lx + GAP_MM + 0.01, ty + TAB_W_MM / 2))
        n = int((TAB_W_MM - 1.0) / BITE_PITCH_MM) + 1
        y_first = ty - (n - 1) * BITE_PITCH_MM / 2
        for x in (lx, lx + GAP_MM):
            bites += [(round(x, 4), round(y_first + i * BITE_PITCH_MM, 4)) for i in range(n)]
    panel = panel.clean()
    faces = panel.faces()
    if len(faces) != 1:
        raise SystemExit(f"panel_outline.py: expected one connected outline, got {len(faces)}")
    f = faces[0]
    bb = f.bounding_box()
    out = {"dx": dx, "outer": polygon_points(f), "holes": hole_points(f), "bites": bites,
           "bite_d": BITE_D_MM, "size": [round(bb.max.X - bb.min.X, 2), round(bb.max.Y - bb.min.Y, 2)]}
    Path(sys.argv[2]).write_text(json.dumps(out))
    print(f"panel: {out['size'][0]} x {out['size'][1]} mm, right board shifted by {dx} mm, "
          f"{len(TAB_Y_MM)} tabs, {len(bites)} holes, {len(out['holes'])} inner cutouts")


if __name__ == "__main__":
    main()
