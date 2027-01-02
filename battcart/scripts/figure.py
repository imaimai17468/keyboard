"""CAD を切った断面図を 1 枚の HTML にする。usage: figure.py OUT.html"""
import sys

from build123d import *
import cart as C

COL = {"bay": "#8a939c", "cart": "#3b82c4", "cell": "#e3c65b", "plus": "#d9541e", "minus": "#d9541e", "spring": "#d9541e", "leaf": "#d9541e", "boost": "#3f9a63"}
CZ = C.Z0 + C.CELLZ
B = {"bay": C.bay(), "cell": C.cell(), "cart": C.placed(C.cart()), "plus": C.plus(), "minus": C.minus(), "leaf": C.leaf(), "boost": C.boost(), "spring": C.spring()}


def cut(s, plane, uv, clip=None):
    """平面で切った面を SVG の path にする"""
    r = s & (plane * Rectangle(300, 300))
    if clip and r:
        r = r & clip
    d = ""
    for f in (r.faces() if r else []):
        for w in [f.outer_wire(), *f.inner_wires()]:
            p = []
            for e in w.order_edges():
                n = 1 if e.geom_type == GeomType.LINE else 72
                q = [e @ (i / n) for i in range(n + 1)]
                if p and (q[-1] - p[-1]).length < (q[0] - p[-1]).length:
                    q.reverse()
                p += q
            d += "M" + "L".join("%.2f %.2f" % uv(v) for v in p) + "Z"
    return d


def layer(name, d):
    return f'<path d="{d}" fill="{COL[name]}" fill-rule="evenodd"/>' if d else ""


def dim(x0, y0, x1, y1, t, side=1):
    """寸法線。文字は線の外側"""
    L = f'<path class="d" d="M{x0} {y0}L{x1} {y1}"/>'
    if y0 == y1:
        L += f'<path class="d" d="M{x0} {y0-.8}v1.6M{x1} {y1-.8}v1.6"/><text x="{(x0+x1)/2}" y="{y0+(-0.8 if side<0 else 2.8)}" text-anchor="middle">{t}</text>'
    else:
        L += f'<path class="d" d="M{x0-.8} {y0}h1.6M{x1-.8} {y1}h1.6"/><text x="{x0+1.2*side}" y="{(y0+y1)/2+.8}" text-anchor="{"start" if side>0 else "end"}">{t}</text>'
    return L


def note(x, y, tx, ty, t, a="middle"):
    return f'<path class="n" d="M{x} {y}L{tx} {ty}"/><circle cx="{x}" cy="{y}" r=".45" class="p"/><text x="{tx}" y="{ty + (-.7 if ty < y else 2.3)}" text-anchor="{a}">{t}</text>'


def svg(x, y, w, h, body, label):
    return f'<svg viewBox="{x} {y} {w} {h}" role="img" aria-label="{label}">{body}</svg>'


L, W0, W1, H = C.LEN, C.HW + C.GAP + C.WALL_L, C.HW + C.GAP + C.WALL_C, C.Z0 + C.CF + C.CELL_D
M = C.LEN - C.GRIP   # 使う人から見た向き（差し込み口が右、奥の縁が上）
# 1 横から
uv = lambda v: (M - v.X, -v.Z)
s = "".join(layer(n, cut(p, Plane.XZ, uv)) for n, p in B.items())
s += dim(-C.GRIP, 3.2, L, 3.2, f"全長 {L + C.GRIP:.0f}") + dim(L + 2, 0, L + 2, -H, f"{H:.1f}")
s += note(M - 29, -10, M - 29, -21.5, "単3電池") + note(M - -4, -13, M - -4, -21.5, "つまみ") + note(M - 2.6, -10.2, M - 11, -21.5, "＋の端子")
s += note(M - 56, -10.5, M - 52, -21.5, "−のばね") + note(M - 66, -3.5, M - 69, -21.5, "昇圧") + note(M - 20, -2.5, M - 20, 9, "箱の底 1.2") + note(M - 44, -.8, M - 44, 9, "ケースの底 1.6")
A = svg(-11, -25, L + 21, 37, s, "横から見た断面")
# 2 上から（手前の爪は下の高さ、ほかは電池の中心の高さ）
uv = lambda v: (M - v.X, v.Y)
lo, hi = C.Z0 + 2, CZ
c1, c2 = C.box(-50, 200, -50, -5.7, -50, 50), C.box(-50, 200, -5.7, 50, -50, 50)
s = "".join(layer(n, cut(p, Plane.XY.offset(lo), uv, c1) + cut(p, Plane.XY.offset(hi), uv, c2)) for n, p in B.items())
s += dim(M - C.ARM_ROOT, -13.2, M - C.HOOK_X, -13.2, f"たわむ腕 {C.ARM_ROOT - C.HOOK_X:.0f}", -1) + dim(L + 2, W1, L + 2, -W0, f"{W0 + W1:.1f}")
s += note(M - 4, -9.9, M - 7, -18.5, "爪（掛かり 1.0）") + note(M - -5, -10, M - -6, -16.5, "押す") + note(M - 10, 10, M - 16, 14.5, "＋を受ける板ばね") + note(M - 50, 8.3, M - 50, 14.5, "箱の壁 1.6") + note(M - 66, 7.5, M - 69, 14.5, "昇圧の部屋") + note(M - 35, -10.2, M - 42, -16.5, "ケースの壁 1.6") + note(M - 58, -7.6, M - 62, -16.5, "奥の止め")
Bv = svg(-11, -22, L + 21, 40, s, "上から見た断面")


# 3 輪切り
def ring(x, extra):
    uv = lambda v: (v.Y, -v.Z)
    return svg(-22, -24, 44, 30, "".join(layer(n, cut(p, Plane.YZ.offset(x), uv)) for n, p in B.items()) + extra, "輪切り")


r1 = ring(13, dim(-W0, 2, W1, 2, f"{W0 + W1:.1f}") + note(-8, -4, -12.5, -18.5, "腕"))
r2 = ring(40, dim(-W0, 2, W1, 2, f"{W0 + W1:.1f}") + note(9, -14.3, 11, -19, "浮き止め"))
HTML = f"""<!DOCTYPE html><html lang="ja"><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>電池カートリッジの断面</title>
<style>body{{margin:0;background:var(--background,#fff);color:var(--foreground,#171717);font:14px/1.6 var(--font-sans,system-ui)}}
svg{{display:block;width:100%}}path{{stroke:var(--background,#fff);stroke-width:.12}}path.d,path.n{{fill:none;stroke:var(--foreground,#171717);stroke-width:.18}}path.n{{opacity:.6}}.p{{fill:var(--foreground,#171717)}}
text{{font-size:2.3px;fill:var(--foreground,#171717);font-variant-numeric:tabular-nums}}h3{{font-size:15px;margin:20px 0 4px}}h3:first-of-type{{margin-top:0}}
.r{{display:grid;grid-template-columns:repeat(auto-fit,minmax(240px,1fr));gap:16px}}.k{{display:flex;flex-wrap:wrap;gap:4px 16px;margin-top:12px}}.k i{{display:inline-block;width:12px;height:12px;border-radius:2px;margin-right:6px}}@media(max-width:520px){{.s{{overflow-x:auto}}.s svg{{width:620px}}}}</style>
<h3>横から（右が差し込み口）</h3><div class="s">{A}</div><h3>上から（上が奥の縁、下がキー側）</h3><div class="s">{Bv}</div>
<div class="r"><div><h3>輪切り：爪の腕がある所</h3>{r1}</div><div><h3>輪切り：中ほど</h3>{r2}</div></div>
<div class="k">{"".join(f'<span><i style="background:{COL[a]}"></i>{b}</span>' for a, b in (("bay", "ケース側"), ("cart", "抜き差しする箱"), ("cell", "電池"), ("plus", "端子"), ("boost", "昇圧モジュール")))}</div><p style="margin:8px 0 0">単位は mm</p></html>"""
open(sys.argv[1], "w").write(HTML)
