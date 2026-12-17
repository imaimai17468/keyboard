"""Bambu Studio の CLI で 3MF をスライスし、板ごとの刷る時間・材料の重さ・警告を出す。どの機体・ガジェットにも使う道具。

  python3 tools/print/slice.py <3MF> [<3MF> ...]

出力は作業用の一時フォルダに書き、3MF は書き換えない。スライスに失敗したら（部品が重なる、板からはみ出すなど）
Bambu Studio の error_string を出して終了コード 1 にする。
"""
import json
import subprocess
import sys
import tempfile
from pathlib import Path

BAMBU = "/Applications/BambuStudio.app/Contents/MacOS/BambuStudio"


def slice_one(path):
    with tempfile.TemporaryDirectory() as out:
        subprocess.run([BAMBU, "--slice", "0", "--outputdir", out, str(path)], capture_output=True)
        res = Path(out) / "result.json"
        if not res.exists():
            return False, f"{path}: result.json が出なかった（Bambu Studio が動かなかった）"
        d = json.loads(res.read_text())
    plates = d.get("sliced_plates")
    if not plates:
        return False, f"{path}: スライスに失敗した: {d.get('error_string', '').strip()}"
    lines = []
    for p in plates:
        t = p["main_predication"]
        g = sum(f["total_used_g"] for f in p["filaments"])
        warn = p.get("warning_message") or d.get("warning_message") or "なし"
        lines.append(f"{path} 板 {p['id']}: {int(t // 3600)} 時間 {int(t % 3600 // 60)} 分、{g:.1f} g、警告 {warn}")
    return True, "\n".join(lines)


def main():
    ok = True
    for a in sys.argv[1:]:
        good, msg = slice_one(a)
        ok &= good
        print(msg)
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
