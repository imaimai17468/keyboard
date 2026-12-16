# 超薄型 ULP 分割キーボード 第 2a 期（買い物・本番の基板・キーキャップ・ファーム）の実装計画

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 試作をせずに、本番の左右の基板・キーキャップ・ZMK の分割ファームを作る（使う人の判断、2026-11-29: ULP を手で付ける基板パターンは試した人が多い。キーキャップは単純な 3D 造形でよいが、折れやすいので注意する）。ケースと発注は第 2b 期にする。

**Architecture:** 第 1 期の `ulpsplit/data/parts.json`・`layout_params.json`・`build/layout/matrix.json` を元データにする。基板は左右とも同じ生成スクリプトから作り、右は鏡写し。ULP は pashutk の手で付ける用のパターン `Cherry_ULP_TH` を使う。キーキャップは単純な形（天面が平らな箱に、スイッチにかぶさる内側と裏の突起）を build123d で作り、折れやすい所（薄い壁、裏の突起の根元、角）を太くする。ファームは macjis の `scripts/gen_zmk.py` と同じく、matrix.json から生成する。

**Tech Stack:** KiCad（`scripts/kicad_python.sh` の pcbnew）、Freerouting（`scripts/route.py`）、build123d（`.venv`）、ZMK v0.3.0（GitHub Actions、`.github/workflows/zmk.yml`）、pytest。

**Spec:** `ulpsplit/docs/superpowers/specs/2026-11-29-ulp-split-design.md`、仕様書 `ulpsplit/docs/spec.md`

## Global Constraints

- スイッチは CHERRY MX ULP Tactile MX6C-T3NB。手で裏から半田付けする（`Cherry_ULP_TH`）。リフローはしない。試作の基板は作らない
- ダイオードは 1N4148W（LCSC C81598、Basic）を JLCPCB の PCBA で**基板の表**に載せる
- マイコンは XIAO nRF52840（Plus でない方）を基板の表に手で半田付けする。ピンは行 D0〜D3、列 D4〜D8、col2row（`ulpsplit/scripts/matrix.py`）
- キーの間隔 18 mm、キートップ 14.5 mm（`parts.json`）。基板の厚さ 0.8 mm
- キーキャップは単純な 3D 造形で、1 つの立体として書き出す（`skills/diy-keyboard/references/lessons.md` の 6）。**折れにくさを優先する**: 材料と最小の壁の厚さは JLC3DP の資料で確かめてから決める。薄い所・尖った角を作らない
- 持ち歩く形は rotated（片側を 90° 回して並べる）。合わせ目は打つときの奥の長い辺（spec.md §4）。XIAO と電池はキーの右の帯（21.0 × 80.3 mm）
- 注文、支払い、git の push は使う人がする（push は頼まれたときだけ）
- macjis のファイルは変えない（`firmware/build.yaml` にビルドの行を足すのは除く）
- 外から写した基板パターンには出典とライセンス（MIT、Pavel Glushkov）を書く

## Review Focus

1. **基板パターンの向きの取り違え**（スイッチの接点の側、位置決めの穴） → CHERRY の図面（`ulpsplit/build/ref/cherry/Schnittstelle_MX-ULP.pdf`）と pashutk の STEP で向きを確かめ、表の印刷に向きの印を入れる。1:1 で印刷して紙で確かめる（Task 2）
2. **ダイオードの向き**（col2row で、スイッチ → ダイオード → 行） → ネットの接続をテストで確かめる（`test_netlist_col2row`）
3. **右の基板の鏡写しで、XIAO を裏返しに付けることになる** → 右も XIAO を表に載せ、パッドの並びが合うことをテストで確かめる（`test_right_xiao_on_front`）
4. **キーキャップが折れやすい形・複数の立体になる** → 最小の壁の厚さと、1 つの立体であることをテストで確かめる（`test_keycap_min_wall`、`test_keycap_is_single_solid`）
5. **ファームの左右で行列の対応が食い違う、使えないピンを使う** → `test_transform_matches_matrix_json`、`test_overlay_uses_only_assigned_pins`

---

### Task 1: 買い物の一覧を作り、使う人に注文してもらう

**Files:**
- Create: `ulpsplit/docs/order-phase2a.md`

- [ ] **Step 1: 電池の候補を探す。** Amazon で、厚さ 3 mm 前後、**幅 21.0 mm 以下・長さ 58 mm 以下**（spec.md §4）、保護回路つきの 3.7 V LiPo を探す（例: 302030 型 = 3.0 × 20 × 30 mm）。型番・寸法・容量・値段・URL を 2〜3 個並べ、調べた日を付ける
- [ ] **Step 2: 一覧を書く。** 数・店・値段・届くまでの日数・理由を表にする
  - ULP Tactile MX6C-T3NB: 40 個（36 ＋ 予備 4）。Keeb Supply、10 個 €7.00 × 4。日本まで 10〜20 営業日
  - XIAO nRF52840: 2 個（＋ 予備 1 は任意）。秋月電子 117341、¥1,780
  - 電池: Step 1 の候補から 2 個（＋ 予備 1 は任意）
  - iPad mini 第 6 世代（中古）と保護フィルム
- [ ] **Step 3: 選んだ電池の寸法を `parts.json` に入れる。** 出典は商品ページ。届いたら測って直す
- [ ] **Step 4: 使う人に見せて、注文してもらう。** ULP が一番時間がかかるので先に頼む
- [ ] **Step 5: Commit**

```bash
git add ulpsplit/docs/order-phase2a.md ulpsplit/data/parts.json
git commit -m "ulpsplit: phase 2a shopping list and battery choice"
```

### Task 2: 左右の本番の基板を生成する

**Files:**
- Create: `ulpsplit/pcb/lib/ulp.pretty/Cherry_ULP_TH.kicad_mod`（`ulpsplit/build/ref/Cherry_MX_ULP/Cherry_ULP.pretty/` から写す）、`ulpsplit/pcb/lib/ulp.pretty/LICENSE`
- Create: `ulpsplit/scripts/netlist.py`（KiCad に依存しない部分。テストできる）
- Create: `ulpsplit/scripts/gen_pcb.py`（KiCad 同梱の Python で動かす）
- Create: `ulpsplit/scripts/build_pcb.sh`
- Create: `ulpsplit/tests/test_netlist.py`

**Interfaces:**
- Consumes: `matrix.json`（`left` / `right` の各キーに `x_mm`, `y_mm`, `rot_deg`, `matrix_row`, `matrix_col`）、`parts.json`（xiao、battery、pcb.t）、`outline.py` の `inner_area`
- Produces: `nets(keys: list[dict]) -> dict[str, list[tuple[str, str]]]`。ネット名 → (ref, パッド番号)。col2row: `COL{c}` = スイッチのパッド 1、`K{n}_D` = スイッチのパッド 2 とダイオードの陽極、`ROW{r}` = ダイオードの陰極。行と列は XIAO の端子（matrix.py の ROW_PINS・COL_PINS）につなぐ。電池は `BAT+` / `GND` の 2 つの大きめのパッドで、XIAO の裏の電池パッドへ配線する。パッド 3（スイッチの金属の枠）はどこにもつながない
- Produces: `xiao_placement(side: str, keys: list[dict], parts: dict) -> dict`。XIAO をキーの右の帯（右手側は鏡写しで左の帯）の奥に、USB-C を外側（合わせ目でない側の壁）に向けて置く。返り値は `{"x_mm", "y_mm", "rot_deg", "front": True}`。左右とも表に載せる
- Produces: `ulpsplit/pcb/left.kicad_pcb`、`right.kicad_pcb`、それぞれのガーバーの zip、JLCPCB の PCBA 用の BOM（C81598）と部品位置（CPL）。基板の外形は、ケースの内側の領域（壁とのすき間 0.4 mm）に収める
- ダイオードのパッド番号（1 = 陰極、2 = 陽極）は KiCad 標準の `Diode_SMD:D_SOD-123` で確かめて合わせる

- [ ] **Step 1: 失敗するテストを書く**

```python
def test_netlist_col2row():
    n = nets(LEFT)
    k0 = LEFT[0]  # 列 0・段 0
    assert ("SW1", "1") in n[f"COL{k0['matrix_col']}"]
    assert ("SW1", "2") in n["K1_D"] and ("D1", "2") in n["K1_D"]
    assert ("D1", "1") in n[f"ROW{k0['matrix_row']}"]
    assert not any(pad == "3" for pads in n.values() for _, pad in pads)

def test_every_switch_reaches_xiao():
    n = nets(LEFT)
    for r in range(4):
        assert any(ref == "U1" for ref, _ in n[f"ROW{r}"])
    for c in range(5):
        assert any(ref == "U1" for ref, _ in n[f"COL{c}"])

def test_right_xiao_on_front():
    p = xiao_placement("right", RIGHT, PARTS)
    assert p["front"] is True
```

- [ ] **Step 2: テストが失敗することを確かめる。** `.venv/bin/python -m pytest ulpsplit/tests/test_netlist.py -v` → ImportError
- [ ] **Step 3: `netlist.py` を書く**
- [ ] **Step 4: テストが通ることを確かめる。** 3 件 PASS
- [ ] **Step 5: `gen_pcb.py` と `build_pcb.sh` を書く。** macjis の `scripts/gen_pcb.py`（部品の置き方、外形）、`scripts/route.py`（自動配線）、`scripts/build_pcb.sh`（DRC、ガーバー、zip）に倣う。XIAO のフットプリントは KiCad の XIAO 用の物か macjis の `pcb/lib/keyboard.pretty` の物を、Plus でない方の端子（縁の 14 ピン）に合わせて使う
- [ ] **Step 6: 実行して DRC を確かめる。** `ulpsplit/scripts/build_pcb.sh` で、左右とも DRC のエラー 0・未配線 0
- [ ] **Step 7: 1:1 で印刷して確かめる（関門）。** 基板の表の図を 1:1 の PDF にして印刷する。XIAO（手元に無ければ寸法 21 × 17.8 mm）と、CHERRY の図面の寸法で、パッド・位置決めの穴・向きの印を確かめる。ULP の実物では確かめていないことを `ulpsplit/docs/spec.md` に書く
- [ ] **Step 8: Commit**

```bash
git add ulpsplit/pcb ulpsplit/scripts/netlist.py ulpsplit/scripts/gen_pcb.py ulpsplit/scripts/build_pcb.sh ulpsplit/tests/test_netlist.py
git commit -m "ulpsplit: left/right PCBs with hand-solder ULP footprint"
```

### Task 3: 折れにくい単純なキーキャップを作る

**Files:**
- Create: `ulpsplit/scripts/gen_keycap.py`
- Create: `ulpsplit/tests/test_keycap.py`

**Interfaces:**
- Consumes: `load_parts`（第 1 期）。`keycap.w`、`keycap.d`、`keycap.top_above_switch`、`keycap.homing_bump_h`
- Produces: `KEYCAP_MIN_WALL_MM`（Step 1 で決める値）と `make_keycap(outer_w: float, outer_d: float, homing: bool) -> build123d.Part`。天面が平らな箱で、裏にスイッチにかぶさる内側と、CHERRY のガイドラインどおりの突起（高さ 0.38 mm）を付ける。外の角と内側の角に丸みを付けて、尖った角を作らない。homing が True なら、天面に F・J の突起（4.0 × 1.0 × 高さ 0.5 mm）を足す
- Produces: `ulpsplit/build/keycaps/` に STEP を 2 つ（ふつう 34 個用、突起つき 2 個用）
- CLI: `.venv/bin/python ulpsplit/scripts/gen_keycap.py ulpsplit/data/parts.json ulpsplit/build/keycaps`

- [ ] **Step 1: 材料と形を調べて決める。** JLC3DP の材料（樹脂の各種、MJF のナイロン PA12 など）の、折れにくさ（伸び・衝撃）、最小の壁の厚さ、黒の有無、値段を調べる。ULP の 3D 造形キーキャップの自作例（mnhTTn は MJF のナイロン、btrfld_ulp は SLA）で、どこが折れたかを調べる。CHERRY の `ulp_cap.stp` と Schnittstelle の図面で、内側の寸法と突起の位置を確かめる。結果（材料、最小の壁、内側の寸法、外寸が 14.5 mm で足りるか）を `ulpsplit/docs/spec.md` に書く。**外寸 14.5 mm では壁が最小の厚さに届かないときは、外寸を広げる案（隙間が 3.5 mm より狭くなる）を使う人に見せて決めてもらう**
- [ ] **Step 2: 失敗するテストを書く**

```python
def test_keycap_outer_size_matches_parts():
    bb = make_keycap(14.5, 14.5, False).bounding_box()
    assert (bb.size.X, bb.size.Y) == pytest.approx((14.5, 14.5), abs=0.01)

def test_keycap_is_single_solid():
    assert len(make_keycap(14.5, 14.5, True).solids()) == 1

def test_keycap_min_wall():
    assert keycap_min_wall(make_keycap(14.5, 14.5, False)) >= KEYCAP_MIN_WALL_MM

def test_homing_bump_adds_material():
    assert make_keycap(14.5, 14.5, True).volume > make_keycap(14.5, 14.5, False).volume
```

（`keycap_min_wall(part) -> float` は、外形と内側の間の最も薄い所の厚さを、断面で測る関数として同じファイルに作る）

- [ ] **Step 3: テストが失敗することを確かめる。** `.venv/bin/python -m pytest ulpsplit/tests/test_keycap.py -v`
- [ ] **Step 4: `gen_keycap.py` を書く**
- [ ] **Step 5: テストが通ることを確かめる。** 4 件 PASS
- [ ] **Step 6: 書き出して、見積もりの手順を渡す（関門）。** 2 つの STEP を書き出し、JLC3DP の見積もりの画面に載せる手順（材料、数）を使う人に渡す。「Assembly detected」などの判定が出ないことを確かめてもらう。注文は使う人がする
- [ ] **Step 7: Commit**

```bash
git add ulpsplit/scripts/gen_keycap.py ulpsplit/tests/test_keycap.py ulpsplit/docs/spec.md
git commit -m "ulpsplit: simple sturdy ULP keycap"
```

### Task 4: ZMK の分割ファームの骨組みを作る

**Files:**
- Create: `ulpsplit/scripts/gen_zmk.py`
- Create: `ulpsplit/tests/test_gen_zmk.py`
- Create（生成物）: `firmware/boards/shields/ulpsplit/`（`Kconfig.shield`、`Kconfig.defconfig`、`ulpsplit.dtsi`、`ulpsplit_left.overlay`、`ulpsplit_right.overlay`、`ulpsplit.keymap`、`ulpsplit.zmk.yml`）
- Modify: `firmware/build.yaml`（`ulpsplit_left` と `ulpsplit_right` の 2 行を足す）

**Interfaces:**
- Consumes: `ulpsplit/build/layout/matrix.json`（第 1 期の Task 5）
- Produces: `transform_entries(matrix: dict) -> list[str]`。左 18 キー、右 18 キーの順で `RC(row,col)` を返す。右の列は 5〜9（左の列 + 5）。物理の読み順は、段 0〜2 を左の列 0 → 4、右の列 4 → 0、最後に親指
- Produces: `overlay(side: str, matrix: dict) -> str`。`row-gpios` と `col-gpios` を `&xiao_d N` で書く。右は `col-offset = <5>`。ダイオードは `col2row`
- Produces: キーマップの下書き。ベース（QWERTY の 3 × 10）、親指は左から `英数（LANG2）/ space / ナビ層`、右は `数字層 / enter / かな（LANG1）`。層は 3 つ（ベース、数字と記号、ナビ）。macjis と同じく soft off を入れ、ベースの左上（Q）の行だけを復帰元にする。**中身は下書きで、使う人と決める**

- [ ] **Step 1: 失敗するテストを書く**

```python
def test_transform_matches_matrix_json():
    e = transform_entries(MATRIX)
    assert len(e) == 36 and len(set(e)) == 36
    assert e[0] == "RC(0,0)" and "RC(3,6)" in e  # 右の親指は列 1〜3 + 5

def test_overlay_uses_only_assigned_pins():
    o = overlay("left", MATRIX)
    used = set(re.findall(r"&xiao_d (\d+)", o))
    assert used == {"0", "1", "2", "3", "4", "5", "6", "7", "8"}
    assert "col2row" in o and "col-offset" not in o

def test_right_overlay_has_col_offset():
    assert "col-offset = <5>" in overlay("right", MATRIX)
```

- [ ] **Step 2: テストが失敗することを確かめる。** `.venv/bin/python -m pytest ulpsplit/tests/test_gen_zmk.py -v`
- [ ] **Step 3: `gen_zmk.py` を書く。** macjis の `scripts/gen_zmk.py` と `firmware/boards/shields/macjis/` の書き方に倣う（physical-layout、soft off、Bluetooth の切り替え）。分割の central は左にする
- [ ] **Step 4: テストが通ることを確かめる。** 3 件 PASS
- [ ] **Step 5: 生成して、ビルドの行を足す。** `firmware/build.yaml` に `seeeduino_xiao_ble` × `ulpsplit_left` / `ulpsplit_right` を足す。GitHub Actions でのビルドは push が要るので、push してよいか使う人に聞く。push しないなら、ローカルで ZMK をビルドできるか（Docker や west）を確かめて、できなければ「未ビルド」と spec.md に書く
- [ ] **Step 6: キーマップの下書きを使う人に見せる。** 図にして、層の分け方と親指の役割を決めてもらう
- [ ] **Step 7: Commit**

```bash
git add ulpsplit/scripts/gen_zmk.py ulpsplit/tests/test_gen_zmk.py firmware/boards/shields/ulpsplit firmware/build.yaml
git commit -m "ulpsplit: ZMK split shield skeleton"
```

## 第 2b 期（別の計画にする）
- ケース（合わせ目の凸凹、磁石、丸い角、ふちのパッド、合わせ目の壁を低く、USB-C の穴 13 × 7 mm 以上で口は外側の面から 1 mm 以内、はまる所の一覧）
- 第 1 期の Minor の残り（親指をずらしたときの表示、USB-C の出っ張り、古い出典）
- 基板・キーキャップ・ケースの見積もりと発注（使う人が注文する）
- 部品が届いたら測り、`parts.json` と厚さを実測に直す
