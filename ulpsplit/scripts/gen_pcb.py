#!/usr/bin/env python3
"""左右の基板（.kicad_pcb）を生成する。配線はしない（ulpsplit/scripts/build_pcb.sh で Freerouting にかける）。

部品の位置とネットは ulpsplit/scripts/netlist.py が決める。ここは KiCad に置くだけ。
KiCad 同梱の Python で実行する:
  scripts/kicad_python.sh ulpsplit/scripts/gen_pcb.py left ulpsplit/data/parts.json ulpsplit/data/layout_params.json ulpsplit/pcb/left.kicad_pcb

回転: layout の rot_deg は y が下向きで時計回りが正。KiCad の向きは反時計回りが正なので、符号を反転して渡す。
"""
import json
import sys
from pathlib import Path

import pcbnew

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
sys.path.insert(0, str(HERE))
# macjis の scripts/gen_pcb.py の部品を置く道具（Builder など）を、名前がぶつからないようパスで読む
import importlib.util  # noqa: E402

_spec = importlib.util.spec_from_file_location("macjis_gen_pcb", ROOT / "scripts/gen_pcb.py")
_macjis = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_macjis)
Builder, load, mm = _macjis.Builder, _macjis.load, _macjis.mm
from layout import generate  # noqa: E402
from matrix import assign  # noqa: E402
from netlist import XIAO_L, XIAO_USB_MM, XIAO_W, board_items, nets  # noqa: E402
from parts import load_parts  # noqa: E402

ULP_LIB = ROOT / "ulpsplit/pcb/lib/ulp.pretty"
MACJIS_LIB = ROOT / "pcb/lib/keyboard.pretty"
STOCK_LIB = Path("/Applications/KiCad/KiCad.app/Contents/SharedSupport/footprints")
XIAO_ANTENNA_MM = 7.0  # XIAO の中心から USB と反対側へ、この距離より先がアンテナ部（macjis と同じ）
EDGE_KEEPOUT_MM = 0.6


def _pad_map(n: dict) -> dict[str, dict[str, str]]:
    out: dict[str, dict[str, str]] = {}
    for net, pads in n.items():
        for ref, pad in pads:
            out.setdefault(ref, {})[pad] = net
    return out


def _outline(b: Builder, o: dict, side: str) -> None:
    def seg(a, c):
        s = pcbnew.PCB_SHAPE(b.board, pcbnew.SHAPE_T_SEGMENT)
        s.SetStart(mm(*a))
        s.SetEnd(mm(*c))
        s.SetLayer(pcbnew.Edge_Cuts)
        s.SetWidth(pcbnew.FromMM(0.1))
        b.board.Add(s)

    def arc(center, start):
        s = pcbnew.PCB_SHAPE(b.board, pcbnew.SHAPE_T_ARC)
        s.SetCenter(mm(*center))
        s.SetStart(mm(*start))
        s.SetArcAngleAndEnd(pcbnew.EDA_ANGLE(90, pcbnew.DEGREES_T), True)
        s.SetLayer(pcbnew.Edge_Cuts)
        s.SetWidth(pcbnew.FromMM(0.1))
        b.board.Add(s)

    x0, y0, x1, y1, rf, rb = o["x0"], o["y0"], o["x1"], o["y1"], o["r_front"], o["r_back"]
    nx0, ny0, nx1, ny1 = o["notch"]
    seg((x0 + rb, y0), (x1 - rb, y0))
    arc((x1 - rb, y0 + rb), (x1 - rb, y0))
    if side == "left":  # 電池の切り欠きは右の辺
        seg((x1, y0 + rb), (x1, ny0))
        seg((x1, ny0), (nx0, ny0))
        seg((nx0, ny0), (nx0, ny1))
        seg((nx0, ny1), (x1, ny1))
        seg((x1, ny1), (x1, y1 - rf))
    else:
        seg((x1, y0 + rb), (x1, y1 - rf))
    arc((x1 - rf, y1 - rf), (x1, y1 - rf))
    seg((x1 - rf, y1), (x0 + rf, y1))
    arc((x0 + rf, y1 - rf), (x0 + rf, y1))
    if side == "right":  # 電池の切り欠きは左の辺
        seg((x0, y1 - rf), (x0, ny1))
        seg((x0, ny1), (nx1, ny1))
        seg((nx1, ny1), (nx1, ny0))
        seg((nx1, ny0), (x0, ny0))
        seg((x0, ny0), (x0, y0 + rb))
    else:
        seg((x0, y1 - rf), (x0, y0 + rb))
    arc((x0 + rb, y0 + rb), (x0, y0 + rb))


def main() -> None:
    side, parts_path, params_path, dst = sys.argv[1], Path(sys.argv[2]), Path(sys.argv[3]), Path(sys.argv[4])
    parts = load_parts(parts_path)
    left = assign(generate(json.loads(params_path.read_text()), parts, "left"))
    it = board_items(side, left, parts)
    pads = _pad_map(nets(left))
    b = Builder()

    for s in it["switches"]:
        b.place(load(ULP_LIB, "Cherry_ULP_TH"), s["ref"], s["x_mm"], s["y_mm"], -s["rot_deg"], pads=pads[s["ref"]])
    for d in it["diodes"]:
        b.place(load(STOCK_LIB / "Diode_SMD.pretty", "D_SOD-123"), d["ref"], d["x_mm"], d["y_mm"], -d["rot_deg"],
                pads=pads[d["ref"]])

    x = it["xiao"]
    b.place(load(MACJIS_LIB, "XIAO-nRF52840-Plus-SMD"), "U1", x["x_mm"], x["y_mm"], x["rot_deg"], pads=pads["U1"])
    # アンテナ部（USB と反対側の端から先）の下と、その先 7 mm は両面とも配線しない。
    # 裏に露出したパッドがあるので、モジュールの中央の下の表面にも配線を通さない（macjis と同じ）
    sgn = 1.0 if x["rot_deg"] == 0.0 else -1.0  # USB-C の向き（+x か -x）
    end = x["x_mm"] - sgn * XIAO_L / 2
    ant = x["x_mm"] - sgn * XIAO_ANTENNA_MM
    far = end - sgn * 7.0
    ya, yb = x["y_mm"] - XIAO_W / 2, x["y_mm"] + XIAO_W / 2
    b.keepout([(min(end, ant), ya + 2.6, max(end, ant), yb - 2.6), (min(far, end), ya, max(far, end), yb)])
    b.keepout([(x["x_mm"] - XIAO_L / 2, x["y_mm"] - 5.0, x["x_mm"] + XIAO_L / 2, x["y_mm"] + 5.0)],
              cu=(pcbnew.F_Cu,), vias=False)

    p1, p2 = it["bat_pads"]
    b.place(load(STOCK_LIB / "Connector_PinHeader_2.54mm.pretty", "PinHeader_1x02_P2.54mm_Vertical"), "BT1",
            p1["x_mm"], p1["y_mm"], 0.0, pads=pads["BT1"])

    o = it["outline"]
    _outline(b, o, side)
    b.edge_keepout(o["x0"], o["y0"], o["x1"], o["y1"], EDGE_KEEPOUT_MM)
    nx0, ny0, nx1, ny1 = o["notch"]
    m = EDGE_KEEPOUT_MM
    b.keepout([(nx0 - m, ny0 - m, nx1 + m, ny1 + m)])

    dst.parent.mkdir(parents=True, exist_ok=True)
    b.board.Save(str(dst))
    ds = b.board.GetDesignSettings()
    dst.with_suffix(".kicad_pro").write_text(json.dumps({
        "meta": {"filename": dst.with_suffix(".kicad_pro").name, "version": 1},
        "board": {"design_settings": {"rules": {
            "min_track_width": pcbnew.ToMM(ds.m_TrackMinWidth),
            "min_clearance": pcbnew.ToMM(ds.m_MinClearance),
            "min_copper_edge_clearance": 0.5,
        }}},
    }, indent=2))
    print(f"wrote {dst}: {len(it['switches'])} switches, {len(b.nets)} nets, USB-C at x={x['x_mm'] + sgn * XIAO_USB_MM:.2f}")


if __name__ == "__main__":
    main()
