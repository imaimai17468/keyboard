#!/usr/bin/env python3
"""配線済みの左右の基板を 1 枚の KiCad の基板にまとめる（KiCad 同梱の Python で動かす）。

左の基板はそのまま、右の基板は panel.json の dx だけ右へずらして足す。右の部品番号は 100 を足し（SW1 → SW101）、
ネットの名前には R_ を付けて、左右が別の回路のまま残るようにする。外形は panel_outline.py が作った線に引き直し、
切るための穴（めっきなし）を足す。

usage: kicad_python.sh panel.py <left.kicad_pcb> <right.kicad_pcb> <panel.json> <out.kicad_pcb>
"""
import json
import re
import sys

import pcbnew


def mm(x, y):
    return pcbnew.VECTOR2I(pcbnew.FromMM(x), pcbnew.FromMM(y))


def _net(board, name):
    n = board.FindNet(name)
    if n is None:
        n = pcbnew.NETINFO_ITEM(board, name)
        board.Add(n)
    return n


def _dup(item):
    """KiCad 10 の Duplicate は型によって引数の数が違い、BOARD_ITEM で返るので元の型に戻す。"""
    try:
        new = item.Duplicate(False)
    except TypeError:
        new = item.Duplicate()
    return new.Cast() if hasattr(new, "Cast") else new


def _items(coll):
    """KiCad 10 では、そのまま回すと型の無いオブジェクトが返ることがあるので、番号で取り出す。"""
    return [coll[i] for i in range(len(coll))]


def _rename(name):
    return name if not name else "R_" + name


def _line(board, a, b):
    s = pcbnew.PCB_SHAPE(board, pcbnew.SHAPE_T_SEGMENT)
    s.SetStart(mm(*a))
    s.SetEnd(mm(*b))
    s.SetLayer(pcbnew.Edge_Cuts)
    s.SetWidth(pcbnew.FromMM(0.1))
    board.Add(s)


def _loop(board, pts):
    for a, b in zip(pts, pts[1:] + pts[:1]):
        _line(board, a, b)


def main():
    left_path, right_path, panel_path, dst = sys.argv[1:5]
    panel = json.load(open(panel_path))
    board = pcbnew.LoadBoard(left_path)
    right = pcbnew.LoadBoard(right_path)
    shift = mm(panel["dx"], 0)

    old_edges = [d for d in _items(board.GetDrawings()) if d.GetLayer() == pcbnew.Edge_Cuts]

    for fp in _items(right.Footprints()):
        new = _dup(fp)
        m = re.fullmatch(r"([A-Z]+)(\d+)", fp.GetReference())
        if m:
            new.SetReference(f"{m[1]}{int(m[2]) + 100}")
        new.Move(shift)
        board.Add(new)
        for pad_new, pad_old in zip(new.Pads(), fp.Pads()):
            name = pad_old.GetNetname()
            pad_new.SetNet(_net(board, _rename(name)) if name else board.FindNet(""))
    for t in _items(right.GetTracks()):
        new = _dup(t)
        new.Move(shift)
        board.Add(new)
        name = t.GetNetname()
        new.SetNet(_net(board, _rename(name)) if name else board.FindNet(""))
    for z in _items(right.Zones()):
        new = _dup(z)
        new.Move(shift)
        board.Add(new)
        if not z.GetIsRuleArea():
            new.SetNet(_net(board, _rename(z.GetNetname())))
    for d in _items(right.GetDrawings()):
        if d.GetLayer() != pcbnew.Edge_Cuts:
            new = _dup(d)
            new.Move(shift)
            board.Add(new)

    # 左の基板の外形を消すのは、右の部品を写し終えてから（先に消すと、そのあと右の部品が型の無いオブジェクトで返った）
    for d in old_edges:
        board.Remove(d)
    _loop(board, panel["outer"])
    for h in panel["holes"]:
        _loop(board, h)

    # 切るための穴: めっきなしの穴だけのフットプリント
    for i, (x, y) in enumerate(panel["bites"], 1):
        fp = pcbnew.FOOTPRINT(board)
        fp.SetReference(f"MB{i}")
        fp.Reference().SetVisible(False)
        fp.Value().SetVisible(False)
        fp.SetAttributes(pcbnew.FP_EXCLUDE_FROM_POS_FILES | pcbnew.FP_EXCLUDE_FROM_BOM)
        pad = pcbnew.PAD(fp)
        pad.SetAttribute(pcbnew.PAD_ATTRIB_NPTH)
        pad.SetShape(pcbnew.PAD_SHAPE_CIRCLE)
        d = pcbnew.FromMM(panel["bite_d"])
        pad.SetSize(pcbnew.VECTOR2I(d, d))
        pad.SetDrillSize(pcbnew.VECTOR2I(d, d))
        ls = pcbnew.LSET()
        ls.AddLayer(pcbnew.F_Mask)
        ls.AddLayer(pcbnew.B_Mask)
        pad.SetLayerSet(ls)
        fp.Add(pad)
        fp.SetPosition(mm(x, y))
        board.Add(fp)

    board.Save(dst)
    n_fp = len(board.Footprints())
    print(f"panel: wrote {dst}: {n_fp} footprints ({len(panel['bites'])} cut holes), size {panel['size'][0]} x {panel['size'][1]} mm")


if __name__ == "__main__":
    main()
