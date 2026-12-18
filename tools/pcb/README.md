# 基板の検査の道具

ほかのリポジトリ（ロボットの基板）で作った道具を写したもの。使い方は各ファイルの先頭にある。

| ファイル | 何を見るか | 動かし方 |
|---|---|---|
| `silk_overlap.py` | シルクの文字とほかの文字・線・パッドの重なり、部品の枠どうしの重なり | `tools/pcb/kicad_python.sh tools/pcb/silk_overlap.py <基板.kicad_pcb>` |
| `current_check.py` | 区間ごとの電流で、線とビアの温度上昇（IPC-2221） | `tools/pcb/kicad_python.sh tools/pcb/current_check.py <基板.kicad_pcb> <currents.json>` |
| `kicad_happy.py` | kicad-happy（MIT）の基板の検査を決めたコミットで流す | `.venv/bin/python tools/pcb/kicad_happy.py <基板.kicad_pcb>` |
| `jlc_stock.py` | LCSC 番号ごとに Basic か Extended か、JLC の在庫 | `.venv/bin/python tools/pcb/jlc_stock.py <LCSC 番号> ... [--need 枚数]` |
| `kicad_python.sh` | KiCad 同梱の Python（pcbnew 入り）で動かす | — |
