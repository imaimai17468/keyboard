#!/usr/bin/env python3
"""MakerWorld の Gridfinity Modular Drawer Generator で書き出した 3MF（枠・引き出し・ふた・取っ手が組んだ姿の 1 つの形）を
部品に分け、P2S の板（256 mm 角）に並べた Bambu Studio のプロジェクトの 3MF を作る。

usage: .venv/bin/python workshop/gridfinity/make_plates.py [出力フォルダ（既定 workshop/build/gridfinity）]

置き方は作者の答え（MakerWorld の質問欄、2026-10-30）: 枠・引き出し・ふたは組んだ姿のまま立てて刷り、取っ手の輪だけを前の面を
下にして寝かせる。サポートは要らない。部品は大きさで見分ける（枠 167.4 × 209.4 × 145.6、天面の土台と段の仕切り板は高さ 7.8 で、枠の上の端にある方が土台、取っ手 29.8 角）。
板の並び（Bambu Studio の板の原点）は、列の数 = √(板の数) を丸めて足りなければ 1 足した数、板の間隔 = 板の幅 × 1.2。
プリンター・材料・刷り方の設定は、元の 3MF の project_settings.config（P2S、0.4 mm ノズル、PLA Basic）をそのまま使う。
"""
import math
import re
import sys
import uuid
import zipfile
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
BED = 256.0
GAP = 1.2                     # 板の間隔（板の幅に対して）
SOURCES = {
    "upper": HERE / "Gridfinity引き出し_上の枠_4x5_2段x10u.3mf",
    "lower": HERE / "Gridfinity引き出し_下の枠_4x5_1段x20u.3mf",
}


def load(path):
    z = zipfile.ZipFile(path)
    s = z.read("3D/Objects/object_1.model").decode()
    v = np.array(re.findall(r'<vertex x="([^"]+)" y="([^"]+)" z="([^"]+)"', s), float)
    t = np.array(re.findall(r'<triangle v1="(\d+)" v2="(\d+)" v3="(\d+)"', s), int)
    settings = z.read("Metadata/project_settings.config")
    return v, t, settings


def split(v, t):
    """三角形でつながった頂点の組ごとに (頂点, 三角形) に分ける。"""
    p = np.arange(len(v))

    def find(a):
        while p[a] != a:
            p[a] = p[p[a]]
            a = p[a]
        return a
    for a, b, c in t:
        r = find(a)
        p[find(b)] = r
        p[find(c)] = r
    roots = np.array([find(i) for i in range(len(v))])
    out = []
    for r in np.unique(roots):
        idx = np.nonzero(roots == r)[0]
        remap = -np.ones(len(v), int)
        remap[idx] = np.arange(len(idx))
        tm = t[roots[t[:, 0]] == r]
        out.append((v[idx], remap[tm]))
    return out


def kind(vv):
    sx, sy, sz = vv.max(0) - vv.min(0)
    if sz < 40 and sy < 10:
        return "ring"
    if sz < 10:
        return "lid"
    if sy > 209.0 and sz > 140:
        return "housing"
    return "drawer"


def place(vv, kd):
    """刷る向きにして、xy の真ん中を原点、いちばん低い所を z = 0 にする。取っ手の輪は前の面（−y）を下にする。"""
    if kd == "ring":
        vv = vv @ np.array([[1, 0, 0], [0, 0, -1], [0, 1, 0]]).T      # 新しい z = 元の y
    lo, hi = vv.min(0), vv.max(0)
    return vv - np.array([(lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, lo[2]])


def plates_for(parts, name):
    """部品を板に分ける: 枠と取っ手、引き出し、天面の土台、段の仕切り板を 1 枚ずつ。"""
    by = {}
    top = max(vv.max(0)[2] for vv, _ in parts)
    for vv, tt in parts:
        k = kind(vv)
        if k == "lid":                                 # 枠の天面の土台（積むための Gridfinity の Lid）か、段の間の仕切り板か
            k = "lid" if vv.max(0)[2] > top - 0.5 else "divider"
        by.setdefault(k, []).append((place(vv, k), tt))
    assert len(by.get("housing", [])) == 1, {k: len(x) for k, x in by.items()}
    plates = []
    hv, ht = by["housing"][0]
    hw = hv.max(0)[0] - hv.min(0)[0]
    first = [("枠", hv, ht, 6 + hw / 2 - BED / 2, 0.0)]
    rings = by.get("ring", [])
    for i, (rv, rt) in enumerate(rings):
        first.append(("取っ手", rv, rt, BED / 2 - 25, (i - (len(rings) - 1) / 2) * 40))
    plates.append((f"{name} 枠と取っ手", first))
    for i, (dv, dt) in enumerate(sorted(by.get("drawer", []), key=lambda p: -p[0].max(0)[2])):
        plates.append((f"{name} 引き出し {i + 1}", [("引き出し", dv, dt, 0.0, 0.0)]))
    for lv, lt in by.get("lid", []):
        plates.append((f"{name} 天面の土台", [("天面の土台", lv, lt, 0.0, 0.0)]))
    for lv, lt in by.get("divider", []):
        plates.append((f"{name} 段の仕切り板", [("段の仕切り板", lv, lt, 0.0, 0.0)]))
    for title, objs in plates:
        for _, vv, _, x, y in objs:
            lo, hi = vv.min(0) + [x, y, 0], vv.max(0) + [x, y, 0]
            assert lo[0] >= -BED / 2 + 2 and hi[0] <= BED / 2 - 2 and lo[1] >= -BED / 2 + 2 and hi[1] <= BED / 2 - 2, title
    return plates


def columns(n):
    v = math.sqrt(n)
    r = round(v)
    return int(r + 1 if v > r else r)


def mesh_xml(oid, vv, tt):
    vs = "".join(f'<vertex x="{a:.5f}" y="{b:.5f}" z="{c:.5f}"/>' for a, b, c in vv)
    ts = "".join(f'<triangle v1="{a}" v2="{b}" v3="{c}"/>' for a, b, c in tt)
    return (f'<?xml version="1.0" encoding="UTF-8"?>\n<model unit="millimeter" xml:lang="en-US" '
            f'xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02" '
            f'xmlns:p="http://schemas.microsoft.com/3dmanufacturing/production/2015/06" requiredextensions="p">'
            f'<resources><object id="{oid}" p:UUID="{uuid.uuid4()}" type="model"><mesh><vertices>{vs}</vertices>'
            f'<triangles>{ts}</triangles></mesh></object></resources><build/></model>')


def write(path, plates, settings):
    cols = columns(len(plates))
    objs, items, cfg_objs, cfg_plates = [], [], [], []
    files = {}
    n = 0
    for pi, (title, ps) in enumerate(plates):
        ox = (pi % cols) * BED * GAP
        oy = -(pi // cols) * BED * GAP
        inst = []
        for label, vv, tt, x, y in ps:
            n += 1
            sub, main = n, 1000 + n
            files[f"3D/Objects/object_{sub}.model"] = mesh_xml(sub, vv, tt)
            objs.append(f'<object id="{main}" p:UUID="{uuid.uuid4()}" type="model"><components>'
                        f'<component p:path="/3D/Objects/object_{sub}.model" objectid="{sub}" '
                        f'p:UUID="{uuid.uuid4()}" transform="1 0 0 0 1 0 0 0 1 0 0 0"/></components></object>')
            tx, ty = ox + BED / 2 + x, oy + BED / 2 + y
            items.append(f'<item objectid="{main}" p:UUID="{uuid.uuid4()}" transform="1 0 0 0 1 0 0 0 1 {tx:.4f} {ty:.4f} 0" '
                         f'printable="1"/>')
            cfg_objs.append(f'  <object id="{main}">\n    <metadata key="name" value="{label}"/>\n'
                            f'    <metadata key="extruder" value="1"/>\n    <part id="{sub}" subtype="normal_part">\n'
                            f'      <metadata key="name" value="{label}"/>\n'
                            f'      <metadata key="matrix" value="1 0 0 0 0 1 0 0 0 0 1 0 0 0 0 1"/>\n    </part>\n  </object>')
            inst.append(f'    <model_instance>\n      <metadata key="object_id" value="{main}"/>\n'
                        f'      <metadata key="instance_id" value="0"/>\n      <metadata key="identify_id" value="{100 + n}"/>\n'
                        f'    </model_instance>')
        cfg_plates.append(f'  <plate>\n    <metadata key="plater_id" value="{pi + 1}"/>\n'
                          f'    <metadata key="plater_name" value="{title}"/>\n    <metadata key="locked" value="false"/>\n'
                          + "\n".join(inst) + '\n  </plate>')
    main = ('<?xml version="1.0" encoding="UTF-8"?>\n<model unit="millimeter" xml:lang="en-US" '
            'xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02" '
            'xmlns:BambuStudio="http://schemas.bambulab.com/package/2021" '
            'xmlns:p="http://schemas.microsoft.com/3dmanufacturing/production/2015/06" requiredextensions="p">\n'
            ' <metadata name="Application">BambuStudio-02.09.01.74</metadata>\n'
            ' <metadata name="BambuStudio:3mfVersion">1</metadata>\n'
            f' <resources>\n{"".join(objs)}\n </resources>\n <build p:UUID="{uuid.uuid4()}">\n{"".join(items)}\n </build>\n</model>')
    cfg = '<?xml version="1.0" encoding="UTF-8"?>\n<config>\n' + "\n".join(cfg_objs) + "\n" + "\n".join(cfg_plates) + "\n</config>\n"
    rels = ('<?xml version="1.0" encoding="UTF-8"?>\n<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            + "".join(f'<Relationship Target="/{p}" Id="rel-{i + 1}" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/>'
                      for i, p in enumerate(files)) + "</Relationships>")
    root_rels = ('<?xml version="1.0" encoding="UTF-8"?>\n<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                 '<Relationship Target="/3D/3dmodel.model" Id="rel-1" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/>'
                 '</Relationships>')
    types = ('<?xml version="1.0" encoding="UTF-8"?>\n<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
             '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
             '<Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/>'
             '<Default Extension="png" ContentType="image/png"/><Default Extension="config" ContentType="text/xml"/></Types>')
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", types)
        z.writestr("_rels/.rels", root_rels)
        z.writestr("3D/3dmodel.model", main)
        z.writestr("3D/_rels/3dmodel.model.rels", rels)
        for p, s in files.items():
            z.writestr(p, s)
        z.writestr("Metadata/model_settings.config", cfg)
        z.writestr("Metadata/project_settings.config", settings)


def main():
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "workshop/build/gridfinity"
    out.mkdir(parents=True, exist_ok=True)
    for key, src in SOURCES.items():
        v, t, settings = load(src)
        name = {"upper": "上の枠", "lower": "下の枠"}[key]
        plates = plates_for(split(v, t), name)
        dst = out / f"{src.stem}_板に並べた.3mf"
        write(dst, plates, settings)
        print(dst, [title for title, _ in plates])


if __name__ == "__main__":
    main()
