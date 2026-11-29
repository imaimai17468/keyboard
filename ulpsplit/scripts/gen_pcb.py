#!/usr/bin/env python3
"""左右の基板（.kicad_pcb）を生成する。配線はしない（ulpsplit/scripts/build_pcb.sh で Freerouting にかける）。

部品の位置とネットは ulpsplit/scripts/netlist.py が決める。ここは KiCad に置くだけ。
KiCad 同梱の Python で実行する:
  scripts/kicad_python.sh ulpsplit/scripts/gen_pcb.py left ulpsplit/data/parts.json ulpsplit/data/layout_params.json ulpsplit/pcb/left.kicad_pcb

回転: layout の rot_deg は y が下向きで時計回りが正。KiCad の向きは反時計回りが正なので、符号を反転して渡す。XIAO の rot_deg は KiCad の向き。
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
from netlist import ANTENNA_KEEPOUT_MM, XIAO_L, XIAO_USB_MM, XIAO_W, board_items, nets  # noqa: E402
from parts import load_parts  # noqa: E402

ULP_LIB = ROOT / "ulpsplit/pcb/lib/ulp.pretty"
MACJIS_LIB = ROOT / "pcb/lib/keyboard.pretty"
STOCK_LIB = Path("/Applications/KiCad/KiCad.app/Contents/SharedSupport/footprints")
XIAO_ANTENNA_MM = 7.0  # XIAO の中心から USB と反対側へ、この距離より先がアンテナ部（macjis と同じ）
EDGE_KEEPOUT_MM = 0.6
# 基板の輪郭（ulpsplit/scripts/contour.py が .venv の Python で書き出す。KiCad の Python では build123d が使えない）
CONTOUR = ROOT / "ulpsplit/build/layout/contour.json"


def _pad_map(n: dict) -> dict[str, dict[str, str]]:
    out: dict[str, dict[str, str]] = {}
    for net, pads in n.items():
        for ref, pad in pads:
            out.setdefault(ref, {})[pad] = net
    return out


def _outline(b: Builder, pts: list) -> None:
    """contour.json の基板の輪郭（0.5 mm ごとの点）を Edge.Cuts の線で結ぶ。"""
    for (ax, ay), (bx, by) in zip(pts, pts[1:] + pts[:1]):
        s = pcbnew.PCB_SHAPE(b.board, pcbnew.SHAPE_T_SEGMENT)
        s.SetStart(mm(ax, ay))
        s.SetEnd(mm(bx, by))
        s.SetLayer(pcbnew.Edge_Cuts)
        s.SetWidth(pcbnew.FromMM(0.1))
        b.board.Add(s)


def _edge_keepout(b: Builder, pts: list, w: float, step: int = 1) -> None:
    """輪郭に沿った配線禁止の帯。Freerouting は基板の端からの距離を知らないため。"""
    rects = []
    for i in range(0, len(pts), step):
        (ax, ay), (bx, by) = pts[i], pts[(i + step) % len(pts)]
        rects.append((min(ax, bx) - w, min(ay, by) - w, max(ax, bx) + w, max(ay, by) + w))
    b.keepout(rects)


def _mount_hole(b: Builder, ref: str, x: float, y: float) -> None:
    b.place(load(STOCK_LIB / "MountingHole.pretty", "MountingHole_2.2mm_M2_ISO14580"), ref, x, y)


def _plate(side: str, layout: Path, dst: Path) -> None:
    spec = json.loads(layout.read_text())[side]
    b = Builder()
    b.board.GetDesignSettings().SetBoardThickness(pcbnew.FromMM(spec["thickness"]))
    _outline(b, spec["outline"])
    for i, (x, y) in enumerate(spec["screws"], start=1):
        _mount_hole(b, f"H{i}", x, y)
    b.board.Save(str(dst))


def main() -> None:
    if sys.argv[1] == "--plate":
        _plate(sys.argv[2], Path(sys.argv[3]), Path(sys.argv[4]))
        return
    side, parts_path, params_path, dst = sys.argv[1], Path(sys.argv[2]), Path(sys.argv[3]), Path(sys.argv[4])
    parts = load_parts(parts_path)
    left = assign(generate(json.loads(params_path.read_text()), parts, "left"))
    it = board_items(side, left, parts)
    pads = _pad_map(nets(left))
    b = Builder()
    b.board.GetDesignSettings().SetBoardThickness(pcbnew.FromMM(parts["pcb"]["t"]))

    for s in it["switches"]:
        b.place(load(ULP_LIB, "Cherry_ULP_TH"), s["ref"], s["x_mm"], s["y_mm"], -s["rot_deg"], pads=pads[s["ref"]])
    for d in it["diodes"]:
        b.place(load(STOCK_LIB / "Diode_SMD.pretty", "D_SOD-123"), d["ref"], d["x_mm"], d["y_mm"], -d["rot_deg"],
                pads=pads[d["ref"]])

    x = it["xiao"]
    b.place(load(MACJIS_LIB, "XIAO-nRF52840-Plus-SMD"), "U1", x["x_mm"], x["y_mm"], x["rot_deg"], pads=pads["U1"])
    # アンテナ部（USB と反対側の端から先）の下と、その先 7 mm は両面とも配線しない。
    # 裏に露出したパッドがあるので、モジュールの中央の下の表面にも配線を通さない（macjis と同じ）
    end = x["y_mm"] + XIAO_L / 2
    ant = x["y_mm"] + XIAO_ANTENNA_MM
    xa, xb = x["x_mm"] - XIAO_W / 2, x["x_mm"] + XIAO_W / 2
    b.keepout([(xa + 2.6, ant, xb - 2.6, end), (xa, end, xb, end + ANTENNA_KEEPOUT_MM)])
    b.keepout([(x["x_mm"] - 5.0, x["y_mm"] - XIAO_L / 2,
                x["x_mm"] + 5.0, end)], cu=(pcbnew.F_Cu,), vias=False)

    p1, p2 = it["bat_pads"]
    b.place(load(STOCK_LIB / "Connector_PinHeader_2.54mm.pretty", "PinHeader_1x02_P2.54mm_Vertical"), "BT1",
            p1["x_mm"], p1["y_mm"], 0.0, pads=pads["BT1"])

    outline = json.loads(CONTOUR.read_text())[side]
    for i, (sx, sy) in enumerate(((sx, sy) for sx, sy in outline["screws"] if sy > 0), start=1):
        _mount_hole(b, f"H{i}", sx, sy)
        clearance = 2.7
        b.keepout([(sx - clearance, sy - clearance, sx + clearance, sy + clearance)])
    pts = outline["pcb"]
    _outline(b, pts)
    _edge_keepout(b, pts, EDGE_KEEPOUT_MM)

    dst.parent.mkdir(parents=True, exist_ok=True)
    b.board.Save(str(dst))
    ds = b.board.GetDesignSettings()
    project_path = dst.with_suffix(".kicad_pro")
    original = project_path.read_text() if project_path.exists() else "{}"
    project = json.loads(original)
    project.setdefault("meta", {"filename": project_path.name, "version": 1})
    rules = project.setdefault("board", {}).setdefault("design_settings", {}).setdefault("rules", {})
    rules.update({
        "min_track_width": pcbnew.ToMM(ds.m_TrackMinWidth),
        "min_clearance": pcbnew.ToMM(ds.m_MinClearance),
        "min_copper_edge_clearance": 0.5,
    })
    if project != json.loads(original):
        project_path.write_text(json.dumps(project, indent=2) + "\n")
    print(f"wrote {dst}: {len(it['switches'])} switches, {len(b.nets)} nets, USB-C at ({x['x_mm']:.2f}, {x['y_mm'] - XIAO_USB_MM:.2f})")


if __name__ == "__main__":
    main()
