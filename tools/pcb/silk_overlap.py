"""基板の表のシルクの文字が、ほかの文字・シルクの線・パッドに重なっていないか、部品の枠の線どうしが重なっていないかを調べる（KiCad 同梱の Python で実行する）。

  tools/pcb/kicad_python.sh tools/pcb/silk_overlap.py <基板.kicad_pcb> [すき間 mm（既定 0.05）]

文字の外接の箱どうしで比べる。シルクの矩形の枠は線だけを見る（枠の中に置いた文字はよい）。重なりがあれば終了コード 1。
JLC は パッドに重なったシルクを削るので、文字が欠けて読めなくなる。
"""
import sys

import pcbnew


def _mm(bb):
    return [pcbnew.ToMM(v) for v in (bb.GetLeft(), bb.GetTop(), bb.GetRight(), bb.GetBottom())]


def _hit(a, c, m):
    return a[0] - m < c[2] and c[0] < a[2] + m and a[1] - m < c[3] and c[1] < a[3] + m


def main(path, margin=0.05):
    board = pcbnew.LoadBoard(path)
    texts, shapes = [], []
    for d in board.GetDrawings():
        if isinstance(d, pcbnew.PCB_TEXT) and d.GetLayer() == pcbnew.F_SilkS:
            texts.append((f"文字「{d.GetText()}」", _mm(d.GetBoundingBox())))
    for fp in board.GetFootprints():
        ref = fp.GetReference()
        r = fp.Reference()
        if r.IsVisible() and r.GetLayer() == pcbnew.F_SilkS:
            texts.append((f"{ref} の部品番号", _mm(r.GetBoundingBox())))
        for g in fp.GraphicalItems():
            if g.GetLayer() == pcbnew.F_SilkS and not isinstance(g, pcbnew.PCB_TEXT):
                shapes.append((f"{ref} のシルク", _mm(g.GetBoundingBox()), g.GetShape() == pcbnew.SHAPE_T_RECT))
        for p in fp.Pads():
            shapes.append((f"{ref}.{p.GetNumber()} のパッド", _mm(p.GetBoundingBox()), False))
    out = []
    for i, (na, a) in enumerate(texts):
        out += [f"{na} × {nc}" for nc, c in texts[i + 1:] if _hit(a, c, margin)]
        for nc, c, rect in shapes:
            if not _hit(a, c, margin):
                continue
            if rect:
                l, t, r_, b = c
                w = 0.15
                edges = [(l - w, t - w, r_ + w, t + w), (l - w, b - w, r_ + w, b + w),
                         (l - w, t - w, l + w, b + w), (r_ - w, t - w, r_ + w, b + w)]
                if not any(_hit(a, e, margin) for e in edges):
                    continue
            out.append(f"{na} × {nc}")
    lines = []                                   # 部品ごとのシルクの線（矩形の枠は 4 辺に分ける）
    for fp in board.GetFootprints():
        for g in fp.GraphicalItems():
            if g.GetLayer() != pcbnew.F_SilkS or isinstance(g, pcbnew.PCB_TEXT):
                continue
            l, t, r_, b = _mm(g.GetBoundingBox())
            if g.GetShape() == pcbnew.SHAPE_T_RECT:
                lines += [(fp.GetReference(), e) for e in ((l, t, r_, t), (l, b, r_, b), (l, t, l, b), (r_, t, r_, b))]
            else:
                lines.append((fp.GetReference(), (l, t, r_, b)))
    for i, (ra, a) in enumerate(lines):
        for rb, c in lines[i + 1:]:
            if ra != rb and _hit(a, c, 0.1):
                out.append(f"{ra} の枠の線 × {rb} の枠の線")
    out = list(dict.fromkeys(out))
    for s in out:
        print("シルクの重なり:", s)
    print(f"silk: {len(texts)} 個の文字、重なり {len(out)} 件")
    return 1 if out else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1], float(sys.argv[2]) if len(sys.argv) > 2 else 0.05))
