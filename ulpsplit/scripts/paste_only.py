#!/usr/bin/env python3
"""基板のコピーを作り、指定した部品のパッドにだけクリームはんだ（F.Paste）を残す。

JLCPCB の実装（ダイオードだけ）と、自分でリフローするスイッチ用のステンシルで
ペーストを塗る所を分けるために使う。
  usage: paste_only.py <in.kicad_pcb> <out.kicad_pcb> <参照記号の頭> [...]
"""
import sys

import pcbnew


def main() -> None:
    src, dst, *prefixes = sys.argv[1:]
    if not prefixes:
        raise SystemExit("paste_only.py: give at least one reference prefix (e.g. D or SW)")
    board = pcbnew.LoadBoard(src)
    kept = removed = 0
    for fp in board.GetFootprints():
        ref = fp.GetReference()
        keep = any(ref.startswith(p) and ref[len(p):].isdigit() for p in prefixes)
        for pad in fp.Pads():
            layers = pad.GetLayerSet()
            if not layers.Contains(pcbnew.F_Paste):
                continue
            if keep:
                kept += 1
            else:
                layers.RemoveLayer(pcbnew.F_Paste)
                pad.SetLayerSet(layers)
                removed += 1
    if kept == 0:
        raise SystemExit(f"paste_only.py: no pads with paste matched {prefixes}")
    board.Save(dst)
    print(f"paste {'+'.join(prefixes)}: {kept} pads kept, {removed} removed")


if __name__ == "__main__":
    main()
