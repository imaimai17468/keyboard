#!/usr/bin/env python3
"""kicad-happy（MIT、https://github.com/aklofas/kicad-happy）の基板の検査を、決めたコミットで動かし、error と warning を並べる。

usage: .venv/bin/python tools/pcb/kicad_happy.py <基板.kicad_pcb> [--json 出力.json] [--all]

- 初回は kicad-happy を ~/.cache/kicad-happy/<コミット> へ git clone する（スクリプトは Python 3.10 以上だけで動き、KiCad は要らない）
- analyze_pcb.py --full を流し、findings の error と warning を規則ごとにまとめて表にする。--all で info も出す
- error が 1 つでもあれば終了コード 1。指摘は機械の推定なので、直すか、誤検出の理由をプロジェクトの spec.md に書く
- 拾うのは、パッドの下のサーマルビアの数、パッドの中の開いたビア、基板の縁からはみ出した部品の枠、縁に近すぎる部品など。
  線の温度上昇（current_check.py）とシルクの重なり（silk_overlap.py）は、こちらの道具のほうが細かいので、そちらで見る
"""
import argparse
import collections
import json
import pathlib
import subprocess
import sys
import tempfile

REPO = "https://github.com/aklofas/kicad-happy"
COMMIT = "6b9767e19979cdef91631573753b1547efdbeab9"  # 2026-11-15
CACHE = pathlib.Path.home() / ".cache" / "kicad-happy" / COMMIT


def fetch() -> pathlib.Path:
    if not (CACHE / "skills").exists():
        CACHE.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(["git", "clone", "-q", REPO, str(CACHE)], check=True)
        subprocess.run(["git", "-C", str(CACHE), "checkout", "-q", COMMIT], check=True)
    return CACHE / "skills" / "kicad" / "scripts"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("pcb")
    ap.add_argument("--json")
    ap.add_argument("--all", action="store_true")
    a = ap.parse_args()
    scripts = fetch()
    pcb = pathlib.Path(a.pcb).resolve()
    with tempfile.TemporaryDirectory(prefix="kicad_happy_") as tmp:
        out = pathlib.Path(a.json).resolve() if a.json else pathlib.Path(tmp) / "pcb.json"
        # cwd を一時フォルダにして、kicad-happy が書く補助のファイルをリポジトリに残さない
        r = subprocess.run([sys.executable, "-I", str(scripts / "analyze_pcb.py"), str(pcb), "--full", "--output", str(out)],
                           cwd=tmp, capture_output=True, text=True)
        if r.returncode:
            sys.stderr.write(r.stdout + r.stderr)
            return 2
        d = json.loads(out.read_text())
    keep = {"error", "warning"} | ({"info"} if a.all else set())
    groups = collections.defaultdict(list)
    for f in d.get("findings", []):
        if f.get("severity") in keep:
            groups[(f["severity"], f.get("rule_id", "?"))].append(f)
    order = {"error": 0, "warning": 1, "info": 2}
    for (sev, rule), fs in sorted(groups.items(), key=lambda kv: (order[kv[0][0]], kv[0][1])):
        print(f"{sev:7s} {rule:7s} {len(fs):3d} 件")
        seen = set()
        for f in fs:
            s = f.get("summary") or f.get("title") or ""
            if s in seen:
                continue
            seen.add(s)
            print(f"    {s}")
            if len(seen) >= 6:
                print("    ...")
                break
    n_err = sum(len(v) for k, v in groups.items() if k[0] == "error")
    print(f"kicad-happy {COMMIT[:7]}: error {n_err}、warning {sum(len(v) for k, v in groups.items() if k[0] == 'warning')}")
    return 1 if n_err else 0


if __name__ == "__main__":
    sys.exit(main())
