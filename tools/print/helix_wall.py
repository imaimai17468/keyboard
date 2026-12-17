"""Bambu Studio の G-code の外の面の外壁を、少しずつ上がり続ける螺旋の線に書き換える。どの部品にも使う道具。

スライサーは外壁を層ごとに水平な輪で刷るので、外の面に層の段と継ぎ目が出る。ここでは各層の外の面の輪を
`turns` 周の螺旋にし、ノズルを前の層の高さからこの層の高さまで連続して上げる。毎層同じ所（スライサーの継ぎ目）
から始めるので、前の層の螺旋の終わりと次の層の螺旋の始まりの高さがつながり、全体が 1 本の螺旋になる
（線を出すのは層ごとに切れるが、Z の段はできない）。1 周で上がる高さ（線の高さ）は層の高さ ÷ turns。

前提:
- 外壁を先に刷る順（wall_sequence = outer wall/inner wall）でスライスしてある。中の壁を先に刷ると、
  螺旋の低い所を回るノズルが、同じ層の高さまで刷ってある中の壁に当たる
- E は相対値（M83）、XY と Z は絶対値（G90）
- 外の面の輪は各層で切れ目のない 1 本（Classic の壁）。輪の向きと始まりの位置は層ごとにほぼ同じ（継ぎ目を Back など
  に固定する）

材料を出す量は、ノズルの下に実際にある厚み（線の高さ）から、スライサーの 1 mm あたりの量を線の断面積の比で直して出す。
最初の螺旋の層は平らな最初の層の上なので、1 周目の線の高さは 0 から上がる。最後の層の上では高さを保ったまま 1 周回り、
上の端を平らにする。

  python3 tools/print/helix_wall.py <入力 .gcode> <出力 .gcode> [turns]
  （.gcode.3mf に包むときは rewrite() と repack() を使う）
"""
import math
import re
import sys

import numpy as np

GRID = 720           # 輪の上の位置（始まりからの長さの割合）を分ける数。下にある厚みをこの数の点で覚える
STEP = 0.3           # 螺旋の線の点の間隔（mm）


def _area(h, w):
    """スライサー（Slic3r 系）の線の断面積。幅 w、高さ h の、両端が半円の形。"""
    return (w - h) * h + math.pi * (h / 2) ** 2


def _num(line, key):
    m = re.search(rf"(?:^|\s){key}(-?[\d.]+)", line.split(";")[0])
    return float(m.group(1)) if m else None


def _scan(lines, state):
    """1 層の行を読み、外壁の連続した押し出し（線を出す G1 が続く所）の一覧を返す。state は層をまたいで持つ位置と線の種類。"""
    runs, cur = [], None
    for i, line in enumerate(lines):
        if line.startswith("; FEATURE:"):
            state["feat"] = line.split(":", 1)[1].strip()
            if cur is not None:
                runs.append(cur)
                cur = None
        code = line.split(";")[0].strip()
        if not code.startswith(("G0", "G1", "G2", "G3")):
            continue    # M204 などは線を切らない（書き換えるときは螺旋の行に置き換わる）
        x, y, z, e, f = (_num(code, k) for k in "XYZEF")
        if f is not None:
            state["f"] = f
        nx = x if x is not None else state["x"]
        ny = y if y is not None else state["y"]
        moves = x is not None or y is not None
        if code.startswith("G1") and state["feat"] == "Outer wall" and moves and e is not None and e > 0:
            if cur is None:
                cur = {"first": i, "pts": [(state["x"], state["y"])], "e": 0.0, "len": 0.0, "f": state["f"]}
            cur["pts"].append((nx, ny))
            cur["e"] += e
            cur["len"] += math.hypot(nx - state["x"], ny - state["y"])
            cur["last"] = i
        elif cur is not None and (moves or e is not None or z is not None):
            runs.append(cur)
            cur = None
        state["x"], state["y"] = nx, ny
        if z is not None:
            state["z"] = z
    if cur is not None:
        runs.append(cur)
    return runs


def _shoelace(p):
    return 0.5 * float(np.sum(p[:-1, 0] * p[1:, 1] - p[1:, 0] * p[:-1, 1]))


def _loop(pts):
    """押し出しの点の列を、始まりの点で閉じた輪にし、始まりからの長さの割合で点を引けるようにする。"""
    p = np.array(pts, dtype=float)
    if np.hypot(*(p[-1] - p[0])) > 1e-6:
        p = np.vstack([p, p[:1]])
    s = np.concatenate([[0.0], np.cumsum(np.hypot(*np.diff(p, axis=0).T))])
    return p, s / s[-1], s[-1]


def _at(loop, frac):
    p, s, _ = loop
    return np.c_[np.interp(frac, s, p[:, 0]), np.interp(frac, s, p[:, 1])]


def _start_at(pts, direction):
    """輪の始まりを、direction（xy）の向きにいちばん出た点に移す（向きと点の並びは変えない）。"""
    p, s, total = _loop(pts)
    fr = np.linspace(0.0, 1.0, max(int(total / 0.05), 200), endpoint=False)
    q = _at((p, s, total), fr)
    f0 = fr[int(np.argmax(q @ np.asarray(direction, dtype=float)))]
    start = tuple(_at((p, s, total), np.array([f0]))[0])
    after = [tuple(v) for v, sv in zip(p[:-1], s[:-1]) if sv > f0]
    before = [tuple(v) for v, sv in zip(p[:-1], s[:-1]) if sv < f0]
    return [start] + after + before


def rewrite(text, turns=2, region=None, start_dir=None, jump=None, skipped=None):
    """region(x, y): 外の面の輪を探す範囲（輪の始まりの点で判定する）。同じ板に別の部品（レベリングのための四角など）が
    あり、ある層でその輪のほうが大きいときに渡す。

    start_dir（xy の向き）: 各層の螺旋の始まりを、スライサーの継ぎ目ではなく、輪のうちこの向きにいちばん出た点にする。
    継ぎ目が層ごとに動いて平らな面を横切ると、その跡が斜めの線になる。角の向きを渡すと、継ぎ目が角に沿う。
    始まりへは、ノズルをこの層の高さ + z_hop まで上げて動き、始まりで下ろしてから、スライサーが自分の継ぎ目で押し戻して
    いた材料（G1 E.. だけの行）を押し出す。上げずに動くと、前の層の上面との隙間が層の高さしかなく、材料を出せる状態の
    ノズルが前の層の外壁の上を数 mm なぞる（そう書いた版で、2 個のうち 1 個が途中で崩れた）。

    jump（mm）: 前の層の輪と、周の長さの割合が同じ点どうしの距離の最大がこれを超える層（空洞の断面が変わって輪が切れたり
    別の輪に替わったりした層）、向きが逆の層、始まりが 1 mm 以上動いた層は、螺旋にせずスライサーの外壁のまま残し、
    次の層から螺旋をやり直す。螺旋は二つの輪を同じ割合の点どうしで混ぜるので、形が急に変わると道が外の面から外れ、
    その層の跡が線になる。None のときは、向きと始まりで止める（前からの動き）。残した層の高さは skipped（リスト）に足す。"""
    head, *layers = text.split("; CHANGE_LAYER")
    w = float(re.search(r"^; outer_wall_line_width = ([\d.]+)", text, re.M).group(1))
    m = re.search(r"^; z_hop = ([\d.]+)", text, re.M)
    hop = float(m.group(1)) if m and float(m.group(1)) > 0 else 0.4
    m = re.search(r"^; travel_speed = ([\d.]+)", text, re.M)
    f_travel = float(m.group(1)) * 60 if m else 12000.0
    state = {"x": 0.0, "y": 0.0, "z": 0.0, "f": 0.0, "feat": None}
    _scan(head.splitlines(), state)
    found = []
    for lay in layers:
        lines = lay.split("\n")
        z = float(re.search(r"^; Z_HEIGHT: ([\d.]+)", lay, re.M).group(1))
        runs = _scan(lines, state)
        if region is not None:
            runs = [r for r in runs if region(*r["pts"][0])]
        if not runs:
            found.append(None)
            continue
        best = max(runs, key=lambda r: abs(_shoelace(np.array(r["pts"] + r["pts"][:1]))))
        found.append({"z": z, "lines": lines, "run": best})
    idx = [i for i, f in enumerate(found) if f is not None]
    if len(idx) < 3:
        raise SystemExit("外の面の外壁が見つからない")
    frac = (np.arange(GRID) + 0.5) / GRID
    first = found[idx[0]]
    top = np.full(GRID, first["z"])          # 外の面の位置ごとの、いま刷ってある高さ
    pts_of = (lambda r: _start_at(r["pts"], start_dir)) if start_dir is not None else (lambda r: r["pts"])
    prev = _loop(pts_of(first["run"]))
    zprev = first["z"]
    sign = np.sign(_shoelace(prev[0]))
    out = [head] + ["; CHANGE_LAYER" + layers[0]] if idx[0] == 0 else None
    if out is None:
        raise SystemExit("最初の層に外の面の外壁が無い")
    report = []
    for k, i in enumerate(idx[1:]):
        cur_f = found[i]
        run = cur_f["run"]
        z0, z1 = zprev, cur_f["z"]
        h_layer = z1 - z0
        loop = _loop(pts_of(run))
        why = None
        if np.sign(_shoelace(loop[0])) != sign:
            why = f"z {z1}: 外の面の輪の向きが前の層と逆"
        elif np.hypot(*(loop[0][0] - prev[0][0])) > 1.0:
            why = f"z {z1}: 外の面の輪の始まりが前の層から 1 mm 以上ずれた（継ぎ目を固定する）"
        elif jump is not None:
            fr = np.linspace(0.0, 1.0, 400, endpoint=False)
            d = float(np.max(np.hypot(*(_at(prev, fr) - _at(loop, fr)).T)))
            if d > jump:
                why = f"z {z1}: 外の面の輪が前の層から {d:.1f} mm 変わった"
        if why is not None:
            if jump is None:
                raise SystemExit(why)
            if skipped is not None:
                skipped.append(z1)
            sign = np.sign(_shoelace(loop[0]))
            top = np.full(GRID, z1)          # この層はスライサーの外壁のまま、平らに z1 まで刷られる
            prev, zprev = loop, z1
            continue
        e_mm = run["e"] / run["len"] / _area(h_layer, w)   # 断面積 1 mm² あたりの 1 mm あたりの E
        last = i == idx[-1]
        n = max(int(loop[2] / STEP), 60)
        g = []
        x0, y0 = _at(prev, np.array([0.0]))[0]
        lines = cur_f["lines"]
        a, b_ = run["first"], run["last"]
        drop = None
        if start_dir is not None:
            # スライサーの継ぎ目への移動のあとの、材料を押し出すだけの行を探す（その前の XY の移動まで遡る）
            for j in range(a - 1, -1, -1):
                code = lines[j].split(";")[0].strip()
                if not code.startswith(("G0", "G1")):
                    continue
                if _num(code, "X") is not None or _num(code, "Y") is not None:
                    break
                ev = _num(code, "E")
                if ev is not None and ev > 0 and _num(code, "Z") is None:
                    drop = j
                    break
            g.append(f"G1 Z{z1 + hop:.3f} F{f_travel:.0f}")
            g.append(f"G1 X{x0:.3f} Y{y0:.3f} ; helix start (travel lifted)")
            g.append(f"G1 Z{z0:.3f}")
            if drop is not None:
                fe = _num(lines[drop], "F")
                g.append(f"G1 E{_num(lines[drop], 'E'):.5f}" + (f" F{fe:.0f}" if fe else ""))
        else:
            g.append(f"G1 X{x0:.3f} Y{y0:.3f} Z{z0:.3f} ; helix start")
        g.append(f"G1 F{run['f']:.0f}")
        hb_all = []
        rounds = turns + (1 if last else 0)
        px, py, pz = x0, y0, z0
        for t in range(rounds):
            fr = np.arange(1, n + 1) / n
            wgt = np.minimum((t + fr) / turns, 1.0)
            xy = (1 - wgt)[:, None] * _at(prev, fr) + wgt[:, None] * _at(loop, fr)
            zz = np.minimum(z0 + h_layer * (t + fr) / turns, z1)
            for j in range(n):
                fm = (fr[j] - 0.5 / n)
                b = min(int(fm * GRID), GRID - 1)
                zm = (pz + zz[j]) / 2
                hb = max(zm - top[b], 0.0)
                seg = math.hypot(xy[j, 0] - px, xy[j, 1] - py)
                e = e_mm * _area(min(hb, w), w) * seg if hb > 1e-4 else 0.0
                g.append(f"G1 X{xy[j, 0]:.3f} Y{xy[j, 1]:.3f} Z{zz[j]:.3f} E{e:.5f}")
                hb_all.append(hb)
                px, py, pz = xy[j, 0], xy[j, 1], zz[j]
            # この周で刷った所の高さを覚える
            lo = (np.arange(GRID) + 0.5) / GRID
            top = np.maximum(top, np.minimum(z0 + h_layer * (t + lo) / turns, z1))
        keep = [ln for ln in lines[a:b_ + 1] if not ln.split(";")[0].strip().startswith(("G0", "G1", "G2", "G3"))]
        before = [ln for j, ln in enumerate(lines[:a]) if j != drop]
        lines = before + keep + g + lines[b_ + 1:]   # 線の途中のタイムラプスの撮影や進み具合の行は、螺旋の前に残す
        cur_f["lines"] = lines
        report.append((z1, min(hb_all[n:] or hb_all), max(hb_all)))
        prev = loop
        zprev = z1
    for i, f in enumerate(found):
        if i == idx[0]:
            continue
        out.append("; CHANGE_LAYER" + ("\n".join(f["lines"]) if f is not None else layers[i]))
    return "".join(out), report


def repack(src, dst, gcode):
    """Bambu Studio が書いた .gcode.3mf の G-code を差し替え、md5 も書き直して dst に書く。ほかの中身はそのまま写す。"""
    import hashlib
    import zipfile

    data = gcode.encode()
    with zipfile.ZipFile(src) as zi, zipfile.ZipFile(dst, "w", zipfile.ZIP_DEFLATED) as zo:
        names = [n for n in zi.namelist() if n.endswith(".gcode")]
        if len(names) != 1:
            raise SystemExit(f"{src}: G-code が 1 つではない: {names}")
        for item in zi.infolist():
            if item.filename == names[0]:
                zo.writestr(item, data)
            elif item.filename == names[0] + ".md5":
                zo.writestr(item, hashlib.md5(data).hexdigest().upper())
            else:
                zo.writestr(item, zi.read(item.filename))


def main():
    src, dst = sys.argv[1], sys.argv[2]
    turns = int(sys.argv[3]) if len(sys.argv) > 3 else 2
    text, rep = rewrite(open(src).read(), turns)
    open(dst, "w").write(text)
    hs = [r[2] for r in rep]
    print(f"{len(rep)} 層を螺旋にした。線の高さの最大 {max(hs):.3f} mm")


if __name__ == "__main__":
    main()
