"""部品を並べた板を、Bambu Studio のプロジェクトの 3MF（プリンター・材料・刷り方の設定入り）にする。どの機体にも使う道具。

設定は p2s_project_settings.json（Bambu Lab P2S、0.4 mm ノズル、0.20mm Standard、テクスチャ PEI。Bambu Studio 2.9 が書いた
プロジェクトの設定）を元にし、材料の設定を、この Mac に入っている Bambu Studio のシステムの材料（inherits をたどって
平らにした値）で置き換える。開いてそのままスライスすれば、選んだ材料で刷れる（材料の種類が合わないと言われない）。

  write(path, [(名前, 形 build123d, (x, y) 板の上の置き場の中心 mm, {部品ごとの設定}), ...], filament="Generic PETG @BBL P2S",
        process={"reduce_crossing_wall": "1"})   # 刷り方の設定の上書き
"""
import json
import uuid
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
TEMPLATE = HERE / "p2s_project_settings.json"
SYSTEM = Path.home() / "Library/Application Support/BambuStudio/system/BBL/filament"
PRESETS = SYSTEM.parent
SKIP = {"name", "inherits", "from", "setting_id", "instantiation", "type", "compatible_printers", "compatible_printers_condition",
        "compatible_prints", "compatible_prints_condition", "description", "version", "filament_id"}


def filament_preset(name, folder=SYSTEM):
    """システムの材料の設定を、inherits をたどって平らにする（子が親を上書きする）。"""
    chain = []
    n = name
    while n:
        p = folder / f"{n}.json"
        if not p.exists():
            raise FileNotFoundError(f"Bambu Studio のシステムの設定が無い: {p}")
        d = json.loads(p.read_text())
        chain.append(d)
        n = d.get("inherits")
    out = {}
    for d in reversed(chain):
        out.update(d)
    out["filament_id"] = next((d["filament_id"] for d in chain if "filament_id" in d), "")
    return out


def _overlay(s, preset, length_key):
    """システムの設定（平らにしたもの）の値を、テンプレートにあるキーだけ、テンプレートの値の形に合わせて書く。"""
    n = len(s[length_key])
    for k, v in preset.items():
        if (k in SKIP and k != "filament_id") or k not in s or k.endswith("extruder_variant") or k == "extruder_variant_list":
            continue                       # 押し出しの種類の並びはテンプレートのままにする
        v = v if isinstance(s[k], list) == isinstance(v, list) else ([v] if isinstance(s[k], list) else v[0])
        if isinstance(v, list) and isinstance(s[k], list) and len(s[k]) == n > len(v) >= 1:
            v = v + [v[-1]] * (n - len(v))  # 押し出しの種類（Standard、High Flow など）ごとの値: 足りない分は最後の値で埋める
        s[k] = v


def project_settings(filament, colour, process=None, printer=None, print_preset=None):
    """process: 刷り方の設定の上書き（{キー: 値}。値の形はテンプレートに合わせて、リストのキーは押し出しの種類の数に並べる）。
    printer / print_preset: テンプレート（P2S、0.4 mm ノズル、0.20mm Standard）と違うプリンター（ノズル）と刷り方の
    システムの設定の名前（例 "Bambu Lab P2S 0.8 nozzle"、"0.24mm Balanced Quality @BBL P2S 0.8 nozzle"）。"""
    s = json.loads(TEMPLATE.read_text())
    if printer:
        _overlay(s, filament_preset(printer, PRESETS / "machine"), "printer_extruder_variant")
        s["printer_settings_id"] = printer
    if print_preset:
        pp = filament_preset(print_preset, PRESETS / "process")
        _overlay(s, pp, "print_extruder_variant")
        s["print_settings_id"] = print_preset
        s["print_compatible_printers"] = pp.get("compatible_printers", s["print_compatible_printers"])
    f = filament_preset(filament)
    variants = s["filament_extruder_variant"]
    _overlay(s, f, "filament_extruder_variant")
    s["filament_extruder_variant"] = variants
    s["filament_settings_id"] = [filament]
    s["filament_colour"] = [colour]
    s["filament_ids"] = [f["filament_id"]] if "filament_ids" in s else s.get("filament_ids")
    for k, v in (process or {}).items():
        if k not in s:
            raise KeyError(f"テンプレートに無い設定: {k}")
        s[k] = [v] * len(s[k]) if isinstance(s[k], list) else v
    # Bambu Studio の画面は、プロジェクトを開くとき刷り方と材料をシステムの設定から読み直し、ここに並べたキーの値だけを
    # プロジェクトから取る。空のままだと上書きした値（サポート、壁の数など）が消え、開いてスライスし直すと別の G-code に
    # なる（CLI はプロジェクトの値をそのまま使うので、CLI のスライスでは気づかない）。プリンターは上書きしないので空のまま
    s["different_settings_to_system"] = [
        ";".join(_diff(s, filament_preset(s["print_settings_id"], PRESETS / "process"))),
        ";".join(_diff(s, f)),
        "",
    ]
    return s


def _diff(s, preset):
    """プロジェクトの設定 s のうち、システムの設定（平らにしたもの）と値が違うキーの名前を並べる。"""
    def norm(v, n):
        v = [str(x) for x in v] if isinstance(v, list) else [str(v)]
        return v + [v[-1]] * (n - len(v)) if 1 <= len(v) < n else v
    out = []
    for k, v in preset.items():
        if (k in SKIP or k not in s or k.endswith(("extruder_variant", "_settings_id"))
                or k == "extruder_variant_list"):
            continue
        n = len(s[k]) if isinstance(s[k], list) else 1
        if norm(s[k], n) != norm(v, n):
            out.append(k)
    return sorted(out)


def _mesh(shape, tol=0.02):
    v, t = shape.tessellate(tol, 0.1)
    import numpy as np
    vv = np.array([[p.X, p.Y, p.Z] for p in v])
    return vv, t


def _object_xml(oid, vv, tt, paint=None):
    """paint: {属性の名前: 三角形ごとの値の列}。True の三角形に、その属性で三角形ごと塗った印（"4"）を付ける
    （例 {"paint_fuzzy_skin": ...} でファジースキンを塗る）。値が文字列ならその印を付ける（"paint_supports" では
    "4" がサポートを強制、"8" がサポートを付けない）。False / None / "" は塗らない。"""
    vs = "".join(f'<vertex x="{a:.5f}" y="{b:.5f}" z="{c:.5f}"/>' for a, b, c in vv)
    paint = paint or {}
    ts = "".join(f'<triangle v1="{a}" v2="{b}" v3="{c}"'
                 + "".join(f' {k}="{"4" if flags[i] is True else flags[i]}"' for k, flags in paint.items() if flags[i]) + "/>"
                 for i, (a, b, c) in enumerate(tt))
    return (f'<?xml version="1.0" encoding="UTF-8"?>\n<model unit="millimeter" xml:lang="en-US" '
            f'xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02" '
            f'xmlns:p="http://schemas.microsoft.com/3dmanufacturing/production/2015/06" requiredextensions="p">'
            f'<resources><object id="{oid}" p:UUID="{uuid.uuid4()}" type="model"><mesh><vertices>{vs}</vertices>'
            f'<triangles>{ts}</triangles></mesh></object></resources><build/></model>')


def write(path, items, filament="Generic PETG @BBL P2S", colour="#FFFFFF", plate_name="", process=None, printer=None, print_preset=None):
    """items: [(名前, 形, (x, y), {部品ごとの設定 例 {"brim_type": "outer_only"}})]。形は板に置く向き（底が z = 0）で、
    (x, y) は板（Bambu Studio の板の左下が原点）の上の、形の外接の箱の中心の置き場。
    部品ごとの設定に "_paint" を入れると、面ごとに塗る: {属性の名前: f(頂点, 三角形) → 三角形ごとの bool}。"""
    objs, build, cfg_objs, inst, files = [], [], [], [], {}
    for n, (name, shape, (x, y), opts) in enumerate(items, start=1):
        vv, tt = _mesh(shape)
        c = (vv.min(axis=0) + vv.max(axis=0)) / 2
        vv = vv - [c[0], c[1], vv[:, 2].min()]
        sub, main = n, 1000 + n
        opts = dict(opts or {})
        paint = {k: f(vv, tt) for k, f in opts.pop("_paint", {}).items()}
        files[f"3D/Objects/object_{sub}.model"] = _object_xml(sub, vv, tt, paint)
        objs.append(f'<object id="{main}" p:UUID="{uuid.uuid4()}" type="model"><components>'
                    f'<component p:path="/3D/Objects/object_{sub}.model" objectid="{sub}" '
                    f'p:UUID="{uuid.uuid4()}" transform="1 0 0 0 1 0 0 0 1 0 0 0"/></components></object>')
        build.append(f'<item objectid="{main}" p:UUID="{uuid.uuid4()}" transform="1 0 0 0 1 0 0 0 1 {x:.4f} {y:.4f} 0" printable="1"/>')
        meta = "".join(f'\n    <metadata key="{k}" value="{v}"/>' for k, v in (opts or {}).items())
        cfg_objs.append(f'  <object id="{main}">\n    <metadata key="name" value="{name}"/>\n    <metadata key="extruder" value="1"/>{meta}\n'
                        f'    <part id="{sub}" subtype="normal_part">\n      <metadata key="name" value="{name}"/>\n'
                        f'      <metadata key="matrix" value="1 0 0 0 0 1 0 0 0 0 1 0 0 0 0 1"/>\n    </part>\n  </object>')
        inst.append(f'    <model_instance>\n      <metadata key="object_id" value="{main}"/>\n'
                    f'      <metadata key="instance_id" value="0"/>\n      <metadata key="identify_id" value="{100 + n}"/>\n'
                    f'    </model_instance>')
    plate = (f'  <plate>\n    <metadata key="plater_id" value="1"/>\n    <metadata key="plater_name" value="{plate_name}"/>\n'
             f'    <metadata key="locked" value="false"/>\n' + "\n".join(inst) + '\n  </plate>')
    main = ('<?xml version="1.0" encoding="UTF-8"?>\n<model unit="millimeter" xml:lang="en-US" '
            'xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02" '
            'xmlns:BambuStudio="http://schemas.bambulab.com/package/2021" '
            'xmlns:p="http://schemas.microsoft.com/3dmanufacturing/production/2015/06" requiredextensions="p">\n'
            ' <metadata name="Application">BambuStudio-02.09.01.74</metadata>\n'
            ' <metadata name="BambuStudio:3mfVersion">1</metadata>\n'
            f' <resources>\n{"".join(objs)}\n </resources>\n <build p:UUID="{uuid.uuid4()}">\n{"".join(build)}\n </build>\n</model>')
    cfg = '<?xml version="1.0" encoding="UTF-8"?>\n<config>\n' + "\n".join(cfg_objs) + "\n" + plate + "\n</config>\n"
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
        z.writestr("Metadata/project_settings.config", json.dumps(project_settings(filament, colour, process, printer, print_preset), indent=4, ensure_ascii=False))
    return path
