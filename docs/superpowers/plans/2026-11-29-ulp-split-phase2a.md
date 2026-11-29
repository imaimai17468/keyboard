# 超薄型 ULP 分割キーボード 第 2a 期（買い物・試作基板・キーキャップの試作・ファームの骨組み）の実装計画

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 本番の基板とケースを描く前に、実物でしか決められない 3 つを確かめる準備をする。(1) ULP を裏から手で半田付けできるか、(2) 樹脂で造形した ULP のキーキャップがはまるか、(3) 厚さの元の値（スイッチの高さ、キーキャップのかぶさり、裏のはんだ）。あわせて、部品が届くまでの間に ZMK の分割ファームの骨組みを作る。

**Architecture:** 第 1 期の `ulpsplit/data/parts.json`・`layout_params.json`・`matrix.json` を元データにする。試作基板は 2 × 2 の 4 キーだけの小さな基板で、手で付ける用の基板パターン 2 種類（pashutk の `Cherry_ULP_TH` と `Cherry_ULP_TH_TEST`）を 2 個ずつ載せて比べる。キーキャップは CHERRY の `ulp_cap.stp` を元に外寸を 14.5 mm に削り、内側のはまり具合を 3 段階に変えた試作を出す。ファームは macjis の `scripts/gen_zmk.py` と同じく、matrix.json から生成する。

**Tech Stack:** KiCad（`scripts/kicad_python.sh` の pcbnew）、Freerouting（`scripts/route.py`）、build123d（`.venv`）、ZMK v0.3.0（GitHub Actions、`.github/workflows/zmk.yml`）、pytest。

**Spec:** `docs/superpowers/specs/2026-11-29-ulp-split-design.md`、仕様書 `ulpsplit/docs/spec.md`

## Global Constraints

- スイッチは CHERRY MX ULP Tactile MX6C-T3NB。手で裏から半田付けする。リフローはしない
- ダイオードは 1N4148W（LCSC C81598、Basic）を JLCPCB の PCBA で**基板の表**に載せる
- マイコンは XIAO nRF52840（Plus でない方）。ピンは行 D0〜D3、列 D4〜D8、col2row（`ulpsplit/scripts/matrix.py`）
- キーの間隔 18 mm、キートップ 14.5 mm（`parts.json`）。キーキャップは JLC3DP の黒樹脂で、1 つの立体として書き出す（`skills/diy-keyboard/references/lessons.md` の 6）
- 基板の厚さは 0.8 mm（`parts.json` の pcb.t）
- 注文、支払い、git の push は使う人がする（push は頼まれたときだけ）
- macjis のファイルは変えない（`firmware/build.yaml` にビルドの行を足すのは除く）
- 外から写した基板パターンには出典とライセンス（MIT、Pavel Glushkov）を書く

## Review Focus

1. **基板パターンの向きの取り違え**（スイッチの接点の側と、キーキャップの突起の向き） → 試作基板の表の印刷にスイッチの向きの印を入れ、1:1 の印刷にスイッチを載せて確かめる手順を Task 2 に入れる
2. **ダイオードの向き**（col2row で、スイッチ → ダイオード → 行） → ネットの接続をテストで確かめる（`test_trial_netlist_col2row`）
3. **キーキャップが複数の立体として書き出され、見積もりで「Assembly detected」になる** → 書き出した STEP が 1 つの立体かを確かめるテスト（`test_keycap_is_single_solid`）
4. **ファームの左右で行列の対応が食い違う** → 生成した matrix-transform が matrix.json と一致するテスト（`test_transform_matches_matrix_json`）
5. **XIAO の電池測定のピンや使えないピンを使う** → 生成した overlay のピンが matrix.py の ROW_PINS・COL_PINS だけであるテスト（`test_overlay_uses_only_assigned_pins`）

---

### Task 1: 買い物の一覧を作り、使う人に注文してもらう

**Files:**
- Create: `ulpsplit/docs/order-phase2a.md`

- [ ] **Step 1: 電池の候補を探す。** Amazon で、厚さ 3 mm 前後、**幅 21.0 mm 以下・長さ 58 mm 以下**（spec.md §4）、保護回路つきの 3.7 V LiPo を探す（例: 302030 型 = 3.0 × 20 × 30 mm）。型番・寸法・容量・値段・URL を 2〜3 個並べる。在庫と値段は調べた日を付ける。秋月電子に無いことは spec.md の例外の節に書いてある
- [ ] **Step 2: 一覧を書く。** 次を表にする（数・店・値段・届くまでの日数・理由）
  - ULP Tactile MX6C-T3NB: 50 個（本番 36 ＋ 試作基板 4 ＋ 予備 10）。Keeb Supply、10 個 €7.00 × 5。日本まで 10〜20 営業日
  - XIAO nRF52840: 3 個（左右 ＋ 予備 1）。秋月電子 117341、¥1,780
  - 電池: Step 1 の候補から 3 個（左右 ＋ 予備）
  - iPad mini 第 6 世代（中古、使う人が買う）と保護フィルム
- [ ] **Step 3: 使う人に見せて、注文してもらう。** ULP が一番時間がかかるので先に頼む。届いたら Task 2・3 の試作と合わせて測る
- [ ] **Step 4: Commit**

```bash
git add ulpsplit/docs/order-phase2a.md
git commit -m "ulpsplit: phase 2a shopping list"
```

### Task 2: 4 キーの試作基板を生成する

**Files:**
- Create: `ulpsplit/pcb/lib/ulp.pretty/Cherry_ULP_TH.kicad_mod`、`Cherry_ULP_TH_TEST.kicad_mod`（`ulpsplit/build/ref/Cherry_MX_ULP/Cherry_ULP.pretty/` から写す）、`ulpsplit/pcb/lib/ulp.pretty/LICENSE`
- Create: `ulpsplit/scripts/trial_netlist.py`（KiCad に依存しない部分。テストできる）
- Create: `ulpsplit/scripts/gen_trial_pcb.py`（KiCad 同梱の Python で動かす）
- Create: `ulpsplit/scripts/build_trial_pcb.sh`
- Create: `ulpsplit/tests/test_trial_netlist.py`

**Interfaces:**
- Produces: `trial_layout(pitch: float) -> list[dict]`。4 キー分の `{"ref": "SW1".., "footprint": "Cherry_ULP_TH" | "Cherry_ULP_TH_TEST", "x_mm", "y_mm", "row": 0|1, "col": 0|1}`。左の列が TH、右の列が TH_TEST
- Produces: `trial_nets(keys: list[dict]) -> dict[str, list[tuple[str, str]]]`。ネット名 → (部品の ref, パッド番号) の一覧。col2row: `COL{c}` = スイッチのパッド 1、`SW{n}_D` = スイッチのパッド 2 とダイオードの陽極、`ROW{r}` = ダイオードの陰極。パッド 3（金属の枠）はどのネットにもつながない
- Produces: 基板 `ulpsplit/pcb/trial.kicad_pcb`、ガーバーの zip、JLCPCB の PCBA 用の BOM（C81598）と部品位置（CPL）。基板の外形は 4 キーの外に 5 mm の縁。縁に試験用のパッド `ROW0 ROW1 COL0 COL1`（テスターを当てる）。表の印刷に各スイッチの向きの印と、パターンの名前を入れる

- [ ] **Step 1: 失敗するテストを書く**

```python
def test_trial_has_two_footprint_variants_two_each():
    ks = trial_layout(18.0)
    assert sorted(k["footprint"] for k in ks) == ["Cherry_ULP_TH"] * 2 + ["Cherry_ULP_TH_TEST"] * 2
    assert {(k["row"], k["col"]) for k in ks} == {(0, 0), (0, 1), (1, 0), (1, 1)}

def test_trial_netlist_col2row():
    nets = trial_nets(trial_layout(18.0))
    assert ("SW1", "1") in nets["COL0"]
    assert ("SW1", "2") in nets["SW1_D"] and ("D1", "2") in nets["SW1_D"]  # 陽極
    assert ("D1", "1") in nets["ROW0"]  # 陰極
    assert not any(pad == "3" for pads in nets.values() for _, pad in pads)
```

- [ ] **Step 2: テストが失敗することを確かめる。** `.venv/bin/python -m pytest ulpsplit/tests/test_trial_netlist.py -v` → ImportError
- [ ] **Step 3: `trial_netlist.py` を書く。** ダイオードのパッド番号（1 = 陰極、2 = 陽極）は、KiCad 標準の `Diode_SMD:D_SOD-123` の番号を確かめて合わせる
- [ ] **Step 4: テストが通ることを確かめる。** 2 件 PASS
- [ ] **Step 5: `gen_trial_pcb.py` と `build_trial_pcb.sh` を書く。** macjis の `scripts/gen_pcb.py`（部品の置き方、外形）、`scripts/route.py`（自動配線）、`scripts/build_pcb.sh`（DRC、ガーバー、zip）に倣う。ダイオードは表、スイッチの下を避けてスイッチの間に置く
- [ ] **Step 6: 実行して DRC を確かめる。** `ulpsplit/scripts/build_trial_pcb.sh` で、DRC のエラー 0・未配線 0
- [ ] **Step 7: 1:1 で印刷して確かめる（関門）。** 基板の表の図を 1:1 の PDF にして印刷する。ULP が届いていれば、スイッチを載せて、位置決めの穴・パッドの位置・向きの印が合うか確かめる。届いていなければ、CHERRY の図面（`ulpsplit/build/ref/cherry/Schnittstelle_MX-ULP.pdf`）の寸法と照らし、「実物では未確認」と `ulpsplit/docs/spec.md` に書く
- [ ] **Step 8: Commit**

```bash
git add ulpsplit/pcb ulpsplit/scripts/trial_netlist.py ulpsplit/scripts/gen_trial_pcb.py ulpsplit/scripts/build_trial_pcb.sh ulpsplit/tests/test_trial_netlist.py
git commit -m "ulpsplit: 4-key trial PCB with two hand-solder footprints"
```

### Task 3: キーキャップの試作を生成する

**Files:**
- Create: `ulpsplit/scripts/gen_keycap.py`
- Create: `ulpsplit/tests/test_keycap.py`

**Interfaces:**
- Consumes: `load_parts`（第 1 期）。`keycap.w`、`keycap.d`、`keycap.homing_bump_h`
- Produces: `make_keycap(outer_w: float, outer_d: float, inner_grow: float, homing: bool) -> build123d.Part`。CHERRY の `ulpsplit/build/ref/cherry/ulp_cap.stp` を読み、外寸を outer_w × outer_d に削る。スイッチにかぶさる内側を、片側 inner_grow mm だけ広げる。裏の突起（高さ 0.38 mm）は残す。homing が True なら、天面に F・J の突起（4.0 × 1.0 × 高さ 0.5 mm、macjis と同じ）を足す
- Produces: `ulpsplit/build/keycaps/` に試作の STEP を 4 つ。inner_grow 0.00 / 0.05 / 0.10 の 3 つ（突起なし）と、0.05 の突起つき。ファイル名に inner_grow を入れる
- CLI: `.venv/bin/python ulpsplit/scripts/gen_keycap.py ulpsplit/data/parts.json ulpsplit/build/keycaps`

- [ ] **Step 1: CHERRY の STEP の形を調べる。** 外寸 15 × 16.2 × 1.85 mm のどの面がスイッチ側で、どこが内側の 13.2 mm か、断面を切って確かめる。結果を `gen_keycap.py` の冒頭のコメントに書く
- [ ] **Step 2: 失敗するテストを書く**

```python
def test_keycap_outer_size_matches_parts():
    cap = make_keycap(14.5, 14.5, 0.0, False)
    bb = cap.bounding_box()
    assert sorted([bb.size.X, bb.size.Y, bb.size.Z])[1:] == pytest.approx([14.5, 14.5], abs=0.01)

def test_keycap_is_single_solid():
    assert len(make_keycap(14.5, 14.5, 0.05, True).solids()) == 1

def test_inner_grow_removes_material():
    assert make_keycap(14.5, 14.5, 0.10, False).volume < make_keycap(14.5, 14.5, 0.0, False).volume

def test_homing_bump_adds_height():
    plain, bump = make_keycap(14.5, 14.5, 0.0, False), make_keycap(14.5, 14.5, 0.0, True)
    assert max(bump.bounding_box().size.to_tuple()) == pytest.approx(max(plain.bounding_box().size.to_tuple()))
    assert bump.volume > plain.volume
```

- [ ] **Step 3: テストが失敗することを確かめる。** `.venv/bin/python -m pytest ulpsplit/tests/test_keycap.py -v`
- [ ] **Step 4: `gen_keycap.py` を書く**
- [ ] **Step 5: テストが通ることを確かめる。** 4 件 PASS
- [ ] **Step 6: 書き出して見積もる（関門）。** 4 つの STEP を書き出し、JLC3DP の見積もりの画面に載せる手順を使う人に渡す。「Assembly detected」などの判定が出ないことを確かめる。注文は使う人がする
- [ ] **Step 7: Commit**

```bash
git add ulpsplit/scripts/gen_keycap.py ulpsplit/tests/test_keycap.py
git commit -m "ulpsplit: ULP keycap trial generator"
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

## 第 2b 期以降（部品と試作が届いてから、別の計画にする）
- 届いた ULP・キーキャップ・試作基板を測り、`parts.json` と厚さを実測に直す（裏のはんだ、キーキャップのかぶさり、内側のはまり具合）
- 本番の左右の基板（18 キー、XIAO、電池の線、表のダイオード）
- ケース（合わせ目の凸凹、磁石、丸い角、ふちのパッド、合わせ目の壁を低く、USB-C の穴 13 × 7 mm 以上で口は外側の面から 1 mm 以内、はまる所の一覧）
- 第 1 期の Minor の残り（親指をずらしたときの表示、USB-C の出っ張り、古い出典）
