"""基板の線の太さが、流れる電流に足りるかを調べる（KiCad 同梱の Python で実行する）。

  tools/pcb/kicad_python.sh tools/pcb/current_check.py <基板.kicad_pcb> <電流.json> [出力.md]

電流.json はプロジェクトごとに置く: {"copper_um": 35, "max_rise_c": 20, "nets": {ネット: [電流 A, "説明"], ...}}。
分かれ道で電流が変わるネットは {"what": 説明, "source": "J7.2", "pads": {"U5.5": 1.4, "R1.1": 0, ...}} と書く。
線を部品の足とビアでつないだ木とみなし、各区間の電流を「電源の足から見てその区間の先にある足の電流の和」にする
（輪になった区間は、ネットの電流の和を流すとみなす）。同時には流れない流れ方（放電と充電など）は
{"what": 説明, "cases": [{"source": ..., "pads": {...}}, ...]} と書き、区間ごとに大きい方を取る。
ネットの線（ベタは除く）のうち、いちばん細い所で温度上昇を見積もる。自動配線が部品の足の間を抜けるときに細くした
short_neck_mm（既定 3 mm）より短い区間は、熱が両側の太い銅へ逃げるので判定に入れず、表に別に書く。式は IPC-2221 の外層の目安
  I = 0.048 × ΔT^0.44 × A^0.725（I は A、ΔT は ℃、A は断面積 mil²）
を ΔT について解いたもの。ベタにつながるネット（GND など）は、ベタが電流を分けるので線の太さでは決めない。
ビアは 1 本あたり、めっきの筒（厚さ 25 µm と仮定）の断面積を線と同じ式で見る。
温度上昇が max_rise_c を超えるネットがあれば終了コード 1。
"""
import json
import math
import sys

import pcbnew

MIL = 0.0254  # mm
VIA_PLATING_MM = 0.025


def rise(i, area_mil2):
    """電流 i [A] が断面積 area [mil²] を流れるときの温度上昇 [℃]（IPC-2221 外層）。"""
    return (i / (0.048 * area_mil2 ** 0.725)) ** (1 / 0.44)


def allowed(area_mil2, dt):
    return 0.048 * dt ** 0.44 * area_mil2 ** 0.725


def _branch_currents(board, net, source, loads):
    """区間 → 電流。線の端・ビア・足を点とし、区間を辺とする。"""
    import collections
    key = lambda p: (round(pcbnew.ToMM(p.x), 2), round(pcbnew.ToMM(p.y), 2))
    pads = {f"{fp.GetReference()}.{p.GetNumber()}": p for fp in board.GetFootprints() for p in fp.Pads()
            if p.GetNetname() == net}
    segs = [t for t in board.GetTracks() if t.GetNetname() == net and t.GetClass() != "PCB_VIA"]
    adj = collections.defaultdict(set)

    def node(pt):
        for name, p in pads.items():
            if p.HitTest(pt):
                return ("pad", name)
        return ("pt", key(pt))

    edges = []
    for i, t in enumerate(segs):
        a, b = node(t.GetStart()), node(t.GetEnd())
        edges.append((a, b))
        adj[a].add((b, i))
        adj[b].add((a, i))
    total = sum(loads.values())
    out = {}
    for i, (a, b) in enumerate(edges):
        # 区間 i を除いて、電源の足から届く点を調べる
        start = ("pad", source)
        seen, stack = {start}, [start]
        while stack:
            u = stack.pop()
            for v, j in adj[u]:
                if j != i and v not in seen:
                    seen.add(v)
                    stack.append(v)
        if a in seen and b in seen:
            out[i] = total                      # 輪の中
        else:
            far = b if a in seen else a
            # far の側の足の電流の和
            seen2, stack = {far}, [far]
            while stack:
                u = stack.pop()
                for v, j in adj[u]:
                    if j != i and v not in seen2:
                        seen2.add(v)
                        stack.append(v)
            out[i] = sum(c for (k, n), c in ((v, loads.get(v[1], 0.0)) for v in seen2 if v[0] == "pad") if True)
    return segs, out


def main(pcb, spec_path, out=None):
    spec = json.loads(open(spec_path).read())
    t_mm = spec.get("copper_um", 35) / 1000.0
    limit = spec.get("max_rise_c", 20)
    board = pcbnew.LoadBoard(pcb)
    neck = spec.get("short_neck_mm", 3.0)
    vias = {}
    for t in board.GetTracks():
        if t.GetClass() == "PCB_VIA":
            vias.setdefault(t.GetNetname(), []).append(pcbnew.ToMM(t.GetDrill()))
    zoned = {z.GetNetname() for z in board.Zones()}
    rows, bad = [], []
    for net, entry in spec["nets"].items():
        if isinstance(entry, dict):
            what = entry["what"]
            cases = entry.get("cases") or [{"source": entry["source"], "pads": entry["pads"]}]
            amps, cur = 0.0, {}
            for c in cases:
                segs, cc = _branch_currents(board, net, c["source"], c["pads"])
                amps = max(amps, sum(c["pads"].values()))
                cur = {i: max(cur.get(i, 0.0), v) for i, v in cc.items()}
        else:
            amps, what = entry
            segs = [t for t in board.GetTracks() if t.GetNetname() == net and t.GetClass() != "PCB_VIA"]
            cur = {i: amps for i in range(len(segs))}
        if net in zoned:
            rows.append(f"| {net} | {what} | {amps:g} A | ベタ | — | — |")
            continue
        if not segs:
            rows.append(f"| {net} | {what} | {amps:g} A | 線なし × | — | — |")
            bad.append(net)
            continue
        worst, nk = None, ""
        for i, t in enumerate(segs):
            w, ln = pcbnew.ToMM(t.GetWidth()), pcbnew.ToMM(t.GetLength())
            if cur[i] <= 0:
                continue
            area = (w / MIL) * (t_mm / MIL)
            dt = rise(cur[i], area)
            if ln < neck:
                continue
            if worst is None or dt > worst[0]:
                worst = (dt, w, cur[i], area)
        short = [pcbnew.ToMM(t.GetWidth()) for i, t in enumerate(segs) if pcbnew.ToMM(t.GetLength()) < neck and cur[i] > 0]
        if worst is None:
            rows.append(f"| {net} | {what} | {amps:g} A | 短い区間だけ | — | — |")
            continue
        dt, w, c, area = worst
        if short and min(short) < w:
            nk = f"（{neck:g} mm より短い区間は {min(short):g} mm まで）"
        vtxt = "—"
        if net in vias:
            d = min(vias[net])
            va = math.pi * (d + VIA_PLATING_MM) * VIA_PLATING_MM / MIL ** 2
            vtxt = f"{len(vias[net])} 本（φ{d:g}、1 本 {allowed(va, limit):.1f} A まで）"
        ok = dt <= limit
        rows.append(f"| {net} | {what} | {amps:g} A | {w:g} mm に {c:g} A{nk} | {dt:.0f} ℃（{allowed(area, limit):.1f} A まで）"
                    f"{'' if ok else ' ×'} | {vtxt} |")
        if not ok:
            bad.append(net)
    text = "\n".join([f"銅の厚さ {t_mm * 1000:g} µm、温度上昇の上限 {limit:g} ℃（IPC-2221 の外層の目安）。"
                      "温度上昇は、電流と太さの組で最も厳しい区間の値。", "",
                      "| ネット | 何の電流 | 電流 | 最も厳しい区間 | 温度上昇（その太さで上限まで流せる電流） | ビア |",
                      "|---|---|---|---|---|---|"] + rows)
    print(text)
    if out:
        open(out, "w").write(text + "\n")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1], sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else None))
